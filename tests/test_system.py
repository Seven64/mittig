"""Autostart unter macOS und Beenden trotz „Beim Schließen weiterlaufen“."""

import plistlib
import subprocess
import sys
import uuid
from pathlib import Path

import pytest

from mittig import system


@pytest.mark.skipif(sys.platform == "win32", reason="nur für macOS")
def test_autostart_schreibt_und_entfernt_den_eintrag(monkeypatch, tmp_path):
    monkeypatch.setattr(system.Path, "home", lambda: tmp_path)
    assert not system.autostart_enabled()
    system.set_autostart(True)
    assert system.autostart_enabled()
    entry = plistlib.loads(system.launch_agent_path().read_bytes())
    assert entry["ProgramArguments"] == [sys.executable, "--minimiert"] and entry["RunAtLoad"]
    system.set_autostart(False)
    system.set_autostart(False)
    assert not system.autostart_enabled()


@pytest.mark.skipif(sys.platform == "win32", reason="nur für macOS")
@pytest.mark.parametrize(
    "path,allowed",
    [
        ("/Applications/Mittig.app/Contents/MacOS/Mittig", True),
        ("/Users/x/Downloads/Mittig.app/Contents/MacOS/Mittig", False),
        ("/Volumes/Mittig/Mittig.app/Contents/MacOS/Mittig", False),
        ("/private/var/folders/x/AppTranslocation/1/d/Mittig.app/Contents/MacOS/Mittig", False),
    ],
)
def test_autostart_nur_an_einem_festen_ort(monkeypatch, path, allowed):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", path)
    monkeypatch.setattr(system.Path, "home", lambda: Path("/Users/x"))
    assert system.can_autostart() == allowed


START = """
import sys, time
sys.path.insert(0, sys.argv[1])
from PySide6.QtCore import QCoreApplication
from mittig import system
app = QCoreApplication([])
instance = system.SingleInstance(lambda: None)
print(instance.acquire(), flush=True)
time.sleep(30)
"""


@pytest.mark.skipif(sys.platform == "win32", reason="nur für macOS")
def test_gleichzeitige_starts_ergeben_eine_instanz_auch_nach_absturz(monkeypatch):
    monkeypatch.setenv("USERNAME", str(uuid.uuid4()))
    command = [sys.executable, "-c", START, str(Path(system.__file__).parents[1])]

    def start():
        return subprocess.Popen(command, stdout=subprocess.PIPE, text=True)

    processes = [start() for _ in range(3)]
    try:
        answers = [p.stdout.readline().strip() for p in processes]
        assert sorted(answers) == ["False", "False", "True"]
        for p in processes:
            p.kill()  # Sperre und Socket bleiben liegen
            p.wait()
        processes.append(start())
        assert processes[-1].stdout.readline().strip() == "True"
    finally:
        for p in processes:
            p.kill()
            p.wait()
            p.stdout.close()
