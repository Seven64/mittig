# Entwicklung

**Stand:** 2026-12-30. Für alle, die Mittig ändern oder selbst bauen wollen. Aufbau und Entscheidungen: [TECHNIK.md](TECHNIK.md)

## Einrichten

Voraussetzungen: Windows 64 Bit oder macOS ab 15, Git und [uv](https://docs.astral.sh/uv/). Python und den C++-Compiler (Zig) holt `uv` selbst, Visual Studio ist
nicht nötig. Auf dem Mac kommen die Xcode Command Line Tools dazu: `xcode-select --install`. Alle `uv`-Befehle sind auf beiden Systemen gleich.

```powershell
git clone https://github.com/Seven64/mittig.git
cd mittig
uv sync
uv run python tools/build.py kamera
uv run python -m mittig
```

Beim ersten Start meldet Mittig, dass die virtuelle Kamera fehlt. „Kamera einrichten“ registriert die DLLs aus `build/kamera`. Der erste Bau
dauert einige Minuten, weil Zig seine Laufzeitbibliothek übersetzt.

Ohne Webcam geht es mit einer Videodatei: `uv run python -m mittig --quelle video/VCbhYCzgBF.mp4`

## Testen

```powershell
uv run ruff check .
uv run ruff format --check .
uv run pytest
```

| Datei | Prüft |
|---|---|
| `tests/test_tracking.py` | Auswahl und Bewegung: Grenzen, Bildrate, Totzone, verlorenes Gesicht, Gruppe |
| `tests/test_engine.py` | Zuschnitt auf Bruchteile von Pixeln, ganze Bildkette mit Videodatei, Pause, Fehlerfälle |
| `tests/test_vcam.py` | Gemeinsamer Speicher und der ganze Weg bis in eine fremde App. Dieser Teil läuft nur mit registrierter Kamera |
| `tests/test_vcam_macos.py` | Ausgabe an die Kamera von OBS, der letzte Teil nur mit eingerichteter Kamera |
| `tests/test_system.py` | Autostart unter macOS |
| `tests/test_settings.py` | Laden, Speichern, kaputte Dateien |

Kein Test schaltet die Webcam ein.

## Bauen

```powershell
uv run python tools/build.py          # Kamera, App und Setup, Ergebnis in build\setup
uv run python tools/check_setup.py build/setup/Mittig-Setup-2.0.0.exe
```

Das Setup braucht [Inno Setup 6](https://jrsoftware.org/isinfo.php). `check_setup.py` installiert es, prüft das Bild der virtuellen Kamera und
entfernt alles wieder. **Nicht ausführen, wenn Mittig auf dem Rechner normal genutzt wird:** Es würde diese Installation ersetzen und entfernen.

**macOS:** `uv run python tools/build.py` erzeugt `build/setup/Mittig-<Version>-macOS-<Chip>.dmg`, jeweils für den Chip des Macs, auf dem es
läuft. `uv run python tools/check_dmg.py build/setup/*.dmg` startet die App daraus und sucht das Gesicht aus dem Demo-Video auf dem Bildschirm.
Die App ist nur ad hoc signiert. Die Ausgabe an die Kamera von OBS prüft die CI nicht, weil dort niemand die Erweiterung freigeben kann. Vor
einem Release deshalb an einem Mac mit OBS `uv run pytest` ausführen und das Bild in einer Video-App ansehen.

| Befehl | Erzeugt |
|---|---|
| `uv run python tools/brand.py` | Logo, App-Icon, Bilder des Installers, Diagramme |
| `uv run python tools/screenshots.py` | Bildschirmfotos der Dokumentation, mit dem Demo-Video als Quelle |

Nach einer Änderung am gemeinsamen Speicher müssen `native/vcam/shared.h`, `src/mittig/vcam.py` und die Tabelle in
[TECHNIK.md](TECHNIK.md#gemeinsamer-speicher) zusammenpassen. Ändert sich die Bedeutung eines Felds, braucht der Bereich einen neuen Namen
(`MittigCam.v2`), sonst liest eine alte, noch geladene DLL falsche Daten.

## Veröffentlichen

1. Version in `src/mittig/__init__.py` setzen und in `CHANGELOG.md` den Abschnitt `## [x.y.z] - Datum` schreiben. Er wird zum Release-Text.
2. Auf `main` zusammenführen und warten, bis die CI grün ist.
3. Tag setzen: `git tag vx.y.z` und `git push origin vx.y.z`.

Der Lauf [release.yml](../.github/workflows/release.yml) baut alles neu, installiert das Setup zur Probe und legt das Release mit Setup,
beiden DMGs und `SHA256SUMS` an. Ist Azure eingerichtet, signiert er auch: [CODE-SIGNING.md](CODE-SIGNING.md). Passt der Tag nicht zur Version oder fehlt der Abschnitt im Changelog, bricht er vorher ab.
