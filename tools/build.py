"""Baut Mittig für das System, auf dem es läuft: Kamera, App und Setup (Windows) oder DMG (macOS).

Aufruf: python tools/build.py [kamera] [app] [setup] [--ausgabe ORDNER]
Ohne Angabe laufen alle drei Schritte. Mit der Umgebungsvariable SIGNATUR signiert der Schritt „setup“ die App, den
Uninstaller und das Setup, siehe docs/CODE-SIGNING.md. Das Setup braucht Inno Setup 6 (ISCC im PATH, im
Standardordner oder über die Umgebungsvariable ISCC). macOS braucht die Xcode Command Line Tools."""

import argparse
import hashlib
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from importlib import metadata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VERSION = re.search(r'__version__ = "([^"]+)"', (ROOT / "src/mittig/__init__.py").read_text("utf-8"))[1]
MACOS = sys.platform == "darwin"
RESOURCE = """#include <windows.h>
1 VERSIONINFO FILEVERSION {numbers} PRODUCTVERSION {numbers} FILEOS VOS_NT_WINDOWS32 FILETYPE VFT_DLL
BEGIN
  BLOCK "StringFileInfo" BEGIN BLOCK "040704b0" BEGIN
    VALUE "CompanyName", "Seven64"
    VALUE "FileDescription", "Mittig Camera"
    VALUE "FileVersion", "{version}"
    VALUE "ProductName", "Mittig"
    VALUE "ProductVersion", "{version}"
    VALUE "LegalCopyright", "Copyright (c) Nico Placzek, MIT"
  END END
  BLOCK "VarFileInfo" BEGIN VALUE "Translation", 0x407, 1200 END
END
"""


def run(*command: object, **options) -> None:
    print("+", " ".join(str(c) for c in command), flush=True)
    subprocess.run([str(c) for c in command], check=True, **options)


def build_camera(out: Path) -> None:
    folder = out / "kamera"
    folder.mkdir(parents=True, exist_ok=True)
    resource = folder / "version.rc"
    resource.write_text(RESOURCE.format(version=VERSION, numbers=",".join([*VERSION.split("."), "0"])), "utf-8")
    source = ROOT / "native/vcam"

    def compile_dll(target: tuple[str, int]) -> None:
        arch, bits = target
        run(
            *(sys.executable, "-m", "ziglang", "c++", "-target", f"{arch}-windows-gnu", "-shared", "-O2", "-s"),
            *("-fno-exceptions", "-fno-rtti", "-fno-sanitize=all", "-Wall", "-Wno-inconsistent-missing-override"),
            *("-o", folder / f"MittigCam{bits}.dll", source / "vcam.cpp", source / "vcam.def", resource),
            *("-lole32", "-loleaut32", "-luuid", "-lgdi32", "-luser32", "-ladvapi32"),
        )

    with ThreadPoolExecutor() as pool:
        list(pool.map(compile_dll, (("x86_64", 64), ("x86", 32))))
    for rest in (*folder.glob("*.lib"), *folder.glob("*.pdb"), resource):
        rest.unlink()


def build_camera_macos(out: Path) -> None:
    folder = out / "kamera"
    folder.mkdir(parents=True, exist_ok=True)
    frameworks = ("AVFoundation", "CoreMedia", "CoreMediaIO", "CoreVideo", "Foundation")
    run(
        *("xcrun", "clang++", "-dynamiclib", "-std=c++17", "-fobjc-arc", "-fvisibility=hidden", "-O2", "-Wall"),
        *("-Werror", "-mmacosx-version-min=15.0", "-install_name", "@rpath/libmittigcam.dylib"),
        *(part for name in frameworks for part in ("-framework", name)),
        *("-o", folder / "libmittigcam.dylib", ROOT / "native/macos/mittigcam.mm"),
    )


def collect_licenses(target: Path) -> None:
    """Lizenztexte aller mitgelieferten Bestandteile."""
    target.mkdir(parents=True, exist_ok=True)
    shutil.copy(ROOT / "LICENSE", target / "Mittig.txt")
    shutil.copy(ROOT / "THIRD_PARTY_NOTICES.md", target)
    shutil.copytree(ROOT / "installer/lizenzen", target, dirs_exist_ok=True)
    library = f"lib/python{sys.version_info.major}.{sys.version_info.minor}"
    for python in (Path(sys.base_prefix) / "LICENSE.txt", Path(sys.base_prefix) / library / "LICENSE.txt"):
        if python.is_file():
            shutil.copy(python, target / "Python.txt")
    for package in ("numpy", "opencv-python-headless", "PySide6-Essentials", "shiboken6", "pyinstaller"):
        for file in metadata.files(package) or []:
            if ".dist-info" in str(file) and re.search(r"licen[sc]e|copying|notice", str(file), re.I):
                source = Path(file.locate())
                if source.is_file() and "Commercial" not in source.name:
                    name = re.sub(r"[^\w.-]+", "_", str(file).split(".dist-info")[1].strip("\\/"))
                    shutil.copy(source, target / f"{package}_{name}{'' if source.suffix else '.txt'}")


def build_app(out: Path) -> None:
    environment = {**os.environ, "MITTIG_VERSION": VERSION}
    work, app = out / "pyinstaller", out / "app"
    run(
        *(sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--log-level", "WARN"),
        *("--workpath", work, "--distpath", app, ROOT / "installer/mittig.spec"),
        env=environment,
    )
    target = app / "Mittig"
    camera = target / "kamera" / VERSION
    camera.mkdir(parents=True)
    for dll in (out / "kamera").glob("*.dll"):
        shutil.copy(dll, camera)
    collect_licenses(target / "lizenzen")
    size = sum(f.stat().st_size for f in target.rglob("*") if f.is_file())
    print(f"App: {target}, {size / 1e6:.0f} MB")


def build_icon(target: Path) -> None:
    with tempfile.TemporaryDirectory() as folder:
        icons = Path(folder) / "Mittig.iconset"
        icons.mkdir()
        for size in (16, 32, 128, 256, 512):
            for factor, suffix in ((1, ""), (2, "@2x")):
                if size * factor <= 512:  # größer ist die Vorlage nicht
                    file = icons / f"icon_{size}x{size}{suffix}.png"
                    source = ROOT / "docs/assets/app-icon.png"
                    run("sips", "-z", size * factor, size * factor, source, "--out", file, stdout=subprocess.DEVNULL)
        run("iconutil", "--convert", "icns", "--output", target, icons)


def build_app_macos(out: Path) -> None:
    build_icon(out / "Mittig.icns")
    collect_licenses(out / "lizenzen")  # vor dem Packen, sonst passt die Signatur nicht mehr
    run(
        *(sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--log-level", "WARN"),
        *("--workpath", out / "pyinstaller", "--distpath", out / "app", ROOT / "installer/mittig-macos.spec"),
        env={**os.environ, "MITTIG_VERSION": VERSION, "MITTIG_BUILD": str(out)},
    )
    app = out / "app" / "Mittig.app"
    run("codesign", "--verify", "--deep", "--strict", app)
    print(f"App: {app}")


def build_dmg(out: Path) -> None:
    target = out / "setup"
    target.mkdir(parents=True, exist_ok=True)
    chip = {"arm64": "Apple-Silicon", "x86_64": "Intel"}[platform.machine()]
    dmg = target / f"Mittig-{VERSION}-macOS-{chip}.dmg"
    with tempfile.TemporaryDirectory() as folder:
        run("ditto", out / "app" / "Mittig.app", Path(folder) / "Mittig.app")
        (Path(folder) / "Applications").symlink_to("/Applications")
        command = ("hdiutil", "create", "-volname", "Mittig", "-srcfolder", folder, "-format", "UDZO", "-ov", dmg)
        for attempt in range(3):  # meldet gelegentlich „Resource busy“, solange der Virenscanner von macOS liest
            try:
                run(*command)
                break
            except subprocess.CalledProcessError:
                if attempt == 2:
                    raise
                time.sleep(5)
    write_checksum(dmg)


def find_iscc() -> str:
    for candidate in (
        os.environ.get("ISCC"),
        shutil.which("ISCC"),
        *(rf"{os.environ.get(v, '')}\Inno Setup 6\ISCC.exe" for v in ("ProgramFiles(x86)", "ProgramFiles")),
        rf"{os.environ.get('LOCALAPPDATA', '')}\Programs\Inno Setup 6\ISCC.exe",
    ):
        if candidate and Path(candidate).is_file():
            return candidate
    sys.exit("Inno Setup 6 fehlt: winget install JRSoftware.InnoSetup")


SIGN = ("pwsh", "-NoProfile", "-File", ROOT / "tools/signieren.ps1", "-Pfad")


def build_setup(out: Path) -> None:
    target = out / "setup"
    app = out / "app" / "Mittig"
    options = []
    if os.environ.get("SIGNATUR"):
        run(*SIGN, app)
        # Inno Setup ruft das für Setup und Uninstaller auf. $q: Anführungszeichen, $f: Datei samt Anführungszeichen
        options = ["/DSignieren", f"/Ssignieren=pwsh -NoProfile -File $q{SIGN[3]}$q -Pfad $f"]
    options += [f"/DVersion={VERSION}", f"/DApp={app}", f"/O{target}"]
    run(find_iscc(), "/Qp", *options, ROOT / "installer/mittig.iss")
    write_checksum(target / f"Mittig-Setup-{VERSION}.exe")


def write_checksum(file: Path) -> None:
    checksum = hashlib.sha256(file.read_bytes()).hexdigest()
    (file.parent / "SHA256SUMS").write_text(f"{checksum}  {file.name}\n", "utf-8", newline="\n")
    print(f"Fertig: {file}, {file.stat().st_size / 1e6:.0f} MB, SHA-256 {checksum}")


if __name__ == "__main__":
    steps = {"kamera": build_camera, "app": build_app, "setup": build_setup}
    if MACOS:
        steps = {"kamera": build_camera_macos, "app": build_app_macos, "setup": build_dmg}
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("schritte", nargs="*", metavar="schritt", help="kamera, app oder setup")
    parser.add_argument("--ausgabe", type=Path, default=ROOT / "build")
    arguments = parser.parse_args()
    if unknown := set(arguments.schritte) - set(steps):
        parser.error(f"unbekannter Schritt: {', '.join(unknown)}")
    for step in arguments.schritte or steps:
        steps[step](arguments.ausgabe.resolve())
