"""Bildkette mit einer Videodatei statt der Webcam."""

import sys
import time
import uuid
from pathlib import Path
from types import SimpleNamespace

import cv2
import numpy as np
import pytest

from mittig import engine as engine_module
from mittig.engine import CameraError, Engine, Webcam, pause_image, render, vcam
from mittig.settings import Settings
from mittig.tracking import View

DEMO = Path(__file__).parents[1] / "video" / "VCbhYCzgBF.mp4"


class CountingCamera:
    """Ohne gemeinsamen Speicher (macOS): zählt nur die Bilder."""

    in_use = False

    def __init__(self):
        self._header = SimpleNamespace(sequence=0)

    def send(self, _):
        self._header.sequence += 1

    def close(self):
        pass


@pytest.fixture
def output():
    if sys.platform != "win32":
        return CountingCamera()
    return vcam.VirtualCamera(f"Local\\MittigTest.{uuid.uuid4()}")


@pytest.fixture
def clip(tmp_path):
    """Der Kameraausschnitt aus dem Demo-Video, 800 × 450."""
    capture = cv2.VideoCapture(str(DEMO))
    path = tmp_path / "clip.avi"
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter.fourcc(*"MJPG"), 30, (800, 450))
    for _ in range(60):
        ok, frame = capture.read()
        assert ok
        writer.write(frame[130:580, 10:810])
    writer.release()
    return str(path)


def wait_for(condition, seconds=8.0):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if condition():
            return True
        time.sleep(0.02)
    return False


# ---- Rechnen


def gradient(width=1280, height=720):
    x = np.linspace(0, 255, width, dtype=np.float32)
    return np.repeat(np.repeat(x[None, :, None], height, 0), 3, 2).astype(np.uint8)


def test_ganzes_bild_bleibt_unveraendert():
    image = gradient()
    assert np.abs(render(image, View(), (1280, 720)).astype(int) - image).max() <= 1


def test_spiegeln():
    image = gradient()
    assert np.abs(render(image, View(), (1280, 720), mirror=True).astype(int) - image[:, ::-1]).max() <= 1


def test_zoom_zeigt_den_richtigen_ausschnitt():
    image = np.zeros((720, 1280, 3), np.uint8)
    cv2.circle(image, (960, 180), 20, (255, 255, 255), -1)
    result = render(image, View(0.75, 0.25, 2.0), (1280, 720))
    ys, xs = np.nonzero(result[:, :, 0] > 128)
    assert (xs.mean(), ys.mean()) == pytest.approx((640, 360), abs=1.5)
    assert np.ptp(xs) == pytest.approx(80, abs=3)


def test_langsame_fahrt_springt_nicht_auf_ganze_pixel():
    image = gradient(640, 360)
    a = render(image, View(0.5, 0.5, 2), (1280, 720)).astype(int)
    b = render(image, View(0.5 + 0.25 / 640 * 4, 0.5, 2), (1280, 720)).astype(int)
    assert 0 < np.abs(a - b).mean() < 1


@pytest.mark.parametrize("shape", [(480, 640), (1080, 1920), (720, 1280), (1080, 2560)])
def test_jede_kamera_fuellt_die_ausgabe_ohne_rand(shape):
    image = np.full((*shape, 3), 200, np.uint8)
    for view in (View(), View(0, 0, 2.5), View(1, 1, 2.5)):
        assert render(image, view, (1280, 720)).min() == 200


def test_helligkeit_laesst_schwarz_und_weiss_stehen():
    image = gradient()
    bright = render(image, View(), (1280, 720), brightness=60)
    assert bright[0, 0, 0] == 0 and bright[0, -1, 0] == 255 and bright.mean() > image.mean() + 10


# ---- Ablauf


def test_findet_das_gesicht_und_zoomt(clip, output):
    frames, states = [], []
    e = Engine(Settings(face_height=0.7), frames.append, states.append, source=clip, output=output)
    e.start()
    try:
        assert wait_for(lambda: frames and frames[-1].view.zoom > 1.3)
        assert frames[-1].output.shape == (720, 1280, 3)
        assert output._header.sequence > 5
        assert wait_for(lambda: states[-1].state == "running" and states[-1].faces == 1)
    finally:
        e.stop()
    assert not e._thread.is_alive()


def test_pause_sendet_ein_neutrales_bild_und_gibt_die_kamera_frei(clip, output):
    frames, states = [], []
    e = Engine(Settings(), frames.append, states.append, source=clip, output=output)
    e.start()
    try:
        assert wait_for(lambda: states and states[-1].state == "running")
        e.paused = True
        assert wait_for(lambda: states[-1].state == "paused")
        assert np.array_equal(frames[-1].output, pause_image((1280, 720)))
        before = output._header.sequence
        assert wait_for(lambda: output._header.sequence > before)
        e.paused = False
        assert wait_for(lambda: states[-1].state == "running")
    finally:
        e.stop()


def test_verfolgung_aus_zeigt_wieder_das_ganze_bild(clip, output):
    frames = []
    s = Settings(face_height=0.7, calm=0)
    e = Engine(s, frames.append, source=clip, output=output)
    e.start()
    try:
        assert wait_for(lambda: frames and frames[-1].view.zoom > 1.3)
        s.tracking = False
        e.apply(s)
        assert wait_for(lambda: frames[-1].view.zoom < 1.01)
    finally:
        e.stop()


def test_ohne_webcam_gibt_es_eine_meldung_und_neue_versuche(monkeypatch, output):
    attempts, states = [], []
    monkeypatch.setattr(engine_module.vcam, "list_cameras", lambda: attempts.append(1) or [])
    monkeypatch.setattr(Webcam, "_check_access", lambda _: None)
    monkeypatch.setattr(engine_module, "RETRY_SECONDS", 0.2)
    e = Engine(Settings(), on_status=states.append, output=output)
    e.start()
    try:
        assert wait_for(lambda: len(attempts) >= 3)
        assert any(s.state == "error" and "Keine Webcam" in s.message for s in states)
    finally:
        e.stop()


def test_abgezogene_webcam_wird_nicht_stillschweigend_ersetzt(monkeypatch):
    monkeypatch.setattr(engine_module.vcam, "list_cameras", lambda: [vcam.CameraInfo(0, "Andere", "pfad")])
    monkeypatch.setattr(Webcam, "_check_access", lambda _: None)
    with pytest.raises(CameraError, match="nicht angeschlossen"):
        Webcam("fehlt", (1280, 720))
