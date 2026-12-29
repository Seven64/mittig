# Installation

**Stand:** 2026-12-29, Version 2.0.0. Für alle, die Mittig einrichten, aktualisieren oder entfernen wollen.
Bedienung: [Benutzerhandbuch](BENUTZERHANDBUCH.md)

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
