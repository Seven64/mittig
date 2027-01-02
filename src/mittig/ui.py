"""Hauptfenster: links das Bild, rechts die Einstellungen."""

from __future__ import annotations

import logging
import sys
import threading
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np
from PySide6.QtCore import QEvent, QObject, QPointF, QRectF, QSize, QStandardPaths, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import (
    QAction,
    QCloseEvent,
    QColor,
    QDesktopServices,
    QIcon,
    QImage,
    QKeySequence,
    QPainter,
    QPainterPath,
    QPalette,
    QPen,
    QShortcut,
)
from PySide6.QtSvgWidgets import QSvgWidget
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMenu,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSlider,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

from . import APP_NAME, REPO_URL, __version__, system
from .engine import Engine, Frame, Status, vcam
from .settings import Settings, save

log = logging.getLogger(__name__)
ASSETS = Path(__file__).parent / "assets"
MACOS = sys.platform == "darwin"
FONTS = '".AppleSystemUIFont"' if MACOS else '"Segoe UI Variable Text", "Segoe UI"'

COLORS = {
    "light": {
        "bg": "#f5f5f4",
        "surface": "#ffffff",
        "sunken": "#e6e6e4",
        "line": "#dededc",
        "strong": "#8a8a86",
        "ink": "#1b1b1a",
        "muted": "#5a5a57",
        "ok": "#1d6b3c",
        "error": "#a8201a",
        "error_soft": "#f9e7e5",
    },
    "dark": {
        "bg": "#161616",
        "surface": "#1d1d1d",
        "sunken": "#303030",
        "line": "#363636",
        "strong": "#7a7a7a",
        "ink": "#ececea",
        "muted": "#a8a8a4",
        "ok": "#7cc795",
        "error": "#f0938a",
        "error_soft": "#43211f",
    },
}

STYLE = """\
* {{ font-family: {fonts}; font-size: 13px; color: {ink}; }}
QMainWindow, #stage {{ background: {bg}; }}
#panel, #content {{ background: {surface}; }}
#panel {{ border: none; border-left: 1px solid {line}; }}
#brand {{ font-size: 18px; font-weight: 700; }}
#section {{ font-size: 12px; color: {muted}; }}
#muted, #value {{ color: {muted}; font-size: 12px; }}
#rule {{ background: {line}; max-height: 1px; min-height: 1px; border: none; }}
QPushButton {{ background: {surface}; border: 1px solid {strong}; border-radius: 6px; padding: 0 14px; min-height: 30px; }}
QPushButton:hover {{ background: {sunken}; }}
QPushButton:checked {{ background: {ink}; color: {surface}; border-color: {ink}; }}
QPushButton:focus, QComboBox:focus {{ border: 2px solid {ink}; }}
QPushButton:disabled {{ color: {strong}; border-color: {line}; }}
QPushButton#link {{ border: none; background: transparent; color: {muted}; padding: 0; min-height: 24px; text-align: left; }}
QPushButton#link:hover, QPushButton#link:focus {{ color: {ink}; text-decoration: underline; }}
QComboBox {{ background: {surface}; border: 1px solid {strong}; border-radius: 6px; padding: 0 10px; min-height: 30px; }}
QComboBox QAbstractItemView {{ background: {surface}; border: 1px solid {line}; selection-background-color: {sunken};
    selection-color: {ink}; outline: none; }}
QComboBox::drop-down {{ border: none; width: 26px; }}
QComboBox::down-arrow {{ image: url("{assets}/pfeil-{theme}.svg"); width: 12px; height: 12px; }}
QCheckBox::indicator {{ width: 16px; height: 16px; border: 1px solid {strong}; border-radius: 4px; background: {surface}; }}
QCheckBox::indicator:hover, QCheckBox::indicator:focus {{ border-color: {ink}; }}
QCheckBox::indicator:checked {{ background: {ink}; border-color: {ink}; image: url("{assets}/haken-{theme}.svg"); }}
QCheckBox::indicator:disabled {{ border-color: {line}; }}
QCheckBox {{ spacing: 8px; min-height: 24px; }}
QCheckBox:disabled {{ color: {strong}; }}
QSlider {{ min-height: 24px; }}
QSlider::groove:horizontal {{ height: 4px; border-radius: 2px; background: {sunken}; }}
QSlider::sub-page:horizontal {{ background: {ink}; border-radius: 2px; }}
QSlider::handle:horizontal {{ width: 14px; height: 14px; margin: -6px 0; border-radius: 8px; background: {surface};
    border: 1px solid {ink}; }}
QSlider::handle:horizontal:hover {{ background: {sunken}; }}
QSlider::handle:horizontal:focus {{ background: {ink}; }}
#notice {{ background: {error_soft}; border-radius: 6px; }}
#notice QLabel {{ color: {error}; }}
QScrollBar:vertical {{ width: 10px; background: transparent; }}
QScrollBar::handle:vertical {{ background: {line}; border-radius: 5px; min-height: 32px; }}
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{ background: none; height: 0; }}
QToolTip {{ background: {surface}; color: {ink}; border: 1px solid {line}; padding: 4px; }}
QMenu {{ background: {surface}; border: 1px solid {line}; padding: 4px; }}
QMenu::item {{ padding: 6px 24px; border-radius: 4px; }}
QMenu::item:selected {{ background: {sunken}; }}
"""


def is_dark() -> bool:
    return QApplication.styleHints().colorScheme() == Qt.ColorScheme.Dark


def colors() -> dict[str, str]:
    return COLORS["dark" if is_dark() else "light"]


def set_up_theme(app: QApplication) -> None:
    app.setStyle("Fusion")

    def apply() -> None:
        c, palette = colors(), QPalette()
        roles = QPalette.ColorRole
        for role, name in (
            (roles.Window, "bg"),
            (roles.Base, "surface"),
            (roles.Button, "surface"),
            (roles.Text, "ink"),
            (roles.WindowText, "ink"),
            (roles.ButtonText, "ink"),
            (roles.Highlight, "ink"),
            (roles.HighlightedText, "surface"),
            (roles.Accent, "ink"),
        ):
            palette.setColor(role, QColor(c[name]))
        app.setPalette(palette)
        app.setStyleSheet(
            STYLE.format(**c, fonts=FONTS, assets=ASSETS.as_posix(), theme="dark" if is_dark() else "light")
        )

    apply()
    app.styleHints().colorSchemeChanged.connect(apply)


def create_app_icon() -> QIcon:
    return QIcon(str(ASSETS / "app.ico"))


def create_tray_icon() -> QIcon:
    if not MACOS:
        return create_app_icon()
    icon = QIcon(str(ASSETS / "mark-black.svg"))
    icon.setIsMask(True)  # macOS färbt es passend zur Menüleiste
    return icon


def number(value: float, digits: int = 1) -> str:
    return f"{value:.{digits}f}".replace(".", ",")


def to_image(frame: np.ndarray) -> QImage:
    height, width = frame.shape[:2]
    return QImage(frame.data, width, height, frame.strides[0], QImage.Format.Format_BGR888)


class Bridge(QObject):
    """Bringt Bilder und Zustände aus dem Bildthread in die Oberfläche. Von Bildern zählt nur das neueste."""

    frame_ready = Signal()
    status = Signal(object)

    def __init__(self) -> None:
        super().__init__()
        self._lock = threading.Lock()
        self._frame: Frame | None = None

    def put(self, frame: Frame) -> None:
        with self._lock:
            waiting = self._frame is not None
            self._frame = frame
        if not waiting:
            self.frame_ready.emit()

    def take(self) -> Frame | None:
        with self._lock:
            frame, self._frame = self._frame, None
        return frame


class Preview(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.frame: Frame | None = None
        self.show_source = False
        self.message = ""
        self.setMinimumSize(480, 270)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setAccessibleName("Vorschau")

    def sizeHint(self) -> QSize:
        return QSize(880, 495)

    def paintEvent(self, _: QEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        frame = None if self.message else self.frame
        source = self.show_source and frame is not None and frame.source is not None
        pixels = None if frame is None else frame.source if source else frame.output
        ratio = 16 / 9 if pixels is None else pixels.shape[1] / pixels.shape[0]
        width = min(self.width(), self.height() * ratio)
        area = QRectF((self.width() - width) / 2, (self.height() - width / ratio) / 2, width, width / ratio)
        shape = QPainterPath()
        shape.addRoundedRect(area, 6, 6)
        painter.setClipPath(shape)
        painter.fillRect(area, QColor("#0a0a0a"))
        if pixels is not None:
            painter.drawImage(area, to_image(pixels))
        if source:
            self._draw_tracking(painter, frame, area)
        if self.message:
            painter.setPen(QColor("#ffffff"))
            font = painter.font()
            font.setPixelSize(16)
            painter.setFont(font)
            flags = Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap
            painter.drawText(area.adjusted(40, 40, -40, -40), flags, self.message)

    @staticmethod
    def _draw_tracking(painter: QPainter, frame: Frame, area: QRectF) -> None:
        """Dunkelt alles außerhalb des Ausschnitts ab und rahmt die Gesichter ein."""

        def place(x: float, y: float, w: float, h: float) -> QRectF:
            left, top = area.x() + x * area.width(), area.y() + y * area.height()
            return QRectF(left, top, w * area.width(), h * area.height())

        crop = place(*frame.crop)
        outside, inside = QPainterPath(), QPainterPath()
        outside.addRect(area)
        inside.addRoundedRect(crop, 4, 4)
        painter.fillPath(outside.subtracted(inside), QColor(0, 0, 0, 120))
        painter.setPen(QPen(QColor("#ffffff"), 2))
        painter.drawRoundedRect(crop.adjusted(1, 1, -1, -1), 4, 4)
        for face in frame.faces:
            chosen = frame.target is not None and abs(face.cx - frame.target.cx) < 0.01
            style = Qt.PenStyle.SolidLine if chosen else Qt.PenStyle.DashLine
            painter.setPen(QPen(QColor("#ffffff"), 1.5, style))
            painter.drawRoundedRect(place(face.x, face.y, face.w, face.h), 4, 4)


class Dot(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.setFixedSize(10, 10)
        self.role = "strong"

    def set_role(self, role: str) -> None:
        if role != self.role:
            self.role = role
            self.update()

    def paintEvent(self, _: QEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(colors()[self.role]))
        painter.drawEllipse(QPointF(5, 5), 4, 4)


class CameraBox(QComboBox):
    """Liest die Liste beim Aufklappen neu, damit eben angesteckte Kameras erscheinen."""

    def __init__(self, selected: str) -> None:
        super().__init__()
        self.setAccessibleName("Webcam")
        self.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.refresh(selected)

    def refresh(self, selected: str | None = None) -> None:
        selected = (self.currentData() or "") if selected is None else selected
        try:
            cameras = vcam.list_cameras()
        except OSError:
            log.exception("Kameraliste nicht lesbar")
            cameras = []
        self.blockSignals(True)
        self.clear()
        for camera in cameras:
            self.addItem(camera.name, camera.key)
        if selected and self.findData(selected) < 0:
            self.addItem("Nicht angeschlossen", selected)
        if not self.count():
            self.addItem("Keine Webcam gefunden", "")
        self.setCurrentIndex(max(0, self.findData(selected)))
        self.blockSignals(False)

    def showPopup(self) -> None:
        self.refresh()
        super().showPopup()


class MainWindow(QMainWindow):
    def __init__(self, settings: Settings, source: str | None = None) -> None:
        super().__init__()
        self.settings = settings
        self.engine: Engine | None = None
        self.setWindowTitle(APP_NAME)
        self.setMinimumSize(900, 520)
        self.resize(1200, 760)
        self._quitting = False
        self._controls: list[Callable[[], None]] = []  # liest jedes Bedienelement aus den Einstellungen neu ein

        self._save_timer = QTimer(self, singleShot=True, interval=400)
        self._save_timer.timeout.connect(lambda: save(self.settings))

        self.bridge = Bridge()
        self.bridge.frame_ready.connect(self._show_frame)
        self.bridge.status.connect(self._show_status)

        root = QWidget()
        row = QHBoxLayout(root)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(0)
        row.addWidget(self._build_stage(), 1)
        row.addWidget(self._build_panel())
        self.setCentralWidget(root)
        self._read_controls()
        self._build_shortcuts()
        self.has_tray = self._build_tray()
        self._check_camera_setup()

        self.engine = Engine(settings, self.bridge.put, self.bridge.status.emit, source=source)
        self.engine.start()

    # ---- Aufbau

    def _build_stage(self) -> QWidget:
        stage = QWidget(objectName="stage")
        column = QVBoxLayout(stage)
        column.setContentsMargins(24, 16, 24, 12)
        column.setSpacing(12)

        head = QHBoxLayout()
        head.setSpacing(8)
        self.mark = QSvgWidget()
        self.mark.setFixedSize(26, 26)
        self._update_mark()
        QApplication.styleHints().colorSchemeChanged.connect(self._update_mark)
        head.addWidget(self.mark)
        head.addWidget(QLabel(APP_NAME, objectName="brand"))
        head.addStretch()
        self.usage_dot, self.usage = Dot(), QLabel()
        head.addWidget(self.usage_dot)
        head.addWidget(self.usage)
        column.addLayout(head)

        self.preview = Preview()
        column.addWidget(self.preview, 1)

        bar = QHBoxLayout()
        bar.setSpacing(8)
        self.pause_button = self._button("Pause", "Schaltet die Webcam ab, andere sehen ein neutrales Bild (P)", True)
        self.pause_button.toggled.connect(self._set_paused)
        self.track_button = self._button("Verfolgung", "Dem Gesicht folgen oder das ganze Bild zeigen (T)", True)
        self.track_button.toggled.connect(lambda on: self._change("tracking", on))
        self._controls.append(lambda: self.track_button.setChecked(self.settings.tracking))
        snapshot = self._button("Bild speichern", f"Speichert das Ergebnis im Ordner {Path('Bilder', APP_NAME)} (S)")
        snapshot.clicked.connect(self._snapshot)
        for button in (self.pause_button, self.track_button, snapshot):
            bar.addWidget(button)
        bar.addStretch()
        self.result_button = self._button("Ergebnis", "So sehen dich die anderen (V)", True)
        self.source_button = self._button("Kamerabild", "Ganzes Bild mit Gesicht und Ausschnitt (V)", True)
        self.result_button.setChecked(True)
        views = QButtonGroup(self)
        for button in (self.result_button, self.source_button):
            views.addButton(button)
            bar.addWidget(button)
        self.source_button.toggled.connect(self._set_source_view)
        column.addLayout(bar)

        self.info = QLabel(objectName="muted")
        column.addWidget(self.info)
        return stage

    def _build_panel(self) -> QWidget:
        panel = QScrollArea(objectName="panel")
        panel.setWidgetResizable(True)
        panel.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        panel.setFixedWidth(330)
        content = QWidget(objectName="content")
        self._column = QVBoxLayout(content)
        self._column.setContentsMargins(20, 18, 20, 18)
        self._column.setSpacing(5)
        panel.setWidget(content)

        self.notice = QFrame(objectName="notice")
        box = QVBoxLayout(self.notice)
        self.notice_text = QLabel(wordWrap=True)
        notice_button = self._button("OBS öffnen" if MACOS else "Kamera einrichten")
        notice_button.clicked.connect(self._register_camera)
        box.addWidget(self.notice_text)
        box.addWidget(notice_button)
        self._column.addWidget(self.notice)

        self._section("Webcam", first=True)
        self.camera_box = CameraBox(self.settings.camera)
        self.camera_box.currentIndexChanged.connect(lambda: self._change("camera", self.camera_box.currentData() or ""))
        self._column.addWidget(self.camera_box)
        sizes = (("1280 × 720", "720p"), ("1920 × 1080", "1080p"))
        self._choice("Auflösung", "capture_size", (*sizes, ("640 × 480", "480p")))

        self._section("Bildführung")
        self._choice("Folgt", "mode", (("einer Person", "person"), ("allen im Bild", "group")))
        self._slider("Größe des Gesichts", "face_height", (20, 80), 100, lambda v: f"{v * 100:.0f} %")
        self._slider("Ruhe", "calm", (0, 100), 100, lambda v: "flink" if v < 0.3 else "mittel" if v < 0.7 else "ruhig")
        self._slider("Höchster Zoom", "max_zoom", (10, 40), 10, lambda v: f"{number(v)} ×")
        self._slider("Warten ohne Gesicht", "hold_seconds", (0, 20), 2, lambda v: f"{number(v)} s")

        self._section("Ausgabe")
        self._choice("Größe", "output_size", sizes)
        self._slider("Helligkeit", "brightness", (-100, 100), 1, lambda v: f"{v:+.0f}" if v else "0")
        self._check("Bild spiegeln", "mirror")

        self._section("Programm")
        self._check("Beim Schließen weiterlaufen", "close_to_tray")
        autostart = QCheckBox("Beim Anmelden starten" if MACOS else "Mit Windows starten")
        autostart.setChecked(system.autostart_enabled())
        autostart.setEnabled(system.can_autostart())
        autostart.toggled.connect(self._set_autostart)
        self._column.addWidget(autostart)

        self._column.addStretch(1)
        for text, action in (
            ("Auf Vorgaben zurücksetzen", self._reset),
            ("Anleitung öffnen", self._open_help),
            ("Protokoll öffnen", lambda: self._open_folder(system.log_path().parent)),
        ):
            link = QPushButton(text, objectName="link")
            link.setCursor(Qt.CursorShape.PointingHandCursor)
            link.clicked.connect(action)
            self._column.addWidget(link)
        self._column.addWidget(QLabel(f"Version {__version__}", objectName="muted"))
        return panel

    @staticmethod
    def _button(text: str, tip: str = "", checkable: bool = False) -> QPushButton:
        button = QPushButton(text, checkable=checkable)
        button.setToolTip(tip)
        return button

    def _section(self, title: str, first: bool = False) -> None:
        if not first:
            self._column.addSpacing(6)
            self._column.addWidget(QFrame(objectName="rule"))
            self._column.addSpacing(4)
        self._column.addWidget(QLabel(title, objectName="section"))

    def _choice(self, label: str, name: str, options: tuple[tuple[str, str], ...]) -> None:
        box = QComboBox()
        box.setAccessibleName(label)
        for text, value in options:
            box.addItem(text, value)
        box.currentIndexChanged.connect(lambda: self._change(name, box.currentData()))
        row = QHBoxLayout()
        row.addWidget(QLabel(label), 1)
        row.addWidget(box, 1)
        self._column.addLayout(row)
        self._controls.append(lambda: box.setCurrentIndex(box.findData(getattr(self.settings, name))))

    def _slider(self, label: str, name: str, limits: tuple[int, int], scale: int, text: Callable[[float], str]) -> None:
        slider = QSlider(Qt.Orientation.Horizontal, minimum=limits[0], maximum=limits[1])
        slider.setAccessibleName(label)
        slider.setPageStep(max(1, (limits[1] - limits[0]) // 10))
        value = QLabel(objectName="value")
        kind = type(getattr(self.settings, name))

        def changed(position: int) -> None:
            value.setText(text(position / scale))
            slider.setAccessibleDescription(value.text())
            self._change(name, kind(position / scale))

        def read() -> None:
            slider.setValue(round(getattr(self.settings, name) * scale))
            value.setText(text(slider.value() / scale))

        slider.valueChanged.connect(changed)
        row = QHBoxLayout()
        row.addWidget(QLabel(label), 1)
        row.addWidget(value)
        self._column.addLayout(row)
        self._column.addWidget(slider)
        self._controls.append(read)

    def _check(self, label: str, name: str) -> None:
        box = QCheckBox(label)
        box.toggled.connect(lambda on: self._change(name, on))
        self._column.addWidget(box)
        self._controls.append(lambda: box.setChecked(getattr(self.settings, name)))

    def _build_shortcuts(self) -> None:
        for key, action in (
            ("P", self.pause_button.toggle),
            ("T", self.track_button.toggle),
            ("V", lambda: (self.result_button if self.preview.show_source else self.source_button).setChecked(True)),
            ("S", self._snapshot),
            ("F1", self._open_help),
            ("Ctrl+Q", self.quit),
        ):
            QShortcut(QKeySequence(key), self, activated=action)

    def _build_tray(self) -> bool:
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return False
        self.tray = QSystemTrayIcon(create_tray_icon(), self)
        self.tray.setToolTip(APP_NAME)
        menu = QMenu(self)
        menu.addAction("Fenster öffnen", self.bring_to_front)
        self.tray_pause = QAction("Pause", self, checkable=True)
        self.tray_pause.toggled.connect(self.pause_button.setChecked)
        menu.addAction(self.tray_pause)
        menu.addSeparator()
        menu.addAction("Beenden", self.quit)
        self.tray.setContextMenu(menu)
        if not MACOS:  # dort öffnet ein Klick schon das Menü
            clicked = QSystemTrayIcon.ActivationReason.Trigger
            self.tray.activated.connect(lambda reason: reason == clicked and self.bring_to_front())
        self.tray.show()
        return True

    # ---- Einstellungen

    def _read_controls(self) -> None:
        for read in self._controls:
            read()

    def _change(self, name: str, value: object) -> None:
        if getattr(self.settings, name) == value:
            return
        setattr(self.settings, name, value)
        if self.engine is not None:
            self.engine.apply(self.settings)
        self._save_timer.start()

    def _reset(self) -> None:
        defaults = Settings(camera=self.settings.camera, tray_hint_shown=self.settings.tray_hint_shown)
        for name, value in vars(defaults).items():
            self._change(name, value)
        self._read_controls()

    def _set_autostart(self, on: bool) -> None:
        try:
            system.set_autostart(on)
        except OSError:
            log.exception("Autostart nicht geändert")
            self._toast("Der Autostart ließ sich nicht ändern.")

    # ---- Virtuelle Kamera

    def _check_camera_setup(self) -> None:
        ready = vcam.is_registered()
        self.notice.setVisible(not ready)
        if not MACOS:
            self.notice_text.setText(
                f"„{vcam.CAMERA_NAME}“ ist noch nicht eingerichtet. Andere Apps finden sie deshalb nicht."
            )
            return
        self.notice_text.setText(
            f"Mittig braucht unter macOS „{vcam.CAMERA_NAME}“ aus OBS Studio. OBS installieren und öffnen, dort "
            "einmal „Virtuelle Kamera starten“ wählen, die Erweiterung erlauben und OBS wieder beenden."
        )
        if not ready:  # verschwindet von selbst, sobald OBS die Kamera eingerichtet hat
            QTimer.singleShot(3000, self, self._check_camera_setup)

    def _register_camera(self) -> None:
        if vcam.register():
            if not MACOS:
                self._check_camera_setup()
        elif MACOS:
            self.notice_text.setText(f"OBS ließ sich nicht öffnen. Download: {vcam.OBS_DOWNLOAD}")
        else:
            log.error("Registrierung der virtuellen Kamera fehlgeschlagen")
            self.notice_text.setText("Das Einrichten hat nicht geklappt. Bitte Mittig neu installieren.")

    # ---- Anzeige

    def _update_mark(self) -> None:
        self.mark.load(str(ASSETS / f"mark-{'white' if is_dark() else 'black'}.svg"))

    def _show_frame(self) -> None:
        frame = self.bridge.take()
        if frame is not None and self.isVisible() and not self.isMinimized():
            self.preview.frame = frame
            self.preview.update()

    def _show_status(self, status: Status) -> None:
        if self.preview.message != status.message:
            self.preview.message = status.message
            self.preview.update()
        if status.state == "running":
            self.usage.setText("Wird gerade benutzt" if status.in_use else "Bereit")
            self.usage_dot.set_role("ok" if status.in_use else "strong")
        else:
            self.usage.setText({"paused": "Pause", "error": "Kein Kamerabild"}.get(status.state, "Startet"))
            self.usage_dot.set_role("error" if status.state == "error" else "strong")
        self.info.setText(self._describe(status) if status.state == "running" else "")

    def _describe(self, status: Status) -> str:
        if not self.settings.tracking:
            faces = "Verfolgung aus"
        else:
            faces = {0: "kein Gesicht", 1: "1 Gesicht"}.get(status.faces, f"{status.faces} Gesichter")
        width, height = status.capture
        camera = f"Webcam {width} × {height}, {status.fps:.0f} Bilder/s"
        return "   ·   ".join((camera, f"Zoom {number(status.zoom)} ×", faces))

    def _set_source_view(self, on: bool) -> None:
        self.preview.show_source = on
        self.preview.update()

    def _set_paused(self, on: bool) -> None:
        if self.engine is not None:
            self.engine.paused = on
        if self.has_tray:
            self.tray_pause.setChecked(on)

    def _snapshot(self) -> None:
        frame = self.preview.frame
        if frame is None or self.preview.message:
            return
        pictures = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.PicturesLocation)
        path = Path(pictures) / APP_NAME / f"{APP_NAME} {datetime.now():%Y-%m-%d %H-%M-%S-%f}.png"
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            # nicht imwrite: OpenCV scheitert unter Windows an Umlauten im Pfad
            path.write_bytes(cv2.imencode(".png", frame.output)[1].tobytes())
        except OSError:
            log.exception("Bild nicht gespeichert")
            self._toast("Das Bild ließ sich nicht speichern.")
            return
        self._toast(f"Gespeichert: {path}")

    def _toast(self, text: str) -> None:
        if self.has_tray:
            self.tray.showMessage(APP_NAME, text, create_app_icon(), 4000)

    def _open_help(self) -> None:
        QDesktopServices.openUrl(QUrl(f"{REPO_URL}/blob/main/docs/BENUTZERHANDBUCH.md"))

    @staticmethod
    def _open_folder(path: Path) -> None:
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))

    # ---- Fenster

    def bring_to_front(self) -> None:
        self.setWindowState(self.windowState() & ~Qt.WindowState.WindowMinimized)
        self.show()
        self.raise_()
        self.activateWindow()

    def closeEvent(self, event: QCloseEvent) -> None:
        if self._quitting or not (self.settings.close_to_tray and self.has_tray):
            event.accept()
            self.quit()
            return
        event.ignore()
        self.hide()
        if not self.settings.tray_hint_shown:
            self._change("tray_hint_shown", True)
            place, click = ("in der Menüleiste", "Klick") if MACOS else ("im Infobereich", "Rechtsklick")
            self._toast(f"Mittig läuft {place} weiter. Beenden: {click} auf das Symbol.")

    def allow_quit(self) -> None:
        self._quitting = True

    def quit(self) -> None:
        self.allow_quit()
        QApplication.quit()

    def shut_down(self) -> None:
        if self._save_timer.isActive():
            self._save_timer.stop()
            save(self.settings)
        if self.engine is not None:
            self.engine.stop()
