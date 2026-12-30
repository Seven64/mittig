"""Ausgabe an die Kamera von OBS, mit nachgebauter Bibliothek. Der letzte Teil braucht macOS."""

import sys
import time
from types import SimpleNamespace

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
def test_obs_kamera_nimmt_bilder_an():
    camera = vcam.VirtualCamera()
    try:
        for _ in range(60):
            camera.send(np.full((720, 1280, 3), 120, np.uint8))
            time.sleep(1 / 30)
        assert camera._handle is not None
        assert time.monotonic() - camera._last_sent < 1
    finally:
        camera.close()
