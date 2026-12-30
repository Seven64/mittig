"""Start der App: python -m mittig"""

from __future__ import annotations

import argparse
import ctypes
import sys

from PySide6.QtCore import QEvent, Qt, QTimer
from PySide6.QtWidgets import QApplication

from mittig import APP_NAME, __version__, settings, system
from mittig.ui import MainWindow, create_app_icon, set_up_theme


class App(QApplication):
    """Beenden über das Dock oder das App-Menü von macOS schließt wirklich, statt nur das Fenster zu verstecken."""

    window: MainWindow | None = None

    def event(self, event: QEvent) -> bool:
        if event.type() == QEvent.Type.Quit and self.window is not None:
            self.window.allow_quit()
        return super().event(event)

    def reopen_from_dock(self) -> None:
        """Ein Klick auf das Symbol im Dock holt das geschlossene Fenster zurück."""

        def activated(state: Qt.ApplicationState) -> None:
            if state == Qt.ApplicationState.ApplicationActive and self.window and not self.window.isVisible():
                self.window.bring_to_front()

        self.applicationStateChanged.connect(activated)


def main() -> int:
    parser = argparse.ArgumentParser(prog="Mittig", description="Die Webcam folgt dem Gesicht.")
    parser.add_argument("--minimiert", action="store_true", help="ohne Fenster im Infobereich starten")
    parser.add_argument("--quelle", metavar="DATEI", help="Videodatei statt der Webcam verwenden, zum Testen")
    parser.add_argument("--version", action="version", version=f"{APP_NAME} {__version__}")
    arguments = parser.parse_args()

    system.setup_logging()
    # Eigene Kennung, sonst zeigt die Taskleiste beim Start aus dem Quelltext das Python-Symbol
    if sys.platform == "win32":
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Seven64.Mittig")
    app = App(sys.argv[:1])
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(__version__)
    if sys.platform != "darwin":  # dort kommt das Symbol aus dem Programmpaket
        app.setWindowIcon(create_app_icon())
    app.setQuitOnLastWindowClosed(False)
    set_up_theme(app)

    window: MainWindow | None = None
    instance = system.SingleInstance(lambda: window and window.bring_to_front())
    if not instance.acquire():
        return 0
    window = app.window = MainWindow(settings.load(), source=arguments.quelle)
    app.aboutToQuit.connect(window.shut_down)
    if not (arguments.minimiert and window.has_tray):
        window.show()
    if sys.platform == "darwin":
        QTimer.singleShot(3000, app, app.reopen_from_dock)  # der Start selbst zählt nicht als Klick
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
