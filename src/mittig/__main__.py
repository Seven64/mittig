"""Start der App: python -m mittig"""

from __future__ import annotations

import argparse
import ctypes
import sys

from PySide6.QtWidgets import QApplication

from mittig import APP_NAME, __version__, settings, system
from mittig.ui import MainWindow, create_app_icon, set_up_theme


def main() -> int:
    parser = argparse.ArgumentParser(prog="Mittig", description="Die Webcam folgt dem Gesicht.")
    parser.add_argument("--minimiert", action="store_true", help="ohne Fenster im Infobereich starten")
    parser.add_argument("--quelle", metavar="DATEI", help="Videodatei statt der Webcam verwenden, zum Testen")
    parser.add_argument("--version", action="version", version=f"{APP_NAME} {__version__}")
    arguments = parser.parse_args()

    system.setup_logging()
    # Eigene Kennung, sonst zeigt die Taskleiste beim Start aus dem Quelltext das Python-Symbol
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Seven64.Mittig")
    app = QApplication(sys.argv[:1])
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(__version__)
    app.setWindowIcon(create_app_icon())
    app.setQuitOnLastWindowClosed(False)
    set_up_theme(app)

    window: MainWindow | None = None
    instance = system.SingleInstance(lambda: window and window.bring_to_front())
    if not instance.acquire():
        return 0
    window = MainWindow(settings.load(), source=arguments.quelle)
    app.aboutToQuit.connect(window.shut_down)
    if not (arguments.minimiert and window.has_tray):
        window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
