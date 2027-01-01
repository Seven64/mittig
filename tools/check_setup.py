"""Probe des fertigen Setups: installieren, Bild der virtuellen Kamera prüfen, entfernen.

Aufruf: python tools/check_setup.py build/setup/Mittig-Setup-x.y.z.exe
Ersetzt und entfernt eine vorhandene Installation. Die Webcam bleibt aus, Quelle ist das Demo-Video."""

import ctypes
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from mittig import __version__, vcam  # noqa: E402
from mittig.detector import FaceDetector  # noqa: E402

SILENT = ("/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART")


def check(condition: object, text: str) -> None:
    print(("ok      " if condition else "FEHLER  ") + text, flush=True)
    if not condition:
        sys.exit(1)


def camera_index(dll: Path) -> int:
    function = ctypes.WinDLL(str(dll)).MtListCameras
    buffer = ctypes.create_unicode_buffer(16384)
    function(buffer, len(buffer))
    names = [line.split("\t")[0] for line in buffer.value.splitlines()]
    return names.index(vcam.CAMERA_NAME) if vcam.CAMERA_NAME in names else -1


def read_camera(index: int, frames: int = 20) -> np.ndarray:
    capture = cv2.VideoCapture(index, cv2.CAP_DSHOW)
    image = None
    for _ in range(frames):
        _, image = capture.read()
    capture.release()
    return image


def main() -> None:
    setup = Path(sys.argv[1]).resolve()
    log = setup.parent.parent / "check_setup.log"  # nicht neben das Setup, der Ordner wird veröffentlicht
    app = Path(os.environ["LOCALAPPDATA"]) / "Programs" / "Mittig"
    subprocess.run([setup, *SILENT, f"/LOG={log}"], check=True, timeout=180)
    check((app / "Mittig.exe").is_file(), f"installiert in {app}")
    for bits in (64, 32):
        check(vcam.registered_dll(bits) == app / "kamera" / __version__ / f"MittigCam{bits}.dll", f"Kamera {bits} Bit")
    check(list((app / "lizenzen").glob("*LGPL*")), "Lizenztexte vorhanden")
    if os.environ.get("SIGNATUR"):  # Setup, Uninstaller und jede installierte Programmdatei
        for path in (setup, app / "unins000.exe", app):
            command = ["pwsh", "-NoProfile", "-File", ROOT / "tools/signieren.ps1", "-Pfad", path, "-Pruefen"]
            check(subprocess.run(command).returncode == 0, f"Signatur: {path.name}")

    # Kopie der DLL laden: Die installierte darf beim Entfernen nicht in Benutzung sein.
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        dll = Path(folder) / "liste.dll"
        dll.write_bytes((app / "kamera" / __version__ / "MittigCam64.dll").read_bytes())
        index = camera_index(dll)
        check(index >= 0, "„Mittig Camera“ steht in der Kameraliste")

        clip = Path(folder) / "clip.avi"
        source = cv2.VideoCapture(str(ROOT / "video" / "VCbhYCzgBF.mp4"))
        writer = cv2.VideoWriter(str(clip), cv2.VideoWriter.fourcc(*"MJPG"), 30, (800, 450))
        for _ in range(90):
            writer.write(source.read()[1][130:580, 10:810])
        writer.release()

        probe = [sys.executable, __file__, "--lesen", str(index)]
        check(subprocess.run([*probe, "hinweis"]).returncode == 0, "ohne App: Hinweisbild")
        process = subprocess.Popen([app / "Mittig.exe", "--quelle", str(clip)])
        try:
            time.sleep(8)
            check(process.poll() is None, "App läuft")
            check(subprocess.run([*probe, "gesicht"]).returncode == 0, "mit App: Gesicht im Bild der virtuellen Kamera")
        finally:
            process.kill()
            process.wait()

    subprocess.run([app / "unins000.exe", *SILENT], check=True, timeout=120)
    end = time.monotonic() + 30  # das Entfernen läuft in einem eigenen Prozess zu Ende
    while (app / "Mittig.exe").exists() and time.monotonic() < end:
        time.sleep(0.5)
    time.sleep(1)
    check(not (app / "Mittig.exe").exists(), "Programm entfernt")
    check(vcam.registered_dll(64) is None and vcam.registered_dll(32) is None, "Kamera ausgetragen")


if __name__ == "__main__":
    if sys.argv[1] == "--lesen":  # eigener Prozess, damit die Kamera-DLL danach wieder frei ist
        picture = read_camera(int(sys.argv[2]))
        found = picture is not None and len(FaceDetector().detect(picture)) > 0
        dark = picture is not None and picture.mean() < 40
        sys.exit(not (found if sys.argv[3] == "gesicht" else dark))
    main()
