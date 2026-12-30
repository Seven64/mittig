"""Probe des fertigen DMG unter macOS: App herauskopieren, starten, Bild prüfen, beenden.

Aufruf: python tools/check_dmg.py build/setup/Mittig-x.y.z-macOS-….dmg
Die Webcam bleibt aus, Quelle ist das Demo-Video. Die Ausgabe an die Kamera von OBS prüft das Skript nicht,
OBS lässt sich auf den Rechnern von GitHub nicht ohne Klick eines Menschen einrichten."""

import plistlib
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import cv2

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from mittig import __version__, system  # noqa: E402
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


def finds_face(picture: Path) -> bool:
    for _ in range(10):
        subprocess.run(["screencapture", "-x", picture], check=True)
        if len(FaceDetector().detect(cv2.imread(str(picture)))):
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
        check(list((app / "Contents/Resources/lizenzen").glob("*LGPL*")), "Lizenztexte vorhanden")
        write_clip(clip)

        process = subprocess.Popen([app / "Contents/MacOS/Mittig", "--quelle", clip])
        try:
            time.sleep(8)
            check(process.poll() is None, "App läuft")
            check(finds_face(results / "bildschirm.png"), "Gesicht in der Vorschau auf dem Bildschirm")
            quit_app(process.pid)
            check(process.wait(timeout=30) == 0, "Beenden wie über das Dock")
        finally:
            process.kill()
    log = system.log_path().read_text("utf-8")
    (results / "mittig.log").write_text(log, "utf-8")
    check("ERROR" not in log and "CRITICAL" not in log, "keine Fehler im Protokoll")


if __name__ == "__main__":
    main()
