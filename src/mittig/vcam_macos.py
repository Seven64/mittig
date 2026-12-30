"""Virtuelle Kamera und Webcams unter macOS, mit denselben Namen wie vcam.py für Windows.

Eine eigene virtuelle Kamera lädt macOS nur mit einem Entwicklerzertifikat von Apple. Deshalb gehen die
Bilder an die Kamera, die OBS Studio mitbringt. Den nativen Teil enthält native/macos/mittigcam.mm.
"""

from __future__ import annotations

import ctypes
import functools
import logging
import os
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

log = logging.getLogger(__name__)

CAMERA_NAME = "OBS Virtual Camera"
CAMERA_SIZE = (1920, 1080)  # feste Größe der Kamera von OBS
OBS_APP = Path("/Applications/OBS.app")
OBS_DOWNLOAD = "https://obsproject.com/download"
CONNECT_SECONDS = 2.0  # Abstand der Verbindungsversuche
STALLED_SECONDS = 3.0  # so lange darf die Kamera keine Bilder abnehmen
ACCESS_ASKING, ACCESS_GRANTED = 0, 3


def library_path() -> Path:
    name = "libmittigcam.dylib"
    if getattr(sys, "frozen", False):
        return Path(sys._MEIPASS) / name
    return Path(os.environ.get("MITTIG_BUILD", Path(__file__).parents[2] / "build")) / "kamera" / name


@functools.cache
def library() -> ctypes.CDLL:
    lib = ctypes.CDLL(str(library_path()))
    lib.MtListCameras.argtypes = [ctypes.c_char_p, ctypes.c_int]
    lib.MtCameraAvailable.restype = ctypes.c_bool
    lib.MtOpen.argtypes = [ctypes.c_int, ctypes.c_int]
    lib.MtOpen.restype = ctypes.c_void_p
    lib.MtSend.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int]
    lib.MtClose.argtypes = [ctypes.c_void_p]
    lib.MtClose.restype = None
    return lib


def camera_access() -> int:
    """Darf Mittig die Kamera benutzen? Beim ersten Aufruf fragt macOS nach, ohne hier zu warten."""
    return library().MtCameraAccess()


class VirtualCamera:
    """Schickt Bilder an die Kamera von OBS. Fehlt sie noch, wird es regelmäßig neu versucht."""

    in_use = False  # macOS verrät nicht, ob eine andere App das Bild abruft

    def __init__(self) -> None:
        self._handle: int | None = None
        self._next_try = self._last_sent = 0.0
        self._image = np.empty((CAMERA_SIZE[1], CAMERA_SIZE[0], 4), np.uint8)

    def send(self, frame: np.ndarray) -> None:
        now = time.monotonic()
        if self._handle is None and not self._connect(now):
            return
        if (frame.shape[1], frame.shape[0]) != CAMERA_SIZE:
            frame = cv2.resize(frame, CAMERA_SIZE, interpolation=cv2.INTER_LINEAR)
        cv2.cvtColor(frame, cv2.COLOR_BGR2BGRA, dst=self._image)
        if library().MtSend(self._handle, self._image.ctypes.data, self._image.strides[0]) == 1:
            self._last_sent = now
        elif now - self._last_sent > STALLED_SECONDS:  # zum Beispiel nach einem Update von OBS
            log.warning("%s nimmt keine Bilder mehr an, neue Verbindung", CAMERA_NAME)
            self.close()

    def _connect(self, now: float) -> bool:
        if now < self._next_try:
            return False
        self._next_try = now + CONNECT_SECONDS
        if camera_access() != ACCESS_GRANTED:
            return False
        self._handle = library().MtOpen(*CAMERA_SIZE)
        if self._handle is None:
            return False
        self._last_sent = now
        log.info("Verbunden mit %s", CAMERA_NAME)
        return True

    def close(self) -> None:
        if self._handle is not None:
            library().MtClose(self._handle)
            self._handle = None


def is_registered() -> bool:
    """Ist die Kamera von OBS eingerichtet?"""
    return library().MtCameraAvailable()


def register() -> bool:
    """Einrichten kann die Kamera nur OBS selbst: OBS öffnen oder die Downloadseite zeigen."""
    target = str(OBS_APP) if OBS_APP.exists() else OBS_DOWNLOAD
    return subprocess.run(["/usr/bin/open", target], check=False).returncode == 0


# ---------------------------------------------------------------- Webcams


@dataclass(frozen=True)
class CameraInfo:
    index: int  # Nummer für cv2.VideoCapture(..., cv2.CAP_AVFOUNDATION)
    name: str
    path: str = ""

    @property
    def key(self) -> str:
        """Bleibt gleich, auch wenn sich die Reihenfolge der Kameras ändert."""
        return self.path or self.name


def list_cameras() -> list[CameraInfo]:
    """Alle Kameras außer der, an die Mittig selbst sendet."""
    buffer = ctypes.create_string_buffer(65536)
    if library().MtListCameras(buffer, len(buffer)) < 0:
        raise OSError("Kameraliste zu lang")
    cameras = []
    for index, line in enumerate(buffer.value.decode().splitlines()):
        name, _, path = line.partition("\t")
        if name != CAMERA_NAME:
            cameras.append(CameraInfo(index, name, path))
    return cameras
