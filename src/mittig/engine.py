"""Bildkette: Webcam lesen, Gesicht suchen, Ausschnitt rechnen, an die virtuelle Kamera geben.

Zwei Threads: Die Bildschleife läuft im Takt der Webcam. Die Erkennung läuft daneben und nimmt
immer nur das neueste Bild, eine langsame CPU bremst deshalb das Video nicht.
"""

from __future__ import annotations

import logging
import sys
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field, replace

import cv2
import numpy as np

from .detector import FaceDetector
from .settings import CAPTURE_SIZES, OUTPUT_SIZES, Settings
from .tracking import Face, Framer, Selector, View

if sys.platform == "win32":
    from . import vcam
else:
    from . import vcam_macos as vcam

log = logging.getLogger(__name__)

DETECTIONS_PER_SECOND = 15
RETRY_SECONDS = 2.0
LOST_SECONDS = 5.0  # so lange darf die Webcam kein Bild liefern
BLACK = (10, 10, 10)


@dataclass(frozen=True)
class Status:
    state: str = "start"  # start, running, paused, error
    message: str = ""
    fps: float = 0.0
    zoom: float = 1.0
    faces: int = 0
    in_use: bool = False
    capture: tuple[int, int] = (0, 0)


@dataclass(frozen=True)
class Frame:
    """Ein fertiges Bild für die Vorschau."""

    output: np.ndarray
    source: np.ndarray | None = None
    faces: list[Face] = field(default_factory=list)
    target: Face | None = None
    view: View = View()
    crop: tuple[float, float, float, float] = (0.0, 0.0, 1.0, 1.0)


class CameraError(Exception):
    pass


def crop_box(shape: tuple[int, ...], view: View, size: tuple[int, int]) -> tuple[float, float, float, float]:
    """Sichtbarer Bereich als Anteile (x, y, Breite, Höhe): füllt die Ausgabe ganz und bleibt im Kamerabild."""
    height, width = shape[:2]
    scale = max(size[0] / width, size[1] / height) * view.zoom
    w, h = size[0] / scale / width, size[1] / scale / height
    return min(max(view.cx - w / 2, 0.0), 1 - w), min(max(view.cy - h / 2, 0.0), 1 - h), w, h


def render(
    frame: np.ndarray, view: View, size: tuple[int, int], mirror: bool = False, brightness: int = 0
) -> np.ndarray:
    """Ausschnitt in Ausgabegröße. Rechnet mit Bruchteilen von Pixeln, sonst ruckeln langsame Fahrten."""
    out_w, out_h = size
    x, y, w, h = crop_box(frame.shape, view, size)
    scale = out_w / (w * frame.shape[1])
    cx, cy = (x + w / 2) * frame.shape[1], (y + h / 2) * frame.shape[0]
    sx = -scale if mirror else scale
    # Pixelmitten liegen bei .5, daher die Verschiebung um (Faktor - 1) / 2
    matrix = np.array(
        [
            [sx, 0, out_w / 2 - sx * cx + (sx - 1) / 2],
            [0, scale, out_h / 2 - scale * cy + (scale - 1) / 2],
        ]
    )
    result = cv2.warpAffine(frame, matrix, size, flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    if brightness:
        # Tonwertkurve statt Aufschlag: Schwarz und Weiß bleiben erhalten
        gamma = 2.0 ** (-brightness / 100)
        table = (np.linspace(0, 1, 256) ** gamma * 255).round().astype(np.uint8)
        result = cv2.LUT(result, table)
    return result


def pause_image(size: tuple[int, int]) -> np.ndarray:
    """Was andere sehen, solange die Kamera pausiert ist: eine ruhige Fläche mit Pausenzeichen."""
    width, height = size
    image = np.full((height, width, 3), BLACK, np.uint8)
    unit = height // 40
    for offset in (-3, 1):
        x = width // 2 + offset * unit
        cv2.rectangle(image, (x, height // 2 - 4 * unit), (x + 2 * unit, height // 2 + 4 * unit), (255, 255, 255), -1)
    return image


class Webcam:
    """Echte Kamera über DirectShow oder AVFoundation, gesucht nach Gerätepfad statt nach Nummer."""

    def __init__(self, key: str, size: tuple[int, int]) -> None:
        if sys.platform == "darwin":
            self._check_access()
        cameras = vcam.list_cameras()
        if not cameras:
            raise CameraError("Keine Webcam gefunden. Bitte eine Kamera anschließen.")
        info = next((c for c in cameras if c.key == key), None)
        if info is None:
            if key:
                raise CameraError("Die gewählte Webcam ist nicht angeschlossen.")
            info = cameras[0]
        self.name = info.name
        self._capture = cv2.VideoCapture(info.index, cv2.CAP_DSHOW if sys.platform == "win32" else cv2.CAP_AVFOUNDATION)
        if not self._capture.isOpened():
            raise CameraError(f"„{info.name}“ lässt sich nicht öffnen. Vielleicht benutzt sie gerade eine andere App.")
        if sys.platform == "win32":
            # MJPG zuerst: Unkomprimiert schaffen viele USB-Kameras in HD nur wenige Bilder pro Sekunde.
            self._capture.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter.fourcc(*"MJPG"))
        self._capture.set(cv2.CAP_PROP_FRAME_WIDTH, size[0])
        self._capture.set(cv2.CAP_PROP_FRAME_HEIGHT, size[1])
        if sys.platform == "win32":  # macOS wählt die Bildrate passend zur Auflösung
            self._capture.set(cv2.CAP_PROP_FPS, 30)

    @staticmethod
    def _check_access() -> None:
        access = vcam.camera_access()
        if access == vcam.ACCESS_ASKING:
            raise CameraError("macOS fragt nach dem Kamerazugriff. Bitte erlauben.")
        if access != vcam.ACCESS_GRANTED:
            raise CameraError(
                "Mittig darf die Kamera nicht benutzen. Bitte in den Systemeinstellungen unter "
                "„Datenschutz & Sicherheit“ → „Kamera“ erlauben und Mittig neu starten."
            )

    def read(self) -> np.ndarray | None:
        ok, frame = self._capture.read()
        return frame if ok else None

    def close(self) -> None:
        self._capture.release()


class VideoFile:
    """Videodatei in Endlosschleife statt der Webcam, zum Testen: --quelle datei.mp4"""

    def __init__(self, path: str) -> None:
        self.name = path
        self._capture = cv2.VideoCapture(path)
        if not self._capture.isOpened():
            raise CameraError(f"Videodatei nicht lesbar: {path}")
        self._interval = 1 / min(60.0, max(5.0, self._capture.get(cv2.CAP_PROP_FPS) or 30.0))
        self._next = time.perf_counter()

    def read(self) -> np.ndarray | None:
        ok, frame = self._capture.read()
        if not ok:
            self._capture.set(cv2.CAP_PROP_POS_FRAMES, 0)
            ok, frame = self._capture.read()
        self._next = max(self._next + self._interval, time.perf_counter() - self._interval)
        time.sleep(max(0.0, self._next - time.perf_counter()))
        return frame if ok else None

    def close(self) -> None:
        self._capture.release()


class _Detection(threading.Thread):
    """Sucht Gesichter im jeweils neuesten Bild."""

    def __init__(self) -> None:
        super().__init__(name="Erkennung", daemon=True)
        self._wake = threading.Condition()
        self._frame: np.ndarray | None = None
        self._quit = False
        self.faces: list[Face] = []
        self.generation = 0  # zählt fertige Durchläufe

    def submit(self, frame: np.ndarray) -> None:
        with self._wake:
            self._frame = frame
            self._wake.notify()

    def clear(self) -> None:
        with self._wake:
            self._frame, self.faces = None, []

    def quit(self) -> None:
        with self._wake:
            self._quit = True
            self._wake.notify()

    def run(self) -> None:
        detector = FaceDetector()
        while True:
            with self._wake:
                self._wake.wait_for(lambda: self._quit or self._frame is not None)
                if self._quit:
                    return
                frame, self._frame = self._frame, None
            started = time.perf_counter()
            try:
                self.faces = detector.detect(frame)
            except cv2.error:
                log.exception("Erkennung fehlgeschlagen")
                self.faces = []
            self.generation += 1
            time.sleep(max(0.0, 1 / DETECTIONS_PER_SECOND - (time.perf_counter() - started)))


class Engine:
    """Läuft im Hintergrund. Rückrufe kommen aus dem Bildthread."""

    def __init__(
        self,
        settings: Settings,
        on_frame: Callable[[Frame], None] = lambda _: None,
        on_status: Callable[[Status], None] = lambda _: None,
        source: str | None = None,
        output: vcam.VirtualCamera | None = None,
    ) -> None:
        self._settings = replace(settings)
        self._on_frame, self._on_status = on_frame, on_status
        self._source = source
        self._output = output or vcam.VirtualCamera()
        self._quit = threading.Event()
        self._paused = False
        self._thread = threading.Thread(target=self._run, name="Bildschleife", daemon=True)

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._quit.set()
        if self._thread.is_alive():
            self._thread.join(timeout=5)

    def apply(self, settings: Settings) -> None:
        """Neue Einstellungen; eine Kopie, damit die Bildschleife nie einen Zwischenstand sieht."""
        self._settings = replace(settings)

    @property
    def paused(self) -> bool:
        return self._paused

    @paused.setter
    def paused(self, value: bool) -> None:
        self._paused = value

    # ---- Bildthread

    def _open(self, settings: Settings) -> Webcam | VideoFile:
        if self._source:
            return VideoFile(self._source)
        return Webcam(settings.camera, CAPTURE_SIZES[settings.capture_size])

    def _run(self) -> None:
        detection = _Detection()
        detection.start()
        try:
            while not self._quit.is_set():
                if self._paused:
                    self._idle(Status("paused", "Pause. Die Webcam ist aus."), lambda: not self._paused)
                    continue
                settings = self._settings
                self._on_status(Status("start", "Webcam wird gestartet …"))
                try:
                    camera = self._open(settings)
                except CameraError as error:
                    self._wait_after_error(str(error), settings)
                    continue
                log.info("Webcam geöffnet: %s", camera.name)
                try:
                    lost = self._stream(camera, detection, settings)
                finally:
                    camera.close()
                    detection.clear()
                if lost:
                    self._wait_after_error("Die Webcam liefert kein Bild mehr.", settings)
        except Exception:
            log.exception("Bildschleife abgebrochen")
            self._on_status(Status("error", "Unerwarteter Fehler. Einzelheiten stehen im Protokoll."))
        finally:
            detection.quit()
            self._output.close()

    def _wait_after_error(self, message: str, settings: Settings) -> None:
        log.warning(message)
        until = time.monotonic() + RETRY_SECONDS

        def done() -> bool:
            return time.monotonic() > until or self._paused or self._camera_changed(settings)

        self._idle(Status("error", message), done)

    def _idle(self, status: Status, done: Callable[[], bool]) -> None:
        """Ohne Webcam weiter ein Bild senden, damit Video-Apps die Kamera nicht verlieren."""
        size, image = None, None
        while not self._quit.is_set() and not done():
            wanted = OUTPUT_SIZES[self._settings.output_size]
            if wanted != size:
                size, image = wanted, pause_image(wanted)
                self._on_frame(Frame(image))
            self._output.send(image)
            self._on_status(replace(status, in_use=self._output.in_use))
            self._quit.wait(0.1)

    def _camera_changed(self, settings: Settings) -> bool:
        now = self._settings
        return (now.camera, now.capture_size) != (settings.camera, settings.capture_size)

    def _stream(self, camera: Webcam | VideoFile, detection: _Detection, opened: Settings) -> bool:
        """Läuft bis Pause, Kamerawechsel oder Ende. True, wenn die Kamera ausgefallen ist."""
        framer, selector = Framer(), Selector()
        target: Face | None = None
        generation, failures = -1, 0
        last = last_status = time.perf_counter()
        intervals: list[float] = []
        while not self._quit.is_set() and not self._paused and not self._camera_changed(opened):
            frame = camera.read()
            now = time.perf_counter()
            if frame is None:
                failures += 1
                if failures > 30 or now - last > LOST_SECONDS:  # unter macOS wartet jeder Fehlversuch eine Sekunde
                    return True
                time.sleep(0.03)
                continue
            failures = 0
            settings = self._settings
            dt, last = now - last, now
            intervals = [*intervals[-29:], dt]

            size = OUTPUT_SIZES[settings.output_size]
            framer.set_aspect(frame.shape[1] / frame.shape[0], size[0] / size[1])
            if settings.tracking:
                detection.submit(frame)
                group = settings.mode == "group"
                if selector.group != group:
                    selector = Selector(group)
                    generation = -1
                if detection.generation != generation:  # jedes Ergebnis nur einmal auswerten
                    generation = detection.generation
                    target = selector.pick(detection.faces, now)
                view = framer.update(target, dt, settings.framing())
            else:
                target = None
                selector.reset()
                view = framer.update(None, dt, replace(settings.framing(), hold_seconds=0.0))

            output = render(frame, view, size, settings.mirror, settings.brightness)
            self._output.send(output)
            faces = detection.faces if settings.tracking else []
            self._on_frame(Frame(output, frame, faces, target, view, crop_box(frame.shape, view, size)))
            if now - last_status > 0.25:
                last_status = now
                self._on_status(
                    Status(
                        "running",
                        fps=len(intervals) / max(sum(intervals), 1e-6),
                        zoom=view.zoom,
                        faces=len(faces),
                        in_use=self._output.in_use,
                        capture=(frame.shape[1], frame.shape[0]),
                    )
                )
        return False
