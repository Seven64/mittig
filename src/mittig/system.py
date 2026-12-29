"""Windows-Kleinkram: Protokolldatei, Autostart, nur eine laufende Instanz."""

from __future__ import annotations

import contextlib
import logging
import logging.handlers
import os
import subprocess
import sys
import threading
import winreg
from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QObject
from PySide6.QtNetwork import QLocalServer, QLocalSocket

from . import APP_NAME, __version__

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"


def log_path() -> Path:
    return Path(os.environ.get("LOCALAPPDATA", Path.home())) / APP_NAME / "logs" / "mittig.log"


def setup_logging() -> None:
    handlers: list[logging.Handler] = []
    try:
        log_path().parent.mkdir(parents=True, exist_ok=True)
        file = logging.handlers.RotatingFileHandler(log_path(), maxBytes=500_000, backupCount=2, encoding="utf-8")
        handlers.append(file)
    except OSError:  # ohne Protokoll starten ist besser als gar nicht
        handlers.append(logging.NullHandler())
    if sys.stderr is not None:  # in der installierten App gibt es keine Konsole
        handlers.append(logging.StreamHandler())
    logging.basicConfig(level=logging.INFO, handlers=handlers, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    sys.excepthook = lambda *error: logging.critical("Unerwarteter Fehler", exc_info=error)
    threading.excepthook = lambda a: logging.critical(
        "Unerwarteter Fehler in einem Thread", exc_info=(a.exc_type, a.exc_value, a.exc_traceback)
    )
    logging.info("%s %s gestartet", APP_NAME, __version__)


# ---- Autostart


def can_autostart() -> bool:
    """Nur die gepackte App: Beim Start aus dem Quelltext stünde sonst python.exe im Autostart."""
    return bool(getattr(sys, "frozen", False))


def autostart_enabled() -> bool:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            return bool(winreg.QueryValueEx(key, APP_NAME)[0])
    except OSError:
        return False


def set_autostart(enabled: bool) -> None:
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, RUN_KEY, access=winreg.KEY_SET_VALUE) as key:
        if enabled:
            command = subprocess.list2cmdline([sys.executable, "--minimiert"])
            winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, command)
        else:
            with contextlib.suppress(FileNotFoundError):
                winreg.DeleteValue(key, APP_NAME)


# ---- Eine Instanz


class SingleInstance(QObject):
    """Ein zweiter Start holt das vorhandene Fenster nach vorn, statt sich um die Webcam zu streiten."""

    def __init__(self, on_activate: Callable[[], None]) -> None:
        super().__init__()
        self._name = f"{APP_NAME}-{os.environ.get('USERNAME', '')}"
        self._on_activate = on_activate
        self._server = QLocalServer(self)
        self._server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
        self._server.newConnection.connect(self._connected)

    def acquire(self) -> bool:
        socket = QLocalSocket()
        socket.connectToServer(self._name)
        if socket.waitForConnected(500):
            socket.disconnectFromServer()
            return False
        self._server.listen(self._name)
        return True

    def _connected(self) -> None:
        while (socket := self._server.nextPendingConnection()) is not None:
            socket.disconnected.connect(socket.deleteLater)
            self._on_activate()
