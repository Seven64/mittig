"""Probe des fertigen DMG unter macOS: App herauskopieren, starten, Bild prüfen, beenden.

Aufruf: python tools/check_dmg.py build/setup/Mittig-x.y.z-macOS-….dmg
Die Webcam bleibt aus, Quelle ist das Demo-Video. Die Ausgabe an die Kamera von OBS prüft das Skript nicht,
OBS lässt sich auf den Rechnern von GitHub nicht ohne Klick eines Menschen einrichten."""

import os
import plistlib
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import cv2

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from mittig import __version__  # noqa: E402
from mittig.detector import FaceDetector  # noqa: E402


def check(condition: object, text: str) -> None:
    print(("ok      " if condition else "FEHLER  ") + text, flush=True)
    if not condition:
        sys.exit(1)


def write_clip(path: Path) -> None:
    source = cv2.VideoCapture(str(ROOT / "video" / "VCbhYCzgBF.mp4"))
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter.fourcc(*"MJPG"), 30, (800, 450))
    for _ in range(90):
        writer.write(source.read()[1][130:580, 10:810])
    writer.release()


def copy_app(dmg: Path, target: Path) -> None:
    with tempfile.TemporaryDirectory() as mount:
        subprocess.run(["hdiutil", "attach", dmg, "-nobrowse", "-readonly", "-mountpoint", mount], check=True)
        try:
            check((Path(mount) / "Applications").is_symlink(), "Verknüpfung zum Ordner Programme")
            subprocess.run(["ditto", Path(mount) / "Mittig.app", target], check=True)
        finally:
            subprocess.run(["hdiutil", "detach", mount, "-force"], check=True)


def window_id(pid: int) -> str:
    """Nummer des größten Fensters der App, leer ohne Fenster."""
    script = f"""
        ObjC.import('CoreGraphics');
        const all = ObjC.deepUnwrap(ObjC.castRefToObject($.CGWindowListCopyWindowInfo(1, 0)));
        const area = w => w.kCGWindowBounds.Width * w.kCGWindowBounds.Height;
        const own = all.filter(w => w.kCGWindowOwnerPID === {pid} && w.kCGWindowLayer === 0);
        own.sort((a, b) => area(b) - area(a));
        own.length ? String(own[0].kCGWindowNumber) : ''"""
    command = ["osascript", "-l", "JavaScript", "-e", script]
    return subprocess.run(command, check=True, timeout=60, capture_output=True, text=True).stdout.strip()


def finds_face(pid: int, picture: Path) -> bool:
    for _ in range(10):
        window = window_id(pid)
        if window:  # nur dieses Fenster, ein Gesicht anderswo auf dem Bildschirm zählt nicht
            subprocess.run(["screencapture", "-x", "-o", "-l", window, picture], check=True)
        if window and len(FaceDetector().detect(cv2.imread(str(picture)))):
            return True
        time.sleep(2)
    return False


def quit_app(pid: int) -> None:
    """Wie „Beenden“ im Dock, ohne Freigabe für Automation."""
    script = f"ObjC.import('AppKit'); $.NSRunningApplication.runningApplicationWithProcessIdentifier({pid}).terminate"
    subprocess.run(["osascript", "-l", "JavaScript", "-e", script], check=True, timeout=60)


def main() -> None:
    dmg = Path(sys.argv[1]).resolve()
    results = dmg.parent.parent / "pruefung"  # nicht neben das DMG, der Ordner wird veröffentlicht
    results.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as folder:
        app, clip = Path(folder) / "Mittig.app", Path(folder) / "clip.avi"
        copy_app(dmg, app)
        subprocess.run(["codesign", "--verify", "--deep", "--strict", app], check=True)
        info = plistlib.loads((app / "Contents/Info.plist").read_bytes())
        check(info["CFBundleShortVersionString"] == __version__, f"Version {__version__}")
        check(info.get("NSCameraUsageDescription"), "Begründung für den Kamerazugriff")
        licenses = app / "Contents/Resources/lizenzen"
        check(list(licenses.glob("*LGPL*")), "Lizenztexte von Qt")
        check(
            any("FFmpeg" in f.read_text("utf-8") for f in licenses.glob("opencv*3RD-PARTY*")), "Lizenztext von FFmpeg"
        )
        write_clip(clip)

        home = Path(folder) / "home"  # eigene Einstellungen und eigenes Protokoll für diesen Lauf
        home.mkdir()
        process = subprocess.Popen(
            [app / "Contents/MacOS/Mittig", "--quelle", clip], env={**os.environ, "HOME": str(home)}
        )
        try:
            time.sleep(8)
            check(process.poll() is None, "App läuft")
            check(finds_face(process.pid, results / "fenster.png"), "Gesicht in der Vorschau im Fenster der App")
            quit_app(process.pid)
            check(process.wait(timeout=30) == 0, "Beenden wie über das Dock")
        finally:
            process.kill()
        log = (home / "Library/Logs/Mittig/mittig.log").read_text("utf-8")
    (results / "mittig.log").write_text(log, "utf-8")
    check("ERROR" not in log and "CRITICAL" not in log, "keine Fehler im Protokoll")


if __name__ == "__main__":
    main()
