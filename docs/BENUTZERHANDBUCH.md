# Benutzerhandbuch

**Stand:** 2026-12-29, Version 2.0.0. Für alle, die Mittig in Videokonferenzen oder Streams nutzen. Noch nicht installiert:
[Installation](INSTALLATION.md)

> [!NOTE]
> **Am Mac** gilt dieses Handbuch mit diesen Unterschieden: Die Kamera heißt in Video-Apps „OBS Virtual Camera“ statt „Mittig Camera“. Statt
> im Infobereich läuft Mittig in der Menüleiste weiter, ein Klick auf das Symbol zeigt „Pause“ und „Beenden“, ein Klick auf das Dock holt das
> Fenster zurück. Beendet wird mit `⌘`+`Q`. Weitere Punkte stehen unter [Hilfe am Mac](#am-mac).

## Inhalt

1. [Loslegen](#1-loslegen)
2. [Das Fenster](#2-das-fenster)
3. [Mittig in der Video-App auswählen](#3-mittig-in-der-video-app-auswählen)
4. [Bildführung einstellen](#4-bildführung-einstellen)
5. [Pause und Datenschutz](#5-pause-und-datenschutz)
6. [Im Hintergrund laufen lassen](#6-im-hintergrund-laufen-lassen)
7. [Hilfe bei Problemen](#7-hilfe-bei-problemen)

## 1. Loslegen

1. Mittig über das Startmenü öffnen. Nach kurzer Zeit erscheint dein Bild.
2. Rechts oben unter „Webcam“ die richtige Kamera wählen, falls es mehrere gibt.
3. In der Video-App „Mittig Camera“ [als Kamera einstellen](#3-mittig-in-der-video-app-auswählen).

Bewege dich ein wenig: Der Ausschnitt folgt deinem Gesicht. Mehr ist nicht nötig, alles Weitere sind Feinheiten.

## 2. Das Fenster

![Hauptfenster mit Ergebnis](images/ergebnis.png)

Links steht das Bild, rechts stehen die Einstellungen. Der Punkt oben zeigt, ob gerade eine andere App die Kamera benutzt:

| Anzeige | Bedeutung |
|---|---|
| **Bereit** | Das Bild läuft, keine App ruft es ab |
| **Wird gerade benutzt** (grün) | Mindestens eine App zeigt dein Bild |
| **Pause** | Die Webcam ist aus |
| **Kein Kamerabild** (rot) | Die Webcam fehlt oder wird von einer anderen App belegt. Mittig versucht es alle zwei Sekunden neu |

Unter dem Bild:

| Schaltfläche | Taste | Wirkung |
|---|---|---|
| **Pause** | `P` | Webcam aus, die anderen sehen ein neutrales Bild |
| **Verfolgung** | `T` | Aus: Mittig fährt zurück und zeigt das ganze Bild |
| **Bild speichern** | `S` | Speichert das Ergebnis als PNG in `Bilder\Mittig` |
| **Ergebnis** / **Kamerabild** | `V` | Wechselt die Ansicht im Fenster. Auf die Video-App hat das keinen Einfluss |

„Kamerabild“ zeigt das ganze Bild der Webcam. Der helle Bereich ist der Ausschnitt, den die anderen sehen. Das verfolgte Gesicht hat einen
durchgezogenen Rahmen, weitere Gesichter einen gestrichelten.

![Kamerabild mit Ausschnitt](images/kamerabild.png)

## 3. Mittig in der Video-App auswählen

Die Kamera heißt überall „Mittig Camera“. War die App beim Installieren von Mittig schon offen, starte sie einmal neu.

| App | Wo |
|---|---|
| **Teams** | Einstellungen → Geräte → Kamera |
| **Zoom** | Einstellungen → Video → Kamera |
| **Google Meet und andere im Browser** | Zahnrad → Video. Der Browser fragt beim ersten Mal nach der Erlaubnis |
| **Discord** | Benutzereinstellungen → Sprache & Video → Kamera |
| **OBS** | Quellen → + → Videoaufnahmegerät |

Die Menüs können je nach Version anders heißen.

- **Mittig zuerst starten.** Sonst zeigt die Kamera nur den Hinweis „Kein Bild“. Sobald Mittig läuft, erscheint dein Bild von selbst.
- **Automatische Bildausschnitte der Video-App ausschalten**, zum Beispiel „Autoframing“. Zwei Automatiken arbeiten gegeneinander.
- **Hintergrund weichzeichnen** kann weiter die Video-App übernehmen.

## 4. Bildführung einstellen

Alle Regler wirken sofort. „Auf Vorgaben zurücksetzen“ stellt den Anfangszustand her, die gewählte Webcam bleibt.

| Einstellung | Vorgabe | Wirkung |
|---|---|---|
| **Folgt** | einer Person | „einer Person“ bleibt bei dir. „allen im Bild“ zeigt immer alle Gesichter |
| **Größe des Gesichts** | 50 % | Anteil deines Gesichts an der Bildhöhe. Kleiner zeigt mehr von Schultern und Raum |
| **Ruhe** | mittel | „flink“ folgt schnell, etwa beim Vorführen. „ruhig“ wirkt wie eine geführte Kamera |
| **Höchster Zoom** | 2,5 × | Begrenzt die Vergrößerung. Kleiner bleibt schärfer |
| **Warten ohne Gesicht** | 2,0 s | So lange steht die Kamera still, wenn dein Gesicht nicht zu sehen ist. Danach zeigt sie das ganze Bild |

| Bild | Vorgabe | Wirkung |
|---|---|---|
| **Auflösung** (Webcam) | 1280 × 720 | 1920 × 1080 gibt beim Zoomen mehr Schärfe, braucht aber mehr Rechenzeit. 640 × 480 hilft bei sehr alten Kameras |
| **Größe** (Ausgabe) | 1280 × 720 | Größe von „Mittig Camera“. Videokonferenzen nutzen meist höchstens 720p |
| **Helligkeit** | 0 | Hellt dunkle Bereiche auf oder dunkelt ab, Schwarz und Weiß bleiben erhalten |
| **Bild spiegeln** | aus | Spiegelt das Bild für alle. Viele Video-Apps spiegeln deine eigene Vorschau ohnehin |

**Gute Ausgangspunkte**

| Situation | Größe des Gesichts | Ruhe | Folgt |
|---|---|---|---|
| Besprechung am Schreibtisch | 50 % | mittel | einer Person |
| Vortrag im Stehen | 30 % | flink | einer Person |
| Zu zweit vor einer Kamera | 40 % | ruhig | allen im Bild |

**Mehrere Personen:** Bei „einer Person“ wählt Mittig zuerst das größte Gesicht und bleibt dabei, auch wenn jemand näher an die Kamera kommt.
Bist du länger als 1,5 Sekunden weg, folgt Mittig der Person, die noch zu sehen ist. Mittig unterscheidet Gesichter nach ihrer Position im Bild
und erkennt keine bestimmten Menschen.

## 5. Pause und Datenschutz

![Pause](images/pause.png)

**Pause schaltet die Webcam ab.** Auch ihre Leuchte geht aus. Die anderen sehen eine schwarze Fläche mit Pausenzeichen, die Verbindung zur
Video-App bleibt bestehen.

- Mittig sendet nichts ins Internet und lädt nichts nach. Die Erkennung läuft auf deinem Rechner.
- Es gibt keine Aufzeichnung. Nur „Bild speichern“ legt eine Datei an.
- Das Protokoll enthält Zeitpunkte, den Namen der Webcam und Fehler, aber keine Bilder.
- **Solange Mittig läuft und nicht pausiert, ist die Webcam an**, auch im Infobereich und ohne Videokonferenz. Willst du das nicht, drücke auf
  „Pause“ oder beende Mittig.

## 6. Im Hintergrund laufen lassen

Beim Schließen des Fensters läuft Mittig im Infobereich neben der Uhr weiter. Ein Klick auf das Symbol öffnet das Fenster, ein Rechtsklick zeigt
„Pause“ und „Beenden“. Soll Mittig beim Schließen enden, „Beim Schließen weiterlaufen“ ausschalten.

„Mit Windows starten“ öffnet Mittig nach der Anmeldung direkt im Infobereich. Die Webcam ist dann ab der Anmeldung an.

## 7. Hilfe bei Problemen

| Problem | Abhilfe |
|---|---|
| „Mittig Camera“ fehlt in der Video-App | App ganz beenden und neu starten, auch im Infobereich. Zeigt Mittig rechts oben einen roten Hinweis, auf „Kamera einrichten“ klicken |
| „Mittig Camera“ fehlt in der Kamera-App von Windows | Das ist normal, siehe [Grenzen](../README.md#grenzen). Zum Testen einen Browser oder die Video-App nehmen |
| Die Video-App zeigt „Kein Bild. Bitte die App ‚Mittig‘ starten.“ | Mittig starten |
| „lässt sich nicht öffnen“ | Eine andere App benutzt die Webcam. In der Video-App „Mittig Camera“ statt der echten Webcam wählen |
| „Keine Webcam gefunden“ | Kamera neu anstecken. In Windows unter *Einstellungen → Datenschutz und Sicherheit → Kamera* den Zugriff für Desktop-Apps erlauben |
| Mein Gesicht wird nicht erkannt | Für Licht von vorn sorgen und zur Kamera schauen. Unter „Kamerabild“ siehst du, was Mittig erkennt |
| Das Bild ruckelt | Auflösung der Webcam auf 1280 × 720 stellen. Mehr Licht hilft auch: Viele Webcams liefern im Dunkeln weniger Bilder |
| Das Bild ist unscharf | „Größe des Gesichts“ oder „Höchster Zoom“ verringern, Webcam auf 1920 × 1080 stellen |
| Der Ausschnitt ist unruhig | „Ruhe“ erhöhen |
| Die Kamera folgt der falschen Person | Kurz auf „Verfolgung“ aus und wieder ein klicken. Mittig wählt dann das größte Gesicht |

### Am Mac

| Problem | Abhilfe |
|---|---|
| Roter Hinweis zu „OBS Virtual Camera“ | [OBS einmal einrichten](INSTALLATION.md#obs-einmal-einrichten). Der Hinweis verschwindet dann von selbst |
| Die Video-App zeigt das Hinweisbild von OBS | Mittig starten. Die virtuelle Kamera in OBS selbst muss gestoppt sein, sonst senden beide |
| „Mittig darf die Kamera nicht benutzen“ | *Systemeinstellungen → Datenschutz & Sicherheit → Kamera*: Mittig erlauben und neu starten |
| Es steht immer „Bereit“, obwohl eine App das Bild zeigt | Das ist normal, macOS meldet nicht, ob jemand zuschaut |
| „Beim Anmelden starten“ ist grau | Mittig in den Ordner „Programme“ ziehen und von dort öffnen |

Hilft das nicht, bitte ein [Issue anlegen](https://github.com/Seven64/mittig/issues/new/choose). „Protokoll öffnen“ zeigt den Ordner mit der
Datei `mittig.log`, die bei der Suche hilft.
