"""Einstellungen des Benutzers, gespeichert in settings.json, Ort: settings_path()."""

from __future__ import annotations

import json
import logging
import os
import sys
from dataclasses import asdict, dataclass, fields
from pathlib import Path

from .tracking import FramingOptions

log = logging.getLogger(__name__)

OUTPUT_SIZES = {"720p": (1280, 720), "1080p": (1920, 1080)}
CAPTURE_SIZES = {"720p": (1280, 720), "1080p": (1920, 1080), "480p": (640, 480)}

# Erlaubte Werte; alles andere ersetzt die Vorgabe. Schützt vor Tippfehlern in der Datei.
_RANGES = {
    "face_height": (0.2, 0.8),
    "calm": (0.0, 1.0),
    "max_zoom": (1.0, 4.0),
    "hold_seconds": (0.0, 10.0),
    "brightness": (-100, 100),
}
_CHOICES = {"mode": ("person", "group"), "capture_size": tuple(CAPTURE_SIZES), "output_size": tuple(OUTPUT_SIZES)}


@dataclass
class Settings:
    camera: str = ""  # Gerätepfad oder Name, leer = erste Kamera
    capture_size: str = "720p"
    output_size: str = "720p"
    tracking: bool = True
    mode: str = "person"
    face_height: float = 0.5
    calm: float = 0.5
    max_zoom: float = 2.5
    hold_seconds: float = 2.0
    mirror: bool = False
    brightness: int = 0
    close_to_tray: bool = True
    tray_hint_shown: bool = False

    def framing(self) -> FramingOptions:
        return FramingOptions(self.face_height, self.max_zoom, self.calm, self.hold_seconds)

    @classmethod
    def from_dict(cls, data: object) -> Settings:
        result = cls()
        if not isinstance(data, dict):
            return result
        for field in fields(cls):
            if field.name not in data:
                continue
            value, default = data[field.name], getattr(result, field.name)
            if isinstance(default, bool) or isinstance(value, bool):
                valid = isinstance(default, bool) and isinstance(value, bool)
            elif isinstance(default, (int, float)):
                low, high = _RANGES[field.name]
                valid = isinstance(value, (int, float)) and low <= value <= high
                value = type(default)(value) if valid else value
            else:
                valid = isinstance(value, str) and value in _CHOICES.get(field.name, (value,))
            if valid:
                setattr(result, field.name, value)
            else:
                log.warning("Einstellung %s hat einen ungültigen Wert, es gilt die Vorgabe", field.name)
        return result


def settings_path() -> Path:
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "Mittig" / "settings.json"
    return Path(os.environ.get("APPDATA", Path.home())) / "Mittig" / "settings.json"


def load(path: Path | None = None) -> Settings:
    path = path or settings_path()
    try:
        return Settings.from_dict(json.loads(path.read_text(encoding="utf-8")))
    except FileNotFoundError:
        return Settings()
    except (OSError, ValueError) as error:
        log.warning("Einstellungen nicht lesbar (%s), es gelten die Vorgaben", error)
        return Settings()


def save(settings: Settings, path: Path | None = None) -> None:
    path = path or settings_path()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix(".tmp")
        temporary.write_text(json.dumps(asdict(settings), indent=2, ensure_ascii=False), encoding="utf-8")
        temporary.replace(path)  # nie eine halb geschriebene Datei hinterlassen
    except OSError as error:
        log.error("Einstellungen nicht gespeichert: %s", error)
