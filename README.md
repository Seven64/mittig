<h1 align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/logo-white.svg">
    <source media="(prefers-color-scheme: light)" srcset="docs/assets/logo-black.svg">
    <img src="docs/assets/logo-black.svg" alt="Mittig" height="64">
  </picture>
</h1>

<p align="center"><b>Deutsch</b> · <a href="README.en.md">English</a></p>

<p align="center">
  Die Webcam folgt deinem Gesicht: Zoom und Schwenk laufen von selbst.<br>
  Für Windows mit eigener virtueller Kamera, für macOS über die Kamera von OBS Studio. Ohne Cloud.
</p>

<p align="center">
  <a href="https://github.com/Seven64/mittig/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/Seven64/mittig/ci.yml?branch=main&amp;label=CI&amp;labelColor=0A0A0A&amp;color=5A5A57" alt="Stand der CI"></a>
  <a href="https://github.com/Seven64/mittig/releases/latest"><img src="https://img.shields.io/github/v/release/Seven64/mittig?label=Release&amp;labelColor=0A0A0A&amp;color=5A5A57" alt="Aktuelles Release"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/Lizenz-MIT-5A5A57?labelColor=0A0A0A" alt="Lizenz: MIT"></a>
  <img src="https://img.shields.io/badge/Windows-10%20%7C%2011-5A5A57?labelColor=0A0A0A" alt="Windows 10 und 11">
  <img src="https://img.shields.io/badge/macOS-ab%2015-5A5A57?labelColor=0A0A0A" alt="macOS ab 15">
</p>

<p align="center">
  <a href="#quickstart">Quickstart</a> ·
  <a href="#so-funktioniert-es">So funktioniert es</a> ·
  <a href="#bedienung">Bedienung</a> ·
  <a href="#grenzen">Grenzen</a> ·
  <a href="#dokumentation">Dokumentation</a>
</p>

![Mittig mit eingeblendetem Ausschnitt und erkanntem Gesicht](docs/images/kamerabild.png)

> [!NOTE]
> Mittig hieß bis Version 1 „Head-Tracking“ und war ein Python-Skript, das OBS brauchte. Alte Links führen automatisch hierher.
> Das alte Skript, auch für Linux, liegt weiter unter [`legacy/`](legacy/README.md).

## Übersicht

| Bereich | Was Mittig kann |
|---|---|
| **Verfolgung** | Findet Gesichter in Echtzeit, hält deins in der Bildmitte und zoomt passend. Kleines Wackeln bewegt die Kamera nicht |
| **Eine Person oder alle** | Bleibt bei dir, auch wenn jemand durchs Bild läuft, oder zeigt immer die ganze Gruppe |
| **Virtuelle Kamera** | Erscheint als „Mittig Camera“ in Video-Apps und Browsern, unter macOS als „OBS Virtual Camera“. Mehrere Apps können sie gleichzeitig nutzen |
| **Pause** | Schaltet die Webcam wirklich ab. Die anderen sehen ein neutrales Bild |
| **Bild** | Ausgabe in 720p oder 1080p, Helligkeit, Spiegeln, Einzelbilder speichern |
| **Alltag** | Läuft im Infobereich weiter, startet auf Wunsch bei der Anmeldung, helles und dunkles Design |
| **Datenschutz** | Alles bleibt auf dem Rechner. Kein Konto, keine Telemetrie, keine Aufzeichnung |

## Quickstart

**macOS:** Die Schritte stehen unter [Installation, macOS](docs/INSTALLATION.md#macos). Der Rest dieses Abschnitts gilt für Windows.

Voraussetzung: Windows 10 (ab Version 1809) oder Windows 11 mit 64 Bit und eine Webcam.

**1. Installieren**

`Mittig-Setup-<Version>.exe` aus dem [aktuellen Release](https://github.com/Seven64/mittig/releases/latest) laden und starten. Die Datei ist
nicht signiert, Windows warnt deshalb: [Prüfsumme vergleichen](docs/INSTALLATION.md#prüfsumme-vergleichen), dann „Weitere Informationen“ und
„Trotzdem ausführen“.

**2. Webcam wählen**

Mittig öffnet sich und zeigt das Bild. Bei mehreren Kameras rechts oben die richtige auswählen.

**3. In der Video-App „Mittig Camera“ einstellen**

Zum Beispiel in den Geräteeinstellungen von Teams, Zoom oder Meet. War die App schon offen, einmal neu starten. Mittig muss laufen, darf aber
im Infobereich liegen.

Weiter geht es im [Benutzerhandbuch](docs/BENUTZERHANDBUCH.md).

## So funktioniert es

<p>
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/ausschnitt-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="docs/assets/ausschnitt-light.svg">
  <img src="docs/assets/ausschnitt-light.svg" alt="Links das Kamerabild mit einer Person am Rand und gestricheltem Ausschnitt, rechts das Ergebnis: dieselbe Person größer und in der Mitte." width="100%">
</picture>
</p>

Mittig bewegt nicht die Kamera, sondern wählt einen Ausschnitt aus ihrem Bild. Er fährt weich an und bremst weich ab, egal wie viele Bilder die
Webcam liefert.

<p>
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/architektur-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="docs/assets/architektur-light.svg">
  <img src="docs/assets/architektur-light.svg" alt="Die Webcam liefert das Bild an Mittig. Mittig findet das Gesicht, wählt die Person, führt den Ausschnitt weich und schneidet zu. Über gemeinsamen Speicher geht das Bild an die virtuelle Kamera und von dort an Teams, Zoom, Browser, OBS und andere Apps." width="100%">
</picture>
</p>

- **Die Erkennung bremst das Video nicht.** Sie läuft neben der Bildschleife und nimmt immer nur das neueste Bild.
- **Unter Windows ist die virtuelle Kamera ein eigener, kleiner Treiber** ohne fremde Software. Er liegt offen im Ordner [`native/vcam`](native/vcam).
- **Bilder verlassen den Rechner nicht.** Sie gehen über den Arbeitsspeicher direkt an die Video-App.

Einzelheiten: [Technik](docs/TECHNIK.md).

## Bedienung

| Taste | Wirkung |
|---|---|
| `P` | Pause: Webcam aus, die anderen sehen ein neutrales Bild |
| `T` | Verfolgung ein oder aus |
| `V` | Zwischen Ergebnis und Kamerabild wechseln |
| `S` | Bild speichern, im Ordner `Bilder\Mittig` |
| `F1` | Anleitung |
| `Strg`+`Q`, am Mac `⌘`+`Q` | Beenden |

Die Regler rechts wirken sofort und bleiben gespeichert. Was sie tun: [Bildführung einstellen](docs/BENUTZERHANDBUCH.md#4-bildführung-einstellen).

<details>
<summary><b>Weitere Bilder der Oberfläche</b></summary>

| | |
|---|---|
| ![Ergebnis](docs/images/ergebnis.png) | ![Dunkles Design](docs/images/dunkel.png) |
| Ergebnis: Das sehen die anderen | Dunkles Design, folgt der Windows-Einstellung |

Demo-Video der ersten Version: [ansehen](video/VCbhYCzgBF.mp4)

</details>

## Grenzen

- **Unter macOS ist OBS Studio nötig.** Eine eigene Kamera lädt macOS nur aus Apps, die mit einem kostenpflichtigen Apple-Entwicklerkonto
  signiert sind. OBS muss installiert sein, aber nicht laufen.
- **Windows: Nur Desktop-Apps und Browser.** Die Kamera-App von Windows und andere Store-Apps, die nur den neuen Kameraweg von Windows nutzen, zeigen
  „Mittig Camera“ nicht an.
- **Zoom kostet Schärfe.** Mittig vergrößert einen Ausschnitt. Mit einer Webcam in 1080p bleibt mehr übrig als mit 720p.
- **Noch nicht signiert.** Der Ablauf ist vorbereitet, das Zertifikat fehlt noch: [CODE-SIGNING.md](docs/CODE-SIGNING.md)
- **Windows auf ARM** ist nicht getestet.

## Dokumentation

| Für | Dokument |
|---|---|
| Anwender | [Installation, Update, Entfernen](docs/INSTALLATION.md), [Benutzerhandbuch](docs/BENUTZERHANDBUCH.md), [Hilfe bei Problemen](docs/BENUTZERHANDBUCH.md#7-hilfe-bei-problemen) |
| Neugierige | [Technik](docs/TECHNIK.md), [Änderungen je Version](CHANGELOG.md) |
| Entwicklung | [Bauen, testen, veröffentlichen](docs/ENTWICKLUNG.md), [Logo und Bilder](docs/assets/README.md) |

## Hilfe und Sicherheit

Fehler und Wünsche: [Issue anlegen](https://github.com/Seven64/mittig/issues/new/choose). Sicherheitslücken bitte nicht öffentlich melden,
sondern wie in [SECURITY.md](.github/SECURITY.md) beschrieben.

## Lizenz

[MIT](LICENSE). Fremde Bestandteile stehen in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
