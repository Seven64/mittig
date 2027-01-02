# Fremde Bestandteile

Mittig selbst steht unter der [MIT-Lizenz](LICENSE). Das Setup für Windows und die DMGs für macOS enthalten außerdem:

| Bestandteil | Version | Zweck | Lizenz |
|---|---|---|---|
| [Python](https://www.python.org) | 3.12 | Laufzeit | PSF-2.0 |
| [Qt](https://www.qt.io) und [PySide6](https://doc.qt.io/qtforpython-6/) | 6.12.1 | Oberfläche | LGPL-3.0 |
| [OpenCV](https://opencv.org) | 5.1.0 | Webcam, Bildverarbeitung, Erkennung | Apache-2.0 |
| [FFmpeg](https://ffmpeg.org), nur macOS | 9.0.2 | Videodateien lesen | LGPL-2.1 |
| [NumPy](https://numpy.org) | 2.6.0 | Rechnen mit Bilddaten | BSD-3-Clause |
| [YuNet](https://github.com/opencv/opencv_zoo/tree/main/models/face_detection_yunet) | 2023mar | Modell zur Gesichtserkennung | MIT |
| [PyInstaller](https://pyinstaller.org) | 6.22.3 | Startprogramm der App | GPL-2.0 mit Ausnahme für gepackte Programme |

Die vollständigen Lizenztexte liegen nach der Installation im Ordner `lizenzen` neben `Mittig.exe`, am Mac in
`Mittig.app/Contents/Resources/lizenzen`.

**FFmpeg (LGPL), nur macOS:** Die Bibliotheken stammen unverändert aus dem Paket `opencv-python-headless` und liegen als einzelne Dateien in
`Mittig.app/Contents/Frameworks`. Quelltext: [FFmpeg 9.0.2](https://ffmpeg.org/releases/ffmpeg-9.0.2.tar.xz), Bauskripte des Pakets:
[opencv-python](https://github.com/opencv/opencv-python). Gebaut ohne GPL-Teile mit `--enable-shared --enable-pthreads --disable-ffplay
--enable-libdav1d --enable-libvpx --enable-openssl --enable-videotoolbox --enable-audiotoolbox`, für Apple Silicon zusätzlich `--enable-neon`.

**Qt austauschen (LGPL):** Qt und PySide6 sind unverändert und liegen als einzelne DLLs in `_internal\PySide6`. Sie lassen sich dort durch eine
eigene, kompatible Fassung ersetzen. Quelltexte: [download.qt.io](https://download.qt.io/official_releases/QtForPython/).

Am Mac liegen sie in `Mittig.app/Contents/Frameworks`, nach dem Austausch die App mit `codesign --force --deep --sign - Mittig.app` neu
signieren.

Nicht enthalten sind OBS Studio, dessen Kameratreiber und `pyvirtualcam`.

Das Demo-Video in `video/` und die Bilder in `docs/images/` zeigen den Autor des Projekts.
