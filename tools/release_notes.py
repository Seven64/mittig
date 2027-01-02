"""Prüft Tag gegen Version und gibt den Abschnitt aus dem Changelog als Release-Text aus.

Aufruf: python tools/release_notes.py v2.0.0 [signiert]"""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HINT = """
---

**Windows:** `Mittig-Setup-{version}.exe` laden und starten. {signature}
**macOS ab 15:** `Mittig-{version}-macOS-Apple-Silicon.dmg` (M1 und neuer) oder `Mittig-{version}-macOS-Intel.dmg`
laden. Zusätzlich nötig ist OBS Studio: [Installation unter macOS](https://github.com/Seven64/mittig/blob/main/docs/INSTALLATION.md#macos).

Die DMGs sind nicht bei Apple beglaubigt, macOS blockiert deshalb den ersten Start. Vor dem Öffnen die
[Prüfsumme vergleichen](https://github.com/Seven64/mittig/blob/main/docs/INSTALLATION.md#prüfsumme-vergleichen).
"""
SIGNED = "Die Datei ist signiert, Windows kann bei einer neuen Version trotzdem anfangs warnen."
UNSIGNED = "Die Datei ist nicht signiert, Windows warnt deshalb."


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    version = re.search(r'__version__ = "([^"]+)"', (ROOT / "src/mittig/__init__.py").read_text("utf-8"))[1]
    if sys.argv[1] != f"v{version}":
        sys.exit(f"Tag {sys.argv[1]} passt nicht zur Version {version} in src/mittig/__init__.py")
    changelog = (ROOT / "CHANGELOG.md").read_text("utf-8")
    section = re.search(rf"^## \[{re.escape(version)}\][^\n]*\n(.*?)(?=^## \[|\Z)", changelog, re.M | re.S)
    if not section or not section[1].strip():
        sys.exit(f"In CHANGELOG.md fehlt der Abschnitt [{version}]")
    signature = SIGNED if "signiert" in sys.argv[2:] else UNSIGNED
    print(section[1].strip() + "\n" + HINT.format(version=version, signature=signature))


if __name__ == "__main__":
    main()
