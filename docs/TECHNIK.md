# Technik

**Stand:** 2026-12-30. Für alle, die wissen wollen, wie Mittig arbeitet. Bauen und testen: [ENTWICKLUNG.md](ENTWICKLUNG.md)

<p>
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/architektur-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="assets/architektur-light.svg">
  <img src="assets/architektur-light.svg" alt="Webcam, Mittig, virtuelle Kamera und Video-Apps" width="100%">
</picture>
</p>

## Aufbau

| Datei | Aufgabe |
|---|---|
| [`src/mittig/engine.py`](../src/mittig/engine.py) | Bildschleife: Webcam lesen, zuschneiden, ausgeben. Startet und beendet die Erkennung |
| [`src/mittig/detector.py`](../src/mittig/detector.py) | Gesichter finden mit YuNet |
| [`src/mittig/tracking.py`](../src/mittig/tracking.py) | Person auswählen und Ausschnitt führen, reine Rechnung ohne Bilder |
| [`src/mittig/vcam.py`](../src/mittig/vcam.py) | Bilder an die virtuelle Kamera geben, Kamera registrieren, Webcams auflisten |
| [`src/mittig/vcam_macos.py`](../src/mittig/vcam_macos.py) | Dasselbe für macOS, über die Kamera von OBS |
| [`src/mittig/ui.py`](../src/mittig/ui.py) | Fenster und Infobereich |
| [`src/mittig/settings.py`](../src/mittig/settings.py), [`system.py`](../src/mittig/system.py) | Einstellungen, Protokoll, Autostart, nur eine Instanz |
| [`native/vcam/`](../native/vcam) | Die virtuelle Kamera für Windows, eine DLL in C++ |
| [`native/macos/`](../native/macos) | Bindeglied zu macOS in Objective-C++: Kamerazugriff, Kameraliste, Ausgabe |

## Vom Bild zum Ausschnitt

**1. Erkennen.** Ein eigener Thread nimmt höchstens 15-mal pro Sekunde das neueste Bild, verkleinert es auf 480 Pixel Breite und sucht Gesichter
mit [YuNet](https://github.com/opencv/opencv_zoo/tree/main/models/face_detection_yunet). Das dauert auf einem aktuellen Notebook etwa 8 ms. Wird
es knapp, sinkt die Zahl der Erkennungen, nicht die Bildrate.

**2. Auswählen.** `Selector` bleibt bei dem Gesicht, das dem letzten am nächsten liegt, gemessen in Gesichtsbreiten. Erst nach 1,5 Sekunden ohne
dieses Gesicht zählt wieder das größte. Im Gruppenmodus wird ein Rahmen um alle Gesichter gelegt.

**3. Führen.** `Framer` berechnet daraus Mitte und Zoom:

- Der Zoom richtet sich nach der **Höhe** des Gesichts. Die Breite schrumpft, sobald jemand zur Seite schaut, und würde den Zoom pumpen lassen.
- Eine **Totzone** von 3,5 % des Ausschnitts und 8 % beim Zoom fängt Wackeln ab.
- Die Bewegung folgt einer **kritisch gedämpften Feder**: Sie fährt weich an, bremst weich ab und schwingt nicht über. Gerechnet wird mit der
  verstrichenen Zeit, das Ergebnis hängt also nicht von der Bildrate ab.
- Fehlt das Gesicht, steht die Kamera still und fährt erst nach der eingestellten Zeit zum ganzen Bild zurück.

**4. Zuschneiden.** Der Ausschnitt wird mit Bruchteilen von Pixeln berechnet und in einem Schritt skaliert. Auf ganze Pixel gerundet würden
langsame Fahrten sichtbar ruckeln.

## Virtuelle Kamera unter Windows

„Mittig Camera“ ist ein DirectShow-Quellfilter. Öffnet eine App die Kamera, lädt Windows die DLL **in den Prozess dieser App**. Dort holt sie die
Bilder aus einem gemeinsamen Speicherbereich, den Mittig füllt.

- **64 und 32 Bit:** Es gibt zwei DLLs, weil 32-Bit-Apps keine 64-Bit-DLL laden können.
- **Registrierung je Benutzer** unter `HKEY_CURRENT_USER\Software\Classes`. Deshalb sind keine Adminrechte nötig. Apps, die „Als Administrator“
  laufen, lesen diesen Bereich nicht und sehen die Kamera nicht.
- **Formate:** NV12, YUY2 und RGB24 in 1280 × 720, 1920 × 1080, 960 × 540, 640 × 360 und 640 × 480 mit 5 bis 30 Bildern pro Sekunde. Die Größe,
  in der Mittig sendet, steht an erster Stelle. Weicht das Seitenverhältnis ab, wird mittig zugeschnitten.
- **Ohne laufende App** zeigt die Kamera nach zwei Sekunden ein Hinweisbild.

### Gemeinsamer Speicher

Name `Local\MittigCam.v1`, Größe 4096 + 3 × 3 110 400 Byte. Alle Zahlen little-endian. Die Definition steht in
[`shared.h`](../native/vcam/shared.h) und gleichlautend in `vcam.py`.

| Position | Typ | Feld | Inhalt |
|---|---|---|---|
| 0 | u32 | `magic` | `0x3147544D`, „MTG1“ |
| 4 | u32 | `latest` | Puffer mit dem neuesten fertigen Bild, 0 bis 2 |
| 8 | u64 | `sequence` | steigt mit jedem Bild |
| 16 | u64 | `writerTick` | `GetTickCount64` beim letzten Bild |
| 24 | u64 | `readerTick` | `GetTickCount64` beim letzten Abruf, daraus wird „Wird gerade benutzt“ |
| 32 | u32 × 3 | `width` | Bildbreite je Puffer |
| 44 | u32 × 3 | `height` | Bildhöhe je Puffer |
| 4096 | 3 Puffer | Bilder | I420 nach BT.601, je 3 110 400 Byte |

Mittig schreibt immer in den Puffer nach `latest` und setzt `latest` erst danach. Ein Leser hat damit mindestens eine volle Bilddauer Zeit, bevor
sein Puffer wieder an die Reihe kommt. Sperren gibt es nicht, eine hängende App kann Mittig also nicht aufhalten.

**Wer mitlesen kann:** Der Bereich ist für alle Programme desselben angemeldeten Benutzers lesbar, wie jede normale Kamera auch.

## Virtuelle Kamera unter macOS

Die Kamera-Erweiterung von OBS Studio (ab Version 30) hat zwei Datenströme: Einer geht an die Video-Apps, der andere nimmt Bilder entgegen.
Mittig sucht über CoreMediaIO das Gerät „OBS Virtual Camera“ und legt seine Bilder in die Warteschlange des zweiten Stroms.

- **Format:** BGRA in 1920 × 1080, so meldet OBS die Kamera an. Sendet Mittig in 720p, wird vorher vergrößert.
- **Verbindung:** Fehlt die Kamera, versucht Mittig es alle zwei Sekunden neu. Nimmt sie drei Sekunden lang nichts an, wird neu verbunden.
- **Ohne Mittig** zeigt die Kamera das Hinweisbild von OBS.
- **„Wird gerade benutzt“** gibt es nicht, weil macOS das nicht meldet.
- **Webcams** liest OpenCV über AVFoundation. Die Kameraliste sortiert `mittigcam.mm` wie OpenCV, damit die Nummern übereinstimmen.

## Einstellungen

Windows: `%APPDATA%\Mittig\settings.json`, macOS: `~/Library/Application Support/Mittig/settings.json`. Unbekannte Felder werden übergangen, ungültige Werte einzeln durch die Vorgabe ersetzt.

| Feld | Vorgabe | Erlaubt |
|---|---|---|
| `camera` | `""` | Gerätepfad oder Name, leer für die erste Kamera |
| `capture_size` | `"720p"` | `"480p"`, `"720p"`, `"1080p"` |
| `output_size` | `"720p"` | `"720p"`, `"1080p"` |
| `tracking` | `true` | |
| `mode` | `"person"` | `"person"`, `"group"` |
| `face_height` | `0.5` | 0.2 bis 0.8 |
| `calm` | `0.5` | 0 bis 1 |
| `max_zoom` | `2.5` | 1 bis 4 |
| `hold_seconds` | `2.0` | 0 bis 10 |
| `mirror` | `false` | |
| `brightness` | `0` | -100 bis 100 |
| `close_to_tray` | `true` | |
| `tray_hint_shown` | `false` | merkt sich, dass der Hinweis zum Infobereich schon kam |

## Warum so?

| Entscheidung | Grund |
|---|---|
| **Eigener Treiber statt OBS** | Ein Setup statt zwei, kein fremder Name in der Kameraliste. `pyvirtualcam` steht unter GPL und hätte die MIT-Lizenz der App verdrängt |
| **Unter macOS doch OBS** | Eine eigene Kamera-Erweiterung lädt macOS nur mit Zertifikat und Freigabe aus einem kostenpflichtigen Apple-Entwicklerkonto. `pyvirtualcam` bleibt wegen der GPL außen vor, die Anbindung ist selbst geschrieben |
| **DirectShow statt der neuen Kamera-Schnittstelle von Windows 11** | Läuft auch unter Windows 10 und ohne Adminrechte. Der Preis: Die Kamera-App von Windows zeigt sie nicht |
| **YuNet statt Haar-Kaskade** | Erkennt auch gedrehte und teilweise verdeckte Gesichter, mit 230 KB klein und ohne Grafikkarte schnell genug |
| **Python mit Qt** | Knüpft an Version 1 an, und OpenCV erledigt die Rechenarbeit in C++ |
