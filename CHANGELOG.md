# Changelog

Alle wichtigen Änderungen an Mittig. Aufbau nach [Keep a Changelog](https://keepachangelog.com/de/1.1.0/). Setup-Dateien und Prüfsummen stehen
beim jeweiligen [Release](https://github.com/Seven64/mittig/releases).

## [Unveröffentlicht]

### Hinzugefügt

- **App für macOS ab Version 15**, als DMG für Apple Silicon und Intel. Das Bild geht dort an „OBS Virtual Camera“, OBS Studio muss deshalb
  installiert sein: [Installation unter macOS](https://github.com/Seven64/mittig/blob/main/docs/INSTALLATION.md#macos).
- Release-Ablauf, vorbereitet für ein signiertes Setup ([CODE-SIGNING.md](https://github.com/Seven64/mittig/blob/main/docs/CODE-SIGNING.md)).

### Geändert

- Liefert die Webcam fünf Sekunden lang kein Bild, gilt sie als ausgefallen, auch wenn ein einzelner Leseversuch hängt.

## [2.0.0] - 2026-12-29

**Neuer Name:** Aus „Head-Tracking“ wird **Mittig**. Links auf das alte Repository führen automatisch weiter.

**Umstieg:** Mittig ist jetzt ein Windows-Programm mit Setup. OBS und Python sind nicht mehr nötig. In der Video-App „Mittig Camera“ statt
„OBS Virtual Camera“ wählen: [Umstieg von Version 1](https://github.com/Seven64/mittig/blob/main/docs/INSTALLATION.md#umstieg-von-version-1).

### Hinzugefügt

- **Setup für Windows 10 und 11**, ohne Adminrechte, auf Deutsch und Englisch.
- **Eigene virtuelle Kamera „Mittig Camera“** für 64- und 32-Bit-Apps. Mehrere Apps können sie gleichzeitig nutzen. Läuft Mittig nicht, zeigt sie
  einen Hinweis.
- **Fenster mit Vorschau und Reglern**, helles und dunkles Design. Änderungen wirken sofort und bleiben gespeichert.
- **Pause**, die die Webcam wirklich abschaltet.
- **Gruppenmodus**, der alle Gesichter im Bild hält.
- **Webcam nach Namen wählen.** Mittig findet sie auch wieder, wenn sich die Reihenfolge der Kameras ändert.
- Helligkeit, Spiegeln, Ausgabe in 1080p, Bilder speichern, Infobereich, Start mit Windows, Protokolldatei.
- Logo, App-Symbol und neue Dokumentation.

### Geändert

- Gesichter findet jetzt YuNet statt der Haar-Kaskade, auch schräg oder teilweise verdeckt.
- Die Erkennung läuft neben dem Video und bremst es nicht mehr.
- Der Zoom richtet sich nach der Höhe des Gesichts und bleibt ruhig, wenn man zur Seite schaut.
- Das ursprüngliche Skript für macOS und Linux liegt unverändert in `legacy/`.

### Behoben

- Verschwand das Gesicht kurz, fuhr das Bild sofort zur Mitte. Jetzt wartet die Kamera.
- Kam jemand näher an die Kamera, sprang das Bild zu dieser Person. Jetzt bleibt es bei der bisherigen.
- Langsame Bewegungen ruckelten, weil der Ausschnitt auf ganze Pixel sprang.
- Die Geschwindigkeit hing von der Bildrate der Webcam ab.
- Eine abgezogene Webcam beendete das Programm. Jetzt versucht Mittig es alle zwei Sekunden neu.

### Entfernt

- `config/default_config.yaml`. Die Datei wurde nie gelesen, die Einstellungen stehen jetzt im Fenster.

## [1.0.0] - 2025-11-11

Erste Fassung als Python-Skript „Head-Tracking“ mit OBS als virtueller Kamera.
