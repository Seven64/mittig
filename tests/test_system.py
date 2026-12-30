"""Autostart unter macOS und Beenden trotz „Beim Schließen weiterlaufen“."""

import plistlib
import sys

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


@pytest.mark.parametrize(
    "path,allowed",
    [
        ("/Applications/Mittig.app/Contents/MacOS/Mittig", True),
        ("/Volumes/Mittig/Mittig.app/Contents/MacOS/Mittig", False),
        ("/private/var/folders/x/AppTranslocation/1/d/Mittig.app/Contents/MacOS/Mittig", False),
    ],
)
def test_autostart_nur_an_einem_festen_ort(monkeypatch, path, allowed):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", path)
    assert system.can_autostart() == allowed
