# PyInstaller: App als Ordner, ohne Konsole. Aufruf über tools/build.py
import os
import re
from pathlib import Path

from PyInstaller.utils.win32.versioninfo import (
    FixedFileInfo, StringFileInfo, StringStruct, StringTable, VarFileInfo, VarStruct, VSVersionInfo,
)

root = Path(SPECPATH).parent
version = os.environ["MITTIG_VERSION"]
numbers = (*map(int, version.split(".")), 0)
strings = {
    "CompanyName": "Seven64",
    "FileDescription": "Mittig",
    "FileVersion": version,
    "ProductName": "Mittig",
    "ProductVersion": version,
    "OriginalFilename": "Mittig.exe",
    "LegalCopyright": "Copyright (c) Nico Placzek, MIT",
}

a = Analysis(
    [str(root / "src/mittig/__main__.py")],
    pathex=[str(root / "src")],
    datas=[(str(root / "src/mittig/assets"), "mittig/assets")],
    excludes=["tkinter", "unittest", "pydoc", "PIL", "matplotlib", "PySide6.QtQml", "PySide6.QtQuick", "PySide6.QtOpenGL"],
)

# Nicht gebraucht: Videodecoder von OpenCV, Software-OpenGL, QML, PDF, Übersetzungen
unused = re.compile(
    r"opencv_videoio_ffmpeg|opengl32sw|Qt6(Qml|Quick|Pdf|OpenGL|VirtualKeyboard)|translations"
    r"|plugins.(platforminputcontexts|generic|networkinformation|tls)|imageformats.q(gif|icns|jpeg|pdf|tga|tiff|wbmp|webp)"
    r"|platforms.q(minimal|offscreen|direct2d)",
    re.I,
)
a.binaries = [entry for entry in a.binaries if not unused.search(entry[0])]
a.datas = [entry for entry in a.datas if not unused.search(entry[0])]

exe = EXE(
    PYZ(a.pure),
    a.scripts,
    exclude_binaries=True,
    name="Mittig",
    console=False,
    icon=str(root / "src/mittig/assets/app.ico"),
    version=VSVersionInfo(
        ffi=FixedFileInfo(filevers=numbers, prodvers=numbers),
        kids=[
            StringFileInfo([StringTable("040704b0", [StringStruct(k, v) for k, v in strings.items()])]),
            VarFileInfo([VarStruct("Translation", [0x407, 1200])]),
        ],
    ),
)
COLLECT(exe, a.binaries, a.datas, name="Mittig")
