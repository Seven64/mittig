<h1 align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/logo-white.svg">
    <source media="(prefers-color-scheme: light)" srcset="docs/assets/logo-black.svg">
    <img src="docs/assets/logo-black.svg" alt="Mittig" height="64">
  </picture>
</h1>

<p align="center"><a href="README.md">Deutsch</a> · <b>English</b></p>

<p align="center">
  Your webcam follows your face: zoom and pan happen on their own.<br>
  A Windows app with its own virtual camera. No OBS, no admin rights, no cloud.
</p>

<p align="center">
  <a href="https://github.com/Seven64/mittig/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/Seven64/mittig/ci.yml?branch=main&amp;label=CI&amp;labelColor=0A0A0A&amp;color=5A5A57" alt="CI status"></a>
  <a href="https://github.com/Seven64/mittig/releases/latest"><img src="https://img.shields.io/github/v/release/Seven64/mittig?label=Release&amp;labelColor=0A0A0A&amp;color=5A5A57" alt="Latest release"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-5A5A57?labelColor=0A0A0A" alt="License: MIT"></a>
</p>

![Mittig showing the detected face and the selected crop](docs/images/kamerabild.png)

> [!NOTE]
> “Mittig” is German for “centred”. Up to version 1 the project was called “Head-Tracking” and needed OBS. The app and the detailed manuals are
> in German; the installer also speaks English.

## What it does

| Area | Details |
|---|---|
| **Tracking** | Finds faces in real time, keeps yours in the centre and zooms to match. Small movements do not move the camera |
| **One person or everyone** | Stays with you when somebody walks past, or always frames the whole group |
| **Virtual camera** | Shows up as “Mittig Camera” in video apps and browsers. Several apps can use it at once |
| **Pause** | Really switches the webcam off. Others see a neutral picture |
| **Privacy** | Everything stays on your computer. No account, no telemetry, no recording |

## Quickstart

You need 64-bit Windows 10 (1809 or later) or Windows 11 and a webcam.

1. Download `Mittig-Setup-<version>.exe` from the [latest release](https://github.com/Seven64/mittig/releases/latest) and run it. The file is not
   signed, so Windows shows a warning. Compare it with `SHA256SUMS` first.
2. Pick your webcam at the top right.
3. Select “Mittig Camera” in Teams, Zoom, Meet or any other video app. Restart that app if it was already open.

| Key | Effect |
|---|---|
| `P` | Pause (Pause): webcam off |
| `T` | Tracking on or off (Verfolgung) |
| `V` | Switch between result and full camera picture |
| `S` | Save a picture to `Pictures\Mittig` |
| `Ctrl`+`Q` | Quit |

## Limits

- Desktop apps and browsers only. The Windows Camera app and some Store apps do not list “Mittig Camera”.
- Zooming enlarges a part of the picture and costs sharpness.
- Windows on ARM is untested. The old script for macOS and Linux is in [`legacy/`](legacy/README.md).

## License

[MIT](LICENSE). Third-party components: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
