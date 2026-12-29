"""Gegenstück zu native/vcam: Bilder an die virtuelle Kamera geben, Kamera registrieren, Webcams auflisten."""

from __future__ import annotations

import contextlib
import ctypes
import mmap
import os
import subprocess
import sys
import winreg
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

from . import __version__

CAMERA_NAME = "Mittig Camera"
CLSID = "{6B1F3C52-9D0E-4E57-8A4B-2F7C1D5E9A30}"

# Layout wie in native/vcam/shared.h
MAPPING_NAME = "Local\\MittigCam.v1"
MAGIC = 0x3147544D
SLOTS = 3
HEADER_BYTES = 4096
MAX_WIDTH, MAX_HEIGHT = 1920, 1080
SLOT_BYTES = MAX_WIDTH * MAX_HEIGHT * 3 // 2


class Header(ctypes.Structure):
    _fields_ = [
        ("magic", ctypes.c_uint32),
        ("latest", ctypes.c_uint32),
        ("sequence", ctypes.c_uint64),
        ("writer_tick", ctypes.c_uint64),
        ("reader_tick", ctypes.c_uint64),
        ("width", ctypes.c_uint32 * SLOTS),
        ("height", ctypes.c_uint32 * SLOTS),
    ]


_ticks = ctypes.windll.kernel32.GetTickCount64
_ticks.restype = ctypes.c_uint64


class VirtualCamera:
    """Schreibt Bilder in den gemeinsamen Speicher. Lesen können beliebig viele Apps zugleich."""

    def __init__(self, name: str = MAPPING_NAME) -> None:
        self._map = mmap.mmap(-1, HEADER_BYTES + SLOTS * SLOT_BYTES, tagname=name)
        self._header = Header.from_buffer(self._map)
        self._slots = [
            np.frombuffer(self._map, np.uint8, SLOT_BYTES, HEADER_BYTES + i * SLOT_BYTES) for i in range(SLOTS)
        ]
        self._header.magic = MAGIC

    def send(self, frame: np.ndarray) -> None:
        """BGR-Bild mit geraden Kantenlängen bis 1920 × 1080."""
        height, width = frame.shape[:2]
        if width % 2 or height % 2 or width > MAX_WIDTH or height > MAX_HEIGHT:
            raise ValueError(f"Bildgröße {width} × {height} wird nicht unterstützt")
        slot = (self._header.latest + 1) % SLOTS
        size = width * height * 3 // 2
        target = self._slots[slot][:size].reshape(height * 3 // 2, width)
        cv2.cvtColor(frame, cv2.COLOR_BGR2YUV_I420, dst=target)
        self._header.width[slot] = width
        self._header.height[slot] = height
        self._header.latest = slot  # erst jetzt sichtbar
        self._header.sequence += 1
        self._header.writer_tick = _ticks()

    @property
    def in_use(self) -> bool:
        """Hat in der letzten Sekunde eine App ein Bild abgeholt?"""
        tick = self._header.reader_tick
        return tick != 0 and _ticks() - tick < 1000

    def close(self) -> None:
        if self._map is None:
            return
        self._header.writer_tick = 0  # Kamera zeigt sofort den Hinweis statt eines Standbilds
        self._header = None
        self._slots = []
        with contextlib.suppress(BufferError):  # ein Bild wird gerade noch benutzt, Windows räumt am Ende auf
            self._map.close()
        self._map = None


# ---------------------------------------------------------------- DLL und Registrierung


def dll_path(bits: int = 64) -> Path:
    name = f"MittigCam{bits}.dll"
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent / "kamera" / __version__ / name
    return Path(os.environ.get("MITTIG_BUILD", Path(__file__).parents[2] / "build")) / "kamera" / name


def registered_dll(bits: int = 64) -> Path | None:
    view = winreg.KEY_WOW64_64KEY if bits == 64 else winreg.KEY_WOW64_32KEY
    try:
        path = rf"Software\Classes\CLSID\{CLSID}\InprocServer32"
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path, access=winreg.KEY_READ | view) as key:
            return Path(winreg.QueryValueEx(key, None)[0])
    except OSError:
        return None


def is_registered() -> bool:
    dll = registered_dll()
    return dll is not None and dll.is_file()


def register(remove: bool = False) -> bool:
    """Trägt die Kamera für den angemeldeten Benutzer ein (oder aus), für 64- und 32-Bit-Apps."""
    ok = True
    windows = Path(os.environ.get("SYSTEMROOT", r"C:\Windows"))
    for bits, folder in ((64, "System32"), (32, "SysWOW64")):
        command = [str(windows / folder / "regsvr32.exe"), "/s", *(["/u"] if remove else []), str(dll_path(bits))]
        ok &= subprocess.run(command, check=False).returncode == 0
    return ok


# ---------------------------------------------------------------- Webcams


@dataclass(frozen=True)
class CameraInfo:
    index: int  # Nummer für cv2.VideoCapture(..., cv2.CAP_DSHOW)
    name: str
    path: str = ""

    @property
    def key(self) -> str:
        """Bleibt gleich, auch wenn sich die Reihenfolge der Kameras ändert."""
        return self.path or self.name


def list_cameras() -> list[CameraInfo]:
    """Alle Kameras außer der eigenen."""
    function = ctypes.WinDLL(str(dll_path())).MtListCameras
    function.argtypes = [ctypes.c_wchar_p, ctypes.c_int]
    buffer = ctypes.create_unicode_buffer(16384)
    function(buffer, len(buffer))
    cameras = []
    for index, line in enumerate(buffer.value.splitlines()):
        name, _, path = line.partition("\t")
        if name != CAMERA_NAME:
            cameras.append(CameraInfo(index, name, path))
    return cameras
