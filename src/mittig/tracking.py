"""Kameraführung ohne Bildverarbeitung: Welches Gesicht zählt, welcher Ausschnitt folgt daraus.

Alle Koordinaten sind Anteile der Bildbreite und -höhe (0 bis 1). So hängt nichts an der
Auflösung, und die Tests brauchen weder Kamera noch Bilder.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class Face:
    x: float
    y: float
    w: float
    h: float
    score: float = 1.0
    count: int = 1  # Zahl der zusammengefassten Gesichter

    @property
    def cx(self) -> float:
        return self.x + self.w / 2

    @property
    def cy(self) -> float:
        return self.y + self.h / 2


@dataclass(frozen=True)
class View:
    """Ausschnitt: Mitte und Vergrößerung."""

    cx: float = 0.5
    cy: float = 0.5
    zoom: float = 1.0


@dataclass
class FramingOptions:
    face_height: float = 0.5  # gewünschte Gesichtshöhe im Ergebnis
    max_zoom: float = 2.5
    calm: float = 0.5  # 0 = folgt sofort, 1 = sehr ruhig
    hold_seconds: float = 2.0  # so lange bleibt die Kamera stehen, wenn das Gesicht fehlt

    @property
    def smooth_time(self) -> float:
        return 0.12 + 0.88 * min(1.0, max(0.0, self.calm))


# Gesichter liegen etwas über der Bildmitte, damit über dem Kopf wenig leer bleibt.
FACE_POSITION_Y = 0.44
# Totzone: Bis zu diesem Anteil des Ausschnitts bewegt sich die Kamera nicht.
DEAD_ZONE_PAN = 0.035
DEAD_ZONE_ZOOM = 0.08
# Eine Gruppe füllt höchstens diesen Anteil der Bildbreite.
GROUP_WIDTH = 0.72


def _clamp(value: float, low: float, high: float) -> float:
    return min(high, max(low, value))


class _Spring:
    """Kritisch gedämpfte Feder: fährt weich an und bremst weich ab, unabhängig von der Bildrate."""

    def __init__(self, value: float) -> None:
        self.value = value
        self.velocity = 0.0

    def step(self, target: float, smooth_time: float, dt: float) -> float:
        omega = 2.0 / smooth_time
        decay = math.exp(-omega * dt)
        delta = self.value - target
        temp = (self.velocity + omega * delta) * dt
        self.velocity = (self.velocity - omega * temp) * decay
        self.value = target + (delta + temp) * decay
        return self.value


class Framer:
    """Führt den Ausschnitt dem Gesicht nach."""

    def __init__(self) -> None:
        self._fit_x = self._fit_y = 1.0
        self.reset()

    def set_aspect(self, source: float, output: float) -> None:
        """Seitenverhältnisse: Aus 4:3 passt nur ein Teil der Höhe in 16:9, aus 21:9 nur ein Teil der Breite."""
        self._fit_x, self._fit_y = min(1.0, output / source), min(1.0, source / output)

    def _bounds(self, zoom: float) -> tuple[float, float]:
        """Halbe Breite und Höhe des Ausschnitts als Anteil des Kamerabilds."""
        return 0.5 * self._fit_x / zoom, 0.5 * self._fit_y / zoom

    def reset(self) -> None:
        self._x, self._y = _Spring(0.5), _Spring(0.5)
        self._zoom = _Spring(0.0)  # Logarithmus: Zoomen wirkt so gleichmäßig
        self._target = View()
        self._missing = math.inf

    def update(self, face: Face | None, dt: float, options: FramingOptions) -> View:
        dt = _clamp(dt, 0.0, 0.25)  # nach einem Aussetzer nicht springen
        if face is not None:
            self._aim(face, options, first=self._missing > options.hold_seconds)
            self._missing = 0.0
        else:
            self._missing += dt
            if self._missing > options.hold_seconds:
                self._target = View()

        t = self._target
        calm = options.smooth_time
        zoom = math.exp(self._zoom.step(math.log(t.zoom), calm * 1.4, dt))
        zoom = _clamp(zoom, 1.0, max(1.0, options.max_zoom))
        half_x, half_y = self._bounds(zoom)
        cx = _clamp(self._x.step(t.cx, calm, dt), half_x, 1 - half_x)
        cy = _clamp(self._y.step(t.cy, calm, dt), half_y, 1 - half_y)
        return View(cx, cy, zoom)

    def _aim(self, face: Face, options: FramingOptions, first: bool) -> None:
        zoom = options.face_height * self._fit_y / max(face.h, 1e-3)
        if face.count > 1:
            zoom = min(zoom, GROUP_WIDTH * self._fit_x / max(face.w, 1e-3))
        zoom = _clamp(zoom, 1.0, max(1.0, options.max_zoom))
        old = self._target
        if not first and abs(zoom / old.zoom - 1) < DEAD_ZONE_ZOOM and old.zoom <= options.max_zoom:
            zoom = old.zoom
        half_x, half_y = self._bounds(zoom)
        cx = _clamp(face.cx, half_x, 1 - half_x)
        cy = _clamp(face.cy + (0.5 - FACE_POSITION_Y) * 2 * half_y, half_y, 1 - half_y)
        if not first and zoom == old.zoom:
            limit = DEAD_ZONE_PAN / zoom
            if abs(cx - old.cx) < limit:
                cx = old.cx
            if abs(cy - old.cy) < limit:
                cy = old.cy
        self._target = View(cx, cy, zoom)


class Selector:
    """Wählt aus allen erkannten Gesichtern das, dem die Kamera folgt."""

    SWITCH_SECONDS = 1.5  # so lange wartet die Kamera auf die bisherige Person

    def __init__(self, group: bool = False) -> None:
        self.group = group
        self.reset()

    def reset(self) -> None:
        self._last: Face | None = None
        self._seen = -math.inf

    def pick(self, faces: Sequence[Face], now: float) -> Face | None:
        if self.group:
            return self._union(faces)
        if self._last is not None and now - self._seen <= self.SWITCH_SECONDS:
            near = [f for f in faces if self._same_person(self._last, f)]
            chosen = min(near, key=lambda f: self._distance(self._last, f), default=None)
        else:
            chosen = max(faces, key=lambda f: f.w * f.h, default=None)
        if chosen is not None:
            self._last, self._seen = chosen, now
        return chosen

    @staticmethod
    def _distance(a: Face, b: Face) -> float:
        # in Gesichtsbreiten und -höhen, damit die Entfernung zur Kamera keine Rolle spielt
        return math.hypot((a.cx - b.cx) / max(a.w, 1e-3), (a.cy - b.cy) / max(a.h, 1e-3))

    @classmethod
    def _same_person(cls, a: Face, b: Face) -> bool:
        return cls._distance(a, b) < 1.5 and 0.5 < b.h / max(a.h, 1e-3) < 2.0

    @staticmethod
    def _union(faces: Sequence[Face]) -> Face | None:
        if not faces:
            return None
        x, y = min(f.x for f in faces), min(f.y for f in faces)
        right, bottom = max(f.x + f.w for f in faces), max(f.y + f.h for f in faces)
        return Face(x, y, right - x, bottom - y, min(f.score for f in faces), len(faces))
