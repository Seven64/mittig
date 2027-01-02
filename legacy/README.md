# Version 1: Skript für macOS und Linux

Das ursprüngliche `head_tracking.py`, unverändert. Mittig gibt es inzwischen als App für Windows und macOS. Wer Linux nutzt, kann dieses
Skript weiter verwenden, neue Funktionen bekommt es nicht.

```sh
python3 -m venv venv && . venv/bin/activate
pip install -r requirements.txt     # feste Versionen von 2023, braucht Python 3.8 bis 3.11
python head_tracking.py             # V blendet den Rahmen ein und aus, Q beendet
```

Die virtuelle Kamera kommt hier von außen:

| System | Nötig |
|---|---|
| **Linux** | Kernelmodul `v4l2loopback`: `sudo apt install v4l2loopback-dkms && sudo modprobe v4l2loopback devices=1` |
| **macOS** | [OBS Studio](https://obsproject.com), dort einmal „Virtuelle Kamera starten“ |

`pyvirtualcam` steht unter GPL-2.0. Das ist zu beachten, wenn das Skript zusammen mit dem Paket weitergegeben wird.
