"""Ausgabe an die Kamera von OBS, mit nachgebauter Bibliothek. Der letzte Teil braucht macOS."""

import sys
import threading
import time
from types import SimpleNamespace

import cv2
import numpy as np
import pytest

if sys.platform == "win32":
    pytest.skip("nur für macOS", allow_module_level=True)

from mittig import vcam_macos as vcam


class FakeLibrary:
    def __init__(self):
        self.access, self.handle, self.result = vcam.ACCESS_GRANTED, 7, 1
        self.opened, self.closed, self.sent = 0, 0, 0
        self.cameras = b""

    def MtCameraAccess(self):
        return self.access

    def MtOpen(self, *size):
        assert size == (1920, 1080)
        self.opened += 1
        return self.handle

    def MtSend(self, handle, pixels, stride):
        assert handle == 7 and stride == 1920 * 4
        self.sent += 1
        return self.result

    def MtClose(self, handle):
        self.closed += 1

    def MtListCameras(self, buffer, size):
        buffer.value = self.cameras
        return self.cameras.count(b"\n")


@pytest.fixture
def lib(monkeypatch):
    fake = FakeLibrary()
    monkeypatch.setattr(vcam, "library", lambda: fake)
    return fake


@pytest.fixture
def clock(monkeypatch):
    now = SimpleNamespace(value=100.0)
    monkeypatch.setattr(vcam.time, "monotonic", lambda: now.value)
    return now


@pytest.mark.parametrize("size", [(1280, 720), (1920, 1080)])
def test_bild_kommt_in_der_groesse_der_kamera_an(lib, clock, size):
    camera = vcam.VirtualCamera()
    camera.send(np.full((size[1], size[0], 3), (10, 20, 30), np.uint8))
    assert lib.sent == 1
    assert (camera._image == (10, 20, 30, 255)).all()


@pytest.mark.parametrize("change", [{"handle": None}, {"access": 2}])
def test_ohne_obs_oder_erlaubnis_kein_dauerfeuer(lib, clock, change):
    vars(lib).update(change)
    camera, frame = vcam.VirtualCamera(), np.zeros((720, 1280, 3), np.uint8)
    for _ in range(30):
        camera.send(frame)
    assert lib.opened <= 1 and lib.sent == 0
    lib.handle, lib.access = 7, vcam.ACCESS_GRANTED
    clock.value += vcam.CONNECT_SECONDS
    camera.send(frame)
    assert lib.sent == 1


def test_haengende_kamera_wird_neu_verbunden(lib, clock):
    camera, frame = vcam.VirtualCamera(), np.zeros((720, 1280, 3), np.uint8)
    camera.send(frame)
    lib.result = 0
    clock.value += 1
    camera.send(frame)
    assert lib.closed == 0  # eine volle Warteschlange allein ist kein Fehler
    clock.value += vcam.STALLED_SECONDS
    camera.send(frame)
    assert lib.closed == 1
    lib.result = 1
    camera.send(frame)
    assert lib.opened == 2


def test_liste_ohne_die_eigene_ausgabe_behaelt_die_nummern(lib):
    lib.cameras = "OBS Virtual Camera\tobs\nFaceTime-Kamera von Jörg\tabc\n".encode()
    assert vcam.list_cameras() == [vcam.CameraInfo(1, "FaceTime-Kamera von Jörg", "abc")]


@pytest.mark.skipif(sys.platform != "darwin", reason="braucht macOS")
def test_echte_bibliothek_antwortet():
    assert isinstance(vcam.list_cameras(), list)
    assert vcam.is_registered() in (True, False)
    if not vcam.is_registered():
        assert not vcam.library().MtOpen(*vcam.CAMERA_SIZE)


@pytest.mark.skipif(sys.platform != "darwin" or not vcam.is_registered(), reason="OBS-Kamera ist nicht eingerichtet")
def test_ganzer_weg_bis_in_eine_andere_app():
    color = np.array((200, 40, 120))
    camera, stop = vcam.VirtualCamera(), threading.Event()

    def feed():
        while not stop.is_set():
            camera.send(np.full((720, 1280, 3), color, np.uint8))
            time.sleep(1 / 30)

    thread = threading.Thread(target=feed)
    thread.start()
    try:
        buffer = vcam.ctypes.create_string_buffer(65536)
        vcam.library().MtListCameras(buffer, len(buffer))
        names = [line.split("\t")[0] for line in buffer.value.decode().splitlines()]
        reader = cv2.VideoCapture(names.index(vcam.CAMERA_NAME), cv2.CAP_AVFOUNDATION)
        for _ in range(60):
            ok, image = reader.read()
        reader.release()
        assert ok
        # großzügig, weil macOS die Farben umrechnet; das Hinweisbild von OBS liegt weit daneben
        assert np.abs(image.reshape(-1, 3).mean(0) - color).max() < 40 and image.std(axis=(0, 1)).max() < 5
    finally:
        stop.set()
        thread.join()
        camera.close()
