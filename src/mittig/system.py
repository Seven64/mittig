"""Kleinkram je Betriebssystem: Protokolldatei, Autostart, nur eine laufende Instanz."""

from __future__ import annotations

import contextlib
import logging
import logging.handlers
import os
import plistlib
import subprocess
import sys
import threading
from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QDir, QLockFile, QObject
from PySide6.QtNetwork import QLocalServer, QLocalSocket

from . import APP_NAME, __version__

if sys.platform == "win32":
    import winreg

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
LAUNCH_AGENT = "io.github.seven64.mittig"


def log_path() -> Path:
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Logs" / APP_NAME / "mittig.log"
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
    """Nur die gepackte App: Beim Start aus dem Quelltext stünde sonst python.exe im Autostart.

    Unter macOS auch nicht direkt aus dem DMG oder dem Download-Ordner, dort ist der Pfad nicht von Dauer."""
    temporary = ("/Volumes/", str(Path.home() / "Downloads") + "/")
    fixed = not sys.executable.startswith(temporary) and "/AppTranslocation/" not in sys.executable
    return bool(getattr(sys, "frozen", False)) and fixed


def launch_agent_path() -> Path:
    return Path.home() / "Library" / "LaunchAgents" / f"{LAUNCH_AGENT}.plist"


def autostart_enabled() -> bool:
    if sys.platform != "win32":
        return launch_agent_path().is_file()
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            return bool(winreg.QueryValueEx(key, APP_NAME)[0])
    except OSError:
        return False


def set_autostart(enabled: bool) -> None:
    if sys.platform != "win32":
        path = launch_agent_path()
        if enabled:
            path.parent.mkdir(parents=True, exist_ok=True)
            entry = {"Label": LAUNCH_AGENT, "ProgramArguments": [sys.executable, "--minimiert"], "RunAtLoad": True}
            path.write_bytes(plistlib.dumps(entry))
        else:
            path.unlink(missing_ok=True)
        return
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
        self._name = f"{APP_NAME}-{os.environ.get('USERNAME') or os.environ.get('USER', '')}"
        self._on_activate = on_activate
        # Unter macOS: hält zwei gleichzeitige Starts auseinander. Nach einem Absturz gibt Qt die Sperre selbst frei.
        self._lock = QLockFile(QDir.temp().filePath(f"{self._name}.lock"))
        self._lock.setStaleLockTime(0)
        self._server = QLocalServer(self)
        self._server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
        self._server.newConnection.connect(self._connected)

    def acquire(self) -> bool:
        socket = QLocalSocket()
        socket.connectToServer(self._name)
        if socket.waitForConnected(500):
            socket.disconnectFromServer()
            return False
        if sys.platform != "win32":
            if not self._lock.tryLock(0) and self._lock.error() == QLockFile.LockError.LockFailedError:
                return False  # eine andere Instanz startet gerade
            QLocalServer.removeServer(self._name)  # nach einem Absturz bleibt die Datei liegen
        if not self._server.listen(self._name):
            logging.warning("Ein zweiter Start findet dieses Fenster nicht: %s", self._server.errorString())
        return True

    def _connected(self) -> None:
        while (socket := self._server.nextPendingConnection()) is not None:
            socket.disconnected.connect(socket.deleteLater)
            self._on_activate()
