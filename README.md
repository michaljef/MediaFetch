> **Archived branch (`old`):** This branch documents the legacy **v1.x.x** line (human-made, Tkinter/Python). For the current release (**v2.1.0** pre-release, vibe-coded with Claude), switch to the main/default branch.

# MediaFetch

**Download. Organize. Enjoy.**

A simple desktop application for downloading YouTube videos and music, managing your audio library, editing metadata and album covers, and preparing music for CD.

Everything you need to download and manage your media, in one place.

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![Platform](https://img.shields.io/badge/platform-Windows%20%7C%20Linux%20%7C%20macOS-lightgrey)

---

<table>
  <tr>
    <td align="center">
      <img src="assets/downloader-preview.png" width="100%" />
      <sub>Download (v1.1.0)</sub>
    </td>
    <td align="center">
      <img src="assets/editor-preview.png" width="100%" />
      <sub>Metadata & Covers (v1.1.0)</sub>
    </td>
  </tr>
</table>
<table>
  <tr>
    <td align="center">
      <img src="assets/v1.0,v1.1v2.1.png" width="100%" />
      <sub>v1.0.0; v1.1.0 & v2.1.0 differences</sub>
    </td>
  </tr>
</table>

---

## Version comparison (v1.x.x vs. v2.x.x)

| Version | Lineage | Distribution | Key notes |
|---|---|---|---|
| **v1.0.0** | Human-made | Package-only (Windows, Linux, macOS) | Czech UI, incomplete features; baseline before v1.1.0 |
| **v1.1.0** | Human-made - with help of Copilot | Package-only (Windows, Linux, macOS) | English UI, first stable full v1 release (documented below) |
| **v2.0.0** | Vibe-coded (Claude) | Superseded | Had Android bugs; replaced by v2.1.0 |
| **v2.1.0** | Vibe-coded (Claude) | Official pre-release: `exe`, `deb`, `flatpak`, `apk` + package-only `bat`/`sh` | Current generation (see main branch) |

### What changed between v1.x.x and v2.x.x

- **UI & architecture:** v1.x.x uses a multi-window Tkinter desktop setup; v2.1.0 consolidates into a single Qt/QML window with no background service or tray icon on exit.
- **Workflow & queue:** v2.1.0 adds a persistent queue (pause, history, paused resume after restart), pre-download metadata/cover editing, and `Ctrl+K` quick search.
- **Updates & helpers:** v2.1.0 supports in-app `yt-dlp` updates with checksum verification and optional helpers (HandBrakeCLI, ExifTool, c2patool) alongside FFmpeg and Deno/Node.js.
- **Tools & library:** v2.1.0 keeps compatibility with the `.library.json` index while adding broader media tools (video encoding, file metadata backup/undo, image utilities, format inspector) and library sync.
- **Mobile:** v2.1.0 adds a native Android app (Kotlin/Compose) with bundled Python, `yt-dlp`, and FFmpeg; v1.x.x is desktop-only.

> Note: The sections below describe the **v1.x.x** branch (primarily **v1.1.0**). **v1.0.0** had partial functionality and Czech localization.

---

## What can it do?

### Download videos and music

Download individual videos, entire playlists, albums and YouTube Music content.

- Audio and video downloads.
- Multiple format and quality options.
- Playlist and album support.
- Download selected playlist items.
- Automatic metadata and album cover embedding.
- Optional browser login or cookies for authenticated downloads.
- Smart library organization and duplicate detection.
- Remembers your previous settings.

### Manage your music library

Keep your music collection properly organized without needing a separate tagging application.

- Edit titles, artists, albums and other metadata.
- Add, replace or convert album covers.
- Automatically look up missing track and disc numbers.
- Edit individual tracks or entire albums at once.
- Convert audio files between supported formats.
- Preserve original files by default.

### Prepare music for CD

Prepare your music for audio CD burning, with automatic checks before export.

- Export directly from your downloaded library.
- FLAC or WAV output.
- Automatic conversion to CD audio specifications (44.1 kHz, 16-bit, stereo).
- Metadata and track number validation.
- Warnings for duplicate track numbers and oversized playlists.

---

## Getting started

### Installation and launch

No complicated manual setup is required. The launcher checks for dependencies, installs anything missing and starts the application.

| System | How to start |
|---|---|
| Windows | Double-click `launch.bat` |
| Linux / macOS | Run `chmod +x launch.sh && ./launch.sh` |

To update the underlying libraries (recommended if downloads suddenly stop working), run the launcher with the `update` argument:

```bash
./launch.sh update
