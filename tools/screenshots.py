"""Bildschirmfotos für die Dokumentation. Quelle ist das Demo-Video, nicht die Webcam.

Aufruf: python tools/screenshots.py [Zielordner]"""

import sys
import tempfile
import time
from pathlib import Path

import cv2
import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from mittig import ui  # noqa: E402
from mittig.engine import vcam  # noqa: E402
from mittig.settings import Settings  # noqa: E402

DEMO = ROOT / "video" / "VCbhYCzgBF.mp4"


def build_scene(path: Path) -> None:
    """Setzt die Person aus dem Demo-Video kleiner und seitlich in ein Webcambild."""
    capture = cv2.VideoCapture(str(DEMO))
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter.fourcc(*"MJPG"), 30, (1280, 720))
    width, height, left = 760, 420, 440
    for _ in range(150):
        ok, frame = capture.read()
        if not ok:
            break
        person = cv2.resize(frame[276:768, 946:1842], (width, height), interpolation=cv2.INTER_AREA)
        borders = (720 - height, 0, left, 1280 - left - width)
        room = cv2.copyMakeBorder(person, *borders, cv2.BORDER_REPLICATE)
        room = cv2.GaussianBlur(room, (0, 0), 24)
        mask = np.zeros((720, 1280, 1), np.float32)
        mask[720 - height + 20 :, left + 30 : left + width - 30] = 1
        mask = cv2.GaussianBlur(mask, (0, 0), 14)[:, :, None]
        full = cv2.copyMakeBorder(person, *borders, cv2.BORDER_REPLICATE)
        writer.write((full * mask + room * (1 - mask)).astype(np.uint8))
    writer.release()


def main() -> None:
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "docs" / "images"
    target.mkdir(parents=True, exist_ok=True)
    app = QApplication([])
    ui.set_up_theme(app)
    ui.save = lambda *_: None  # die echten Einstellungen nicht anfassen
    ui.QSystemTrayIcon.isSystemTrayAvailable = staticmethod(lambda: False)
    vcam.list_cameras = lambda: [vcam.CameraInfo(0, "HD Webcam", "demo")]
    vcam.is_registered = lambda: True

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        scene = Path(folder) / "szene.avi"
        build_scene(scene)
        window = ui.MainWindow(Settings(camera="demo"), source=str(scene))
        window.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        window.show()

        def wait(seconds: float) -> None:
            end = time.monotonic() + seconds
            while time.monotonic() < end:
                app.processEvents()
                time.sleep(0.005)

        def shoot(name: str) -> None:
            window.grab().save(str(target / f"{name}.png"))

        app.styleHints().setColorScheme(Qt.ColorScheme.Light)
        wait(4)
        shoot("ergebnis")
        window.source_button.setChecked(True)
        wait(0.3)
        shoot("kamerabild")
        app.styleHints().setColorScheme(Qt.ColorScheme.Dark)
        wait(0.5)
        shoot("dunkel")
        app.styleHints().setColorScheme(Qt.ColorScheme.Light)
        window.pause_button.setChecked(True)
        wait(0.6)
        shoot("pause")
        window.shut_down()


if __name__ == "__main__":
    main()
