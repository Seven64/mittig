# Installation

**Stand:** 2026-12-30. Für alle, die Mittig einrichten, aktualisieren oder entfernen wollen.
Bedienung: [Benutzerhandbuch](BENUTZERHANDBUCH.md)

Die Abschnitte bis „Wo liegt was?“ gelten für Windows. Für den Mac: [macOS](#macos)

## Voraussetzungen

| Für | Nötig |
|---|---|
| Betriebssystem | Windows 10 ab Version 1809 oder Windows 11, 64 Bit |
| Kamera | jede Webcam, die Windows erkennt |
| Rechte | normales Benutzerkonto, keine Adminrechte |
| Internet | nur für den Download |

OBS Studio, Python oder ein anderer Kameratreiber sind nicht nötig. Ist OBS schon installiert, stört das nicht.

## Installieren

1. `Mittig-Setup-<Version>.exe` aus dem [aktuellen Release](https://github.com/Seven64/mittig/releases/latest) laden.
2. [Prüfsumme vergleichen](#prüfsumme-vergleichen).
3. Die Datei starten. Meldet Windows „Der Computer wurde durch Windows geschützt“, auf „Weitere Informationen“ und dann „Trotzdem ausführen“
   klicken. Die Meldung kommt, weil das Setup nicht signiert ist.
4. Dem Assistenten folgen. „Mit Windows starten“ und das Symbol auf dem Desktop sind freiwillig.
5. Video-Apps, die gerade offen sind, einmal neu starten. Erst dann finden sie „Mittig Camera“.

Das Setup installiert nur für den angemeldeten Benutzer. Weitere Benutzer desselben Rechners installieren Mittig in ihrem eigenen Konto.

### Prüfsumme vergleichen

In PowerShell im Download-Ordner:

```powershell
Get-FileHash .\Mittig-Setup-2.0.0.exe -Algorithm SHA256
```

Der Hash muss dem Eintrag in `SHA256SUMS` beim [Release](https://github.com/Seven64/mittig/releases) entsprechen. Das schützt vor beschädigten
Downloads. Die Prüfsumme liegt neben dem Setup und beweist allein nicht, woher es stammt.

## Aktualisieren

Das neue Setup über die vorhandene Version installieren. Einstellungen bleiben erhalten. Mittig schließt sich dabei von selbst, andere Programme
nicht. Danach Video-Apps neu starten, damit sie die neue Kamera laden.

Mittig sucht nicht selbst nach Updates. Neue Versionen stehen bei den [Releases](https://github.com/Seven64/mittig/releases).

### Umstieg von Version 1

Version 1 war ein Skript und wird vom Setup nicht verändert. Der alte Ordner kann gelöscht werden. Wer OBS nur für die virtuelle Kamera
installiert hatte, braucht es nicht mehr. In der Video-App statt „OBS Virtual Camera“ jetzt „Mittig Camera“ wählen.

Angepasste Werte aus `head_tracking.py` entsprechen diesen Reglern:

| Version 1 | Mittig |
|---|---|
| `IDEAL_FACE_WIDTH_RATIO` | Größe des Gesichts, jetzt als Anteil der Bildhöhe |
| `MAX_ZOOM` | Höchster Zoom |
| `SMOOTHING_FACTOR_PAN`, `SMOOTHING_FACTOR_ZOOM` | Ruhe |
| Kamera-Index `0`, `1` | Auswahl nach Namen |

## Entfernen

*Einstellungen → Apps → Installierte Apps → Mittig → Deinstallieren*. Der Assistent trägt auch die virtuelle Kamera aus und fragt, ob die
Einstellungen gelöscht werden sollen.

Benutzt gerade eine App die Kamera, kann eine Datei `MittigCam64.dll` liegen bleiben. Nach dem Schließen dieser App lässt sich der Ordner löschen.

## Ohne Rückfragen installieren

```powershell
.\Mittig-Setup-2.0.0.exe /VERYSILENT /SUPPRESSMSGBOXES /NORESTART /TASKS="autostart"
```

Entfernen: `"%LOCALAPPDATA%\Programs\Mittig\unins000.exe" /VERYSILENT`. Die Einstellungen bleiben dabei erhalten.

## Wo liegt was?

| Ort | Inhalt |
|---|---|
| `%LOCALAPPDATA%\Programs\Mittig` | Programm, virtuelle Kamera in `kamera\<Version>`, Lizenztexte in `lizenzen` |
| `%APPDATA%\Mittig\settings.json` | Einstellungen |
| `%LOCALAPPDATA%\Mittig\logs` | Protokoll, höchstens 1,5 MB |
| `Bilder\Mittig` | gespeicherte Bilder |
| `HKEY_CURRENT_USER\Software\Classes\CLSID\{6B1F3C52-9D0E-4E57-8A4B-2F7C1D5E9A30}` | Eintrag der virtuellen Kamera |

## macOS

| Für | Nötig |
|---|---|
| Betriebssystem | macOS 15 oder neuer, Apple Silicon (M1 und neuer) oder Intel |
| Virtuelle Kamera | [OBS Studio](https://obsproject.com/download) ab Version 30 im Ordner „Programme“ |
| Kamera | jede Webcam, die macOS erkennt |

Eine eigene Kamera lädt macOS nur aus Apps, die mit einem kostenpflichtigen Apple-Entwicklerkonto signiert sind. Mittig benutzt deshalb die
Kamera, die OBS mitbringt.

### OBS einmal einrichten

1. OBS installieren und öffnen.
2. „Virtuelle Kamera starten“ klicken. macOS meldet eine blockierte Erweiterung: In den Systemeinstellungen erlauben.
3. „Virtuelle Kamera stoppen“ klicken und OBS beenden. Ab jetzt muss OBS nur noch installiert sein.

### Mittig installieren

1. Das passende DMG aus dem [aktuellen Release](https://github.com/Seven64/mittig/releases/latest) laden: `Mittig-<Version>-macOS-Apple-Silicon.dmg`
   oder `Mittig-<Version>-macOS-Intel.dmg`. Welcher Chip im Mac steckt, zeigt das Apple-Menü unter *Über diesen Mac*.
2. Prüfsumme vergleichen: `shasum -a 256 Mittig-*.dmg` muss dem Eintrag in `SHA256SUMS` entsprechen.
3. DMG öffnen und Mittig in den Ordner „Programme“ ziehen.
4. Mittig öffnen. macOS blockiert den ersten Start, weil Mittig nicht bei Apple beglaubigt ist. Danach *Systemeinstellungen → Datenschutz &
   Sicherheit* öffnen, unten auf „Dennoch öffnen“ klicken und bestätigen
   ([Anleitung von Apple](https://support.apple.com/de-de/102445)).
5. Den Kamerazugriff erlauben.
6. In der Video-App „OBS Virtual Camera“ wählen. War die App schon offen, einmal neu starten.

**Aktualisieren:** Mittig beenden und die neue Version über die alte ziehen. macOS fragt danach meist noch einmal nach dem ersten Start und der
Kamera, weil jede Version eine neue Signatur hat. Bleibt das Bild trotz Erlaubnis aus, hilft `tccutil reset Camera io.github.seven64.mittig`.

**Entfernen:** „Beim Anmelden starten“ ausschalten, Mittig beenden und in den Papierkorb legen.

| Ort | Inhalt |
|---|---|
| `/Applications/Mittig.app` | Programm, Lizenztexte in `Contents/Resources/lizenzen` |
| `~/Library/Application Support/Mittig/settings.json` | Einstellungen |
| `~/Library/Logs/Mittig` | Protokoll, höchstens 1,5 MB |
| `~/Library/LaunchAgents/io.github.seven64.mittig.plist` | Start bei der Anmeldung, falls eingeschaltet |
| `~/Pictures/Mittig` | gespeicherte Bilder |
