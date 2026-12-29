# Logo und Bilder

Das Zeichen zeigt Kopf und Schultern mitten im Bildausschnitt, angedeutet durch zwei Ecken eines Suchers. Farben: `#0A0A0A` und `#FFFFFF`.

| Datei | Zweck |
|---|---|
| `mark-black`, `mark-white` (SVG, PNG) | Zeichen allein, transparent |
| `logo-black`, `logo-white` (SVG, PNG) | Zeichen mit Schriftzug, transparent; `black` für hellen, `white` für dunklen Grund |
| `app-icon` (SVG, PNG) | App-Symbol. Die ICO-Datei der App liegt in `src/mittig/assets` und hat für kleine Größen kräftigere Striche |
| `banner` (SVG, PNG) | Social Preview, 1280 × 640 |
| `architektur-*`, `ausschnitt-*` (SVG) | Diagramme für hellen und dunklen Modus |

Alles neu erzeugen: `uv run python tools/brand.py`. Texte und Farben stehen im Skript, die Bilder nicht von Hand ändern.

**Social Preview:** GitHub übernimmt das Bild nicht aus dem Repository. Im Repository *Settings → General → Social preview → Edit → Upload an
image*, dann `banner.png` wählen.
