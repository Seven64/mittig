# PyInstaller: Programmpaket für macOS. Aufruf über tools/build.py
import os
import re
from pathlib import Path

root = Path(SPECPATH).parent
build = Path(os.environ["MITTIG_BUILD"])
version = os.environ["MITTIG_VERSION"]

a = Analysis(
    [str(root / "src/mittig/__main__.py")],
    pathex=[str(root / "src")],
    binaries=[(str(build / "kamera/libmittigcam.dylib"), ".")],
    datas=[(str(root / "src/mittig/assets"), "mittig/assets"), (str(build / "lizenzen"), "lizenzen")],
    excludes=["tkinter", "unittest", "pydoc", "PIL", "matplotlib", "PySide6.QtQml", "PySide6.QtQuick", "PySide6.QtOpenGL"],
)

# Nicht gebraucht: QML, PDF, Übersetzungen, weitere Bildformate
unused = re.compile(
    r"Qt(Qml|Quick|Pdf|OpenGL|VirtualKeyboard)|translations"
    r"|plugins.(platforminputcontexts|generic|networkinformation|tls)|imageformats.libq(gif|icns|jpeg|pdf|tga|tiff|wbmp|webp)"
    r"|platforms.libq(minimal|offscreen)",
)
a.binaries = [entry for entry in a.binaries if not unused.search(entry[0])]
a.datas = [entry for entry in a.datas if not unused.search(entry[0])]

exe = EXE(PYZ(a.pure), a.scripts, exclude_binaries=True, name="Mittig", console=False)
BUNDLE(
    COLLECT(exe, a.binaries, a.datas, name="Mittig"),
    name="Mittig.app",
    icon=str(build / "Mittig.icns"),
    bundle_identifier="io.github.seven64.mittig",
    version=version,
    info_plist={
        "CFBundleVersion": version,
        "CFBundleDevelopmentRegion": "de",
        "LSMinimumSystemVersion": "15.0",  # Vorgabe von OpenCV
        "LSApplicationCategoryType": "public.app-category.video",
        "NSCameraUsageDescription": "Mittig sucht im Kamerabild dein Gesicht und richtet den Ausschnitt danach aus. Bilder verlassen den Mac nicht.",
        "NSHumanReadableCopyright": "Copyright (c) Nico Placzek, MIT",
    },
)
