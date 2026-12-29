"""Erzeugt Logo, App-Icon, Social Preview und die Diagramme der README.

Alles in Schwarz und Weiß. Texte werden zu Pfaden, damit die SVGs überall gleich aussehen.
Braucht Windows wegen Segoe UI. Aufruf: python tools/brand.py"""

import struct
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from PySide6.QtCore import QBuffer, QByteArray, QIODevice, Qt
from PySide6.QtGui import QImage, QPainter
from PySide6.QtSvg import QSvgRenderer

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "assets"
APP = ROOT / "src" / "mittig" / "assets"
SETUP = ROOT / "installer"
FONTS = Path("C:/Windows/Fonts")
NAME = "Mittig"
BLACK, WHITE = "#0A0A0A", "#FFFFFF"
THEMES = {
    "light": {"ink": BLACK, "paper": WHITE, "line": "#8A8A86", "muted": "#5A5A57"},
    "dark": {"ink": WHITE, "paper": BLACK, "line": "#7A7A7A", "muted": "#A8A8A4"},
}


class Face:
    def __init__(self, file):
        self.font = TTFont(FONTS / file)
        self.glyphs, self.cmap = self.font.getGlyphSet(), self.font.getBestCmap()
        self.upm = self.font["head"].unitsPerEm

    def width(self, text, size, track=0):
        return sum(self.glyphs[self.cmap[ord(c)]].width for c in text) * size / self.upm + track * (len(text) - 1)

    def text(self, x, y, text, size, fill, anchor="start", track=0):
        x -= {"start": 0, "middle": 0.5, "end": 1}[anchor] * self.width(text, size, track)
        k = size / self.upm
        pen = SVGPathPen(self.glyphs, ntos=lambda v: f"{v:.2f}".rstrip("0").rstrip("."))
        for c in text:
            glyph = self.glyphs[self.cmap[ord(c)]]
            glyph.draw(TransformPen(pen, (k, 0, 0, -k, x, y)))
            x += glyph.width * k + track
        return f'<path fill="{fill}" d="{pen.getCommands()}"/>'


BOLD, SEMI, REGULAR = Face("segoeuib.ttf"), Face("seguisb.ttf"), Face("segoeui.ttf")


def mark(color, x=0, y=0, k=1, stroke=5.5):
    """Kopf und Schultern mitten im Bildausschnitt, angedeutet durch zwei Ecken des Suchers."""
    return (
        f'<g transform="translate({x} {y}) scale({k})" fill="none" stroke="{color}" stroke-width="{stroke}">'
        '<path d="M10 27V18a8 8 0 0 1 8-8h9"/><path d="M54 37v9a8 8 0 0 1-8 8h-9"/>'
        '<path d="M20 47.5a12 12 0 0 1 24 0"/>'
        f'<circle cx="32" cy="22.5" r="7" fill="{color}" stroke="none"/></g>'
    )


def svg(path, w, h, title, body, view=None):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="{view or f"0 0 {w} {h}"}" '
        f'role="img" aria-label="{title}">\n<title>{title}</title>\n' + "\n".join(body) + "\n</svg>\n",
        encoding="utf-8",
        newline="\n",
    )


def render(source, w, h):
    image = QImage(w, h, QImage.Format.Format_ARGB32)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    QSvgRenderer(QByteArray(source.read_bytes())).render(painter)
    painter.end()
    return image


def rect(x, y, w, h, stroke, fill="none"):
    return (
        f'<rect x="{x + 0.5}" y="{y + 0.5}" width="{w - 1}" height="{h - 1}" rx="6" fill="{fill}" stroke="{stroke}"/>'
    )


def line(x1, y1, x2, y2, stroke):
    return f'<path d="M{x1} {y1}L{x2} {y2}" stroke="{stroke}" fill="none"/>'


def arrow(x1, x2, y, color):
    return f'<path d="M{x1} {y}H{x2}M{x2 - 6} {y - 4}L{x2} {y}L{x2 - 6} {y + 4}" stroke="{color}" fill="none"/>'


def logos():
    for name, color in (("black", BLACK), ("white", WHITE)):
        svg(OUT / f"mark-{name}.svg", 512, 512, NAME, [mark(color)], "0 0 64 64")
        end = round(56 + BOLD.width(NAME, 42, -0.9))
        logo = [mark(color, -6.5, -4.8, 0.9), BOLD.text(56, 37.5, NAME, 42, color, track=-0.9)]
        svg(OUT / f"logo-{name}.svg", end * 4, 48 * 4, NAME, logo, f"0 0 {end} 48")
        render(OUT / f"mark-{name}.svg", 512, 512).save(str(OUT / f"mark-{name}.png"))
        render(OUT / f"logo-{name}.svg", end * 4, 192).save(str(OUT / f"logo-{name}.png"))


def app_icon():
    """Kachel mit hellem Rand, damit sie auch auf einer dunklen Taskleiste zu sehen ist."""
    tile = f'<rect x="1" y="1" width="62" height="62" rx="14" fill="{BLACK}" stroke="#5A5A57" stroke-width="1.5"/>'
    svg(OUT / "app-icon.svg", 512, 512, NAME, [tile, mark(WHITE, 4.5, 4.5, 0.86)], "0 0 64 64")
    # Kleine Größen brauchen kräftigere Striche und mehr Fläche.
    small = OUT / "app-icon-klein.svg"
    svg(
        small,
        64,
        64,
        NAME,
        [f'<rect width="64" height="64" rx="12" fill="{BLACK}"/>', mark(WHITE, 0, 0, 1, 7)],
        "0 0 64 64",
    )
    images = []
    for size in (16, 20, 24, 32, 40, 48, 64, 128, 256):
        data = QBuffer()
        data.open(QIODevice.OpenModeFlag.WriteOnly)
        render(small if size <= 32 else OUT / "app-icon.svg", size, size).save(data, "PNG")
        images.append((size, bytes(data.data())))
    small.unlink()
    offset, entries = 6 + 16 * len(images), b""
    for size, data in images:
        entries += struct.pack("<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32, len(data), offset)
        offset += len(data)
    APP.mkdir(parents=True, exist_ok=True)
    (APP / "app.ico").write_bytes(struct.pack("<HHH", 0, 1, len(images)) + entries + b"".join(d for _, d in images))
    render(OUT / "app-icon.svg", 512, 512).save(str(OUT / "app-icon.png"))
    for name in ("black", "white"):
        (APP / f"mark-{name}.svg").write_bytes((OUT / f"mark-{name}.svg").read_bytes())


def controls():
    """Pfeil und Haken für die Bedienelemente, je für helles und dunkles Fenster."""
    for name, color, inverse in (("light", "#1b1b1a", WHITE), ("dark", "#ececea", "#1d1d1d")):
        attributes = 'fill="none" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"'
        svg(
            APP / f"pfeil-{name}.svg",
            12,
            12,
            "Aufklappen",
            [f'<path d="M2.5 4.5 6 8l3.5-3.5" stroke="{color}" {attributes}/>'],
        )
        svg(
            APP / f"haken-{name}.svg",
            14,
            14,
            "Aktiv",
            [f'<path d="m3 7.3 2.8 2.7L11 4.5" stroke="{inverse}" {attributes}/>'],
        )


def setup_images():
    """Bilder des Installers: Seitenleiste und Ecke, je für 100 und 200 %."""
    side, corner = OUT / "_side.svg", OUT / "_corner.svg"
    ground = f'<path fill="{BLACK}" d="M0 0H164V314H0z"/>'
    svg(side, 164, 314, NAME, [ground, mark(WHITE, 34, 92, 1.5), BOLD.text(82, 232, NAME, 30, WHITE, "middle", -0.6)])
    svg(corner, 55, 55, NAME, [f'<path fill="{WHITE}" d="M0 0H55V55H0z"/>', mark(BLACK, 1.5, 1.5, 0.8)])
    SETUP.mkdir(exist_ok=True)
    for source, name, w, h in ((side, "seite", 164, 314), (corner, "ecke", 55, 55)):
        for k in (1, 2):
            image = render(source, w * k, h * k).convertToFormat(QImage.Format.Format_RGB888)
            image.save(str(SETUP / f"{name}-{k}00.bmp"))
        source.unlink()


def banner():
    c, left, floor = THEMES["dark"], 80, 492
    b = [f'<path fill="{BLACK}" d="M0 0H1280V640H0z"/>', mark(WHITE, 806, 60, 6.6)]
    b.append(BOLD.text(left - 6, 236, NAME, 156, WHITE, track=-4))
    b.append(REGULAR.text(left, 316, "Die Webcam folgt dem Gesicht.", 36, WHITE))
    b.append(REGULAR.text(left, 364, "Eigene virtuelle Kamera, ohne OBS.", 36, WHITE))
    b.append(line(left, floor + 0.5, 1200, floor + 0.5, c["line"]))
    steps = (
        ("Erkennen", "auf dem Gerät"),
        ("Führen", "Zoom und Schwenk"),
        ("Ausgeben", "Mittig Camera"),
        ("Nutzen", "Teams, Zoom, Browser"),
    )
    for i, (title, sub) in enumerate(steps):
        x = left + i * 290
        b.append(f'<path fill="{WHITE}" d="M{x} {floor - 4}h9v9h-9z"/>')
        b += [SEMI.text(x, floor + 46, title, 28, WHITE), REGULAR.text(x, floor + 78, sub, 22, c["muted"])]
    svg(OUT / "banner.svg", 1280, 640, f"{NAME}: Die Webcam folgt dem Gesicht", b)
    render(OUT / "banner.svg", 1280, 640).save(str(OUT / "banner.png"))


def architecture(theme):
    c = THEMES[theme]
    ink, muted, stroke = c["ink"], c["muted"], c["line"]

    def box(x, y, w, h, title, sub):
        return [
            rect(x, y, w, h, stroke),
            SEMI.text(x + 18, y + 29, title, 17, ink),
            REGULAR.text(x + 18, y + 50, sub, 14, muted),
        ]

    b = box(0, 108, 170, 68, "Webcam", "USB oder eingebaut")
    b += [arrow(178, 252, 142, ink), REGULAR.text(215, 133, "Bild", 14, muted, "middle")]
    b += [rect(260, 0, 250, 284, ink, ink), SEMI.text(280, 34, "Mittig", 20, c["paper"])]
    for i, row in enumerate(
        ("Gesicht finden", "Person auswählen", "Ausschnitt weich führen", "Zuschneiden und skalieren")
    ):
        y = 58 + i * 56
        b += [line(280, y + 0.5, 490, y + 0.5, stroke), REGULAR.text(280, y + 34, row, 16, c["paper"])]
    b += [arrow(518, 602, 142, ink), REGULAR.text(560, 133, "Speicher", 14, muted, "middle")]
    b += box(610, 108, 180, 68, "Virtuelle Kamera", "Mittig Camera")
    for i, (title, sub) in enumerate(
        (("Teams, Zoom", "Desktop-Apps"), ("Browser", "Meet, Teams im Web"), ("OBS, Discord", "und andere"))
    ):
        y = i * 108
        b += box(820, y, 170, 68, title, sub)
    b.append(f'<path d="M790 142.5H820M805 34.5V250.5M805 34.5H820M805 250.5H820" stroke="{ink}" fill="none"/>')
    svg(OUT / f"architektur-{theme}.svg", 990, 284, "Aufbau von Mittig", b)


def framing(theme):
    """Vom Kamerabild zum Ergebnis."""
    c = THEMES[theme]
    ink, muted, stroke = c["ink"], c["muted"], c["line"]

    def person(x, y, k):
        return (
            f'<g transform="translate({x} {y}) scale({k})"><circle r="20" cy="-34" fill="{ink}"/>'
            f'<path d="M-44 36a44 44 0 0 1 88 0z" fill="{ink}"/></g>'
        )

    b = [rect(0, 0, 400, 225, stroke), person(272, 151, 1.0)]
    b.append(
        f'<rect x="172.5" y="72.5" width="200" height="112.5" rx="4" fill="none" stroke="{ink}" stroke-width="2" stroke-dasharray="7 5"/>'
    )
    b += [arrow(424, 536, 112, ink), REGULAR.text(480, 100, "folgt und zoomt", 14, muted, "middle")]
    b.append(person(760, 152, 2.0))
    b.append(rect(560, 0, 400, 225, ink))
    b += [
        SEMI.text(0, 254, "Kamerabild", 17, ink),
        REGULAR.text(98, 254, "gestrichelt: der gewählte Ausschnitt", 14, muted),
    ]
    b += [SEMI.text(560, 254, "Ergebnis", 17, ink), REGULAR.text(638, 254, "das sehen die anderen", 14, muted)]
    svg(OUT / f"ausschnitt-{theme}.svg", 960, 262, "Aus dem Kamerabild wird ein Ausschnitt, der dem Gesicht folgt", b)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    logos()
    app_icon()
    controls()
    setup_images()
    banner()
    for t in THEMES:
        architecture(t)
        framing(t)
    for f in sorted([*OUT.iterdir(), *SETUP.glob("*.bmp"), APP / "app.ico"]):
        print(f.relative_to(ROOT), f.stat().st_size)
