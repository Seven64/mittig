"""Virtuelle Kamera: gemeinsamer Speicher und, falls registriert, der ganze Weg bis in eine fremde App."""

import sys
import threading
import time
import uuid

import cv2
import numpy as np
import pytest

if sys.platform != "win32":
    pytest.skip("nur für Windows", allow_module_level=True)

from mittig import vcam

# Oben links rot, oben rechts grün, unten links blau, unten rechts weiß (BGR)
COLORS = {(0, 0): (0, 0, 220), (0, 1): (0, 200, 0), (1, 0): (220, 0, 0), (1, 1): (235, 235, 235)}


def pattern(width, height):
    image = np.zeros((height, width, 3), np.uint8)
    for (row, col), color in COLORS.items():
        image[row * height // 2 : (row + 1) * height // 2, col * width // 2 : (col + 1) * width // 2] = color
    return image


def assert_pattern(image, tolerance=14):
    height, width = image.shape[:2]
    for (row, col), color in COLORS.items():
        pixel = image[height // 4 + row * height // 2, width // 4 + col * width // 2]
        assert np.abs(pixel.astype(int) - color).max() <= tolerance, (row, col, pixel, color)


@pytest.fixture
def camera():
    cam = vcam.VirtualCamera(f"Local\\MittigTest.{uuid.uuid4()}")
    yield cam
    cam.close()


def test_layout_passt_zur_dll():
    assert vcam.ctypes.sizeof(vcam.Header) == 56  # static_assert in shared.h


def test_bild_kommt_unveraendert_an(camera):
    camera.send(pattern(1280, 720))
    slot = camera._header.latest
    size = 1280 * 720 * 3 // 2
    yuv = camera._slots[slot][:size].reshape(1080, 1280)
    assert_pattern(cv2.cvtColor(yuv, cv2.COLOR_YUV2BGR_I420), 4)


def test_puffer_wechseln_reihum(camera):
    seen = []
    for _ in range(4):
        camera.send(pattern(640, 360))
        seen.append(camera._header.latest)
    assert seen == [1, 2, 0, 1] and camera._header.sequence == 4


@pytest.mark.parametrize("size", [(641, 360), (2560, 1440)])
def test_unpassende_groessen_werden_abgelehnt(camera, size):
    with pytest.raises(ValueError):
        camera.send(np.zeros((size[1], size[0], 3), np.uint8))


def test_ohne_leser_nicht_in_verwendung(camera):
    camera.send(pattern(640, 360))
    assert not camera.in_use


@pytest.mark.skipif(not vcam.is_registered(), reason="virtuelle Kamera ist nicht registriert")
@pytest.mark.parametrize(
    "sent,wanted", [((1280, 720), (1280, 720)), ((1920, 1080), (1920, 1080)), ((1280, 720), (640, 480))]
)
def test_ganzer_weg_bis_in_eine_andere_app(sent, wanted):
    cam, stop = vcam.VirtualCamera(), threading.Event()

    def feed():
        while not stop.is_set():
            cam.send(pattern(*sent))
            time.sleep(1 / 30)

    thread = threading.Thread(target=feed)
    thread.start()
    try:
        names = [line.split("\t")[0] for line in all_cameras()]
        cap = cv2.VideoCapture(names.index(vcam.CAMERA_NAME), cv2.CAP_DSHOW)
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, wanted[0])
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, wanted[1])
        for _ in range(5):
            ok, image = cap.read()
        assert ok and image.shape == (wanted[1], wanted[0], 3)
        assert_pattern(image)
        assert cam.in_use
        started = time.perf_counter()
        for _ in range(30):
            cap.read()
        assert 24 < 30 / (time.perf_counter() - started) < 36
        cap.release()
    finally:
        stop.set()
        thread.join()
        cam.close()


def all_cameras():
    function = vcam.ctypes.WinDLL(str(vcam.dll_path())).MtListCameras
    buffer = vcam.ctypes.create_unicode_buffer(16384)
    function(buffer, len(buffer))
    return buffer.value.splitlines()
