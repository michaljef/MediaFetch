> [!NOTE]
> **Archived branch (`legacy`):** This branch documents the legacy **v1.x.x** line (human-made, Tkinter/Python). For the current release (**v2.1.0** pre-release, vibe-coded with Claude), switch to the main/default branch.

# MediaFetch - Legacy Version

**Download. Organize. Enjoy.**

A simple desktop application for downloading YouTube videos and music, managing your audio library, editing metadata and album covers, and preparing music for CD.

Everything you need to download and manage your media, in one place.

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
<br>
![Windows](https://img.shields.io/badge/Windows-0078D4?logo=data:image%2Fsvg%2Bxml%3Bbase64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCA0NDggNTEyIj48IS0tIUZvbnQgQXdlc29tZSBGcmVlIDcuMy4xIGJ5IEBmb250YXdlc29tZSAtIGh0dHBzOi8vZm9udGF3ZXNvbWUuY29tIExpY2Vuc2UgLSBodHRwczovL2ZvbnRhd2Vzb21lLmNvbS9saWNlbnNlL2ZyZWUgQ29weXJpZ2h0IDIwMjYgRm9udGljb25zLCBJbmMuLS0+PHBhdGggZmlsbD0iI2ZmZmZmZiIgZD0iTTAgOTMuN2wxODMuNi0yNS4zIDAgMTc3LjQtMTgzLjYgMCAwLTE1Mi4xek0wIDQxOC4zbDE4My42IDI1LjMgMC0xNzUuMi0xODMuNiAwIDAgMTQ5Ljl6bTIwMy44IDI4bDI0NC4yIDMzLjcgMC0yMTEuNi0yNDQuMiAwIDAgMTc3Ljl6bTAtMzgwLjZsMCAxODAuMSAyNDQuMiAwIDAtMjEzLjgtMjQ0LjIgMzMuN3oiLz48L3N2Zz4=)
![Linux](https://img.shields.io/badge/Linux-FCC624?logo=linux&logoColor=black)
![macOS](https://img.shields.io/badge/macOS%20(untested)-555555?logo=apple&logoColor=white)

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
| **v1.1.0** | Human-made - With help of Copilot| Package-only (Windows, Linux, macOS) | English UI, first stable full v1 release (documented below) |
| **v2.0.0** | Vibe-coded (Claude) | Superseded | Had Android bugs; replaced by v2.1.0 |
| **v2.1.0** | Vibe-coded (Claude) | Official pre-release: `exe`, `deb`, `flatpak`, `apk` + package-only `bat`/`sh` | Current generation (see main branch) |

### What changed between v1.x.x and v2.x.x

- **UI & architecture:** v1.x.x uses a multi-window Tkinter desktop setup; v2.1.0 consolidates into a single Qt/QML window with no background service or tray icon on exit.
- **Workflow & queue:** v2.1.0 adds a persistent queue (pause, history, paused resume after restart), pre-download metadata/cover editing, and `Ctrl+K` quick search.
- **Updates & helpers:** v2.1.0 supports in-app `yt-dlp` updates with checksum verification and optional helpers (HandBrakeCLI, ExifTool, c2patool) alongside FFmpeg and Deno/Node.js.
- **Tools & library:** v2.1.0 keeps compatibility with the `.library.json` index while adding broader media tools (video encoding, file metadata backup/undo, image utilities, format inspector) and library sync.
- **Mobile:** v2.1.0 adds a native Android app (Kotlin/Compose) with bundled Python, `yt-dlp`, and FFmpeg; v1.x.x is desktop-only.

> [!NOTE]
> The sections below describe the **v1.x.x** branch (primarily **v1.1.0**). **v1.0.0** had partial functionality and Czech localization.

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
```
On Windows:

```bat
launch.bat update

```

### Requirements

* Python 3.10+ with Tkinter
* FFmpeg (including ffprobe)
* Deno or a recent Node.js
* Python packages listed in `engine/requirements.txt`

The launcher can install system dependencies automatically:

* Windows: winget
* macOS: Homebrew
* Linux: apt, dnf, pacman, zypper or apk

---

## Download

The main feature of MediaFetch.

Paste one or more links (one per line), choose what you want to download and let the application handle the rest.

Supported sources include YouTube videos, playlists, albums and YouTube Music.

### Basic workflow

1. Paste your links into the input field.
2. Choose Audio or Video.
3. Select the desired format or resolution.
4. Configure metadata, covers and other options.
5. Click **Download**.

Your last-used settings are automatically remembered.

### Audio quality

The `best` audio format avoids unnecessary re-encoding and preserves the best available source quality.

Keep in mind that selecting a higher bitrate cannot improve the original audio quality.

### Login and cookies

Login is optional. You can authenticate using either:

* A supported browser profile.
* A manually exported `cookies.txt` file.

The application includes a cookie verification function and an integrated explanation of how to export cookies.

Higher Premium audio quality requires an active YouTube Premium account.

**Windows note:** Firefox is generally the most reliable browser source. Chrome and Edge often prevent cookie reading on Windows.

> [!CAUTION]
> **Security warning:** Cookies provide access to your account. If you enable Remember cookies, an unencrypted copy is stored in `.cache/`. Never share this folder or commit it to a public repository. Using your main account with yt-dlp may also result in account restrictions. Consider using a secondary account.

### Library organization

Choose between two organization modes.

**Standard mode (default)**

* Playlists and albums are stored in `albums-playlists/<name>/`.
* Individual tracks are stored in `individually/`.
* Downloaded tracks include their playlist position and title in the filename.

**Smart organization**

* Tracks are placed into their actual album folders whenever album information is available.
* Tracks without album information are grouped into a folder named after the playlist.
* Regular playlists also receive an M3U8 playlist file and an associated cover in `_Playlists/`.

In both modes, playlist positions are never incorrectly written as track numbers.

### Duplicate detection and existing files

MediaFetch keeps track of downloaded files using video IDs and a library index (`downloaded/.library.json`).

Existing files are checked for:

* File type and format.
* Audio or video quality.
* File integrity.

Standard mode checks the target folder, while Smart mode checks the entire library.

Unsuitable existing files are preserved, and new downloads receive a filename suffix. Damaged files are renamed with a `.broken` extension.

**Force re-download** allows you to overwrite an existing file with the same name.

If a download fails or is interrupted, the application merges the partial result into the existing M3U8 playlist instead of shortening it. Simply run the same link again to resume updating the library. Already downloaded tracks are not downloaded again.

---

## Metadata & covers

A built-in audio editor for maintaining your music collection.

Add individual files or entire folders and edit their metadata directly.

### Supported formats

MP3, M4A, FLAC, OPUS, OGG and WAV.

### Editing features

* Edit metadata for multiple tracks simultaneously.
* Apply changes to all selected tracks, or to all tracks when nothing is selected.
* Empty fields leave existing values unchanged.
* Double-click individual tracks to override their metadata (marked with `*`).
* Album mode keeps shared album information when switching between tracks.
* Sort tracks by album and track number when available.

### Track and disc numbering

Missing track and disc numbers can be automatically looked up through the public Deezer API. No API key is required.

Matching uses the track title, artist, album and duration. Only the missing number is written, while existing values are preserved.

Files that could not be matched are listed in a warning.

**Privacy note:** Track titles and artist names are sent to Deezer for matching. Please review its terms of use.

### Album covers

Add or replace album artwork. Images are automatically converted to square JPEG covers, using cropping or padding as needed.

WAV files do not support embedded covers.

### Saving and conversion

* **Save over the originals:** Allows Save to overwrite the original files.
* **Convert all to:** Converts all files being saved to the selected format.
* By default, originals remain untouched.
* Edited files are saved in `output/edited/`.
* Previously edited files with the same name are overwritten.

---

## CD export

Prepare your music for burning to an audio CD.

You can export directly from your downloaded library or add your own files and folders.

Double-click a library folder to select it. A ★ indicates a folder used in the current session.

### Export formats

| Format | Features |
| --- | --- |
| FLAC (default) | Preserves metadata and album covers |
| WAV | Limited metadata support, no embedded covers |

All exported audio is converted to:

* 44.1 kHz sample rate
* 16-bit resolution
* Stereo

### Automatic checks

Before exporting, MediaFetch checks for:

* Missing metadata.
* Duplicate track numbers.
* Playlists exceeding the 80-minute CD capacity.

Long playlists can be split across multiple discs.

Warnings can be disabled and restored using **Reset warnings**.

**Note:** MediaFetch prepares the audio files. Actual CD burning is done using your preferred disc-burning software.

---

## File structure

The output folders are organized automatically and can be customized for audio and video separately.

```text
output/
├── audio/
│   ├── downloaded/
│   │   ├── albums-playlists/
│   │   └── individually/
│   ├── edited/
│   └── cd-export/
│
└── video/
    ├── playlists/
    └── individually/
```

In Smart organization mode, additional `_Playlists/` folders contain M3U8 playlists and associated covers.

When upgrading from an older version, move the previous `output/downloaded` folder into `output/audio/`.

---

## Troubleshooting

### YouTube downloads suddenly stop working

First, try updating the underlying libraries:

```bash
./launch.sh update
```

Also make sure Deno or Node.js is installed and available.

### Windows Explorer displays an old album cover

Check the embedded cover in VLC first. If it is correct, clear the Windows thumbnail cache using Disk Cleanup.

Explorer may not display album covers for OPUS and OGG files.

### Something else isn't working?

Check the log displayed at the bottom of the application window.

The current session log is stored in:

```text
.cache/latest.log
```

Use **Save Log** to create a timestamped copy.

Logs may contain file names and paths, so review them before sharing.

---

## Disclaimer

MediaFetch is an independent media downloading and management tool built around [yt-dlp](https://github.com/yt-dlp/yt-dlp).

It is not affiliated with, endorsed by, or officially connected to YouTube, Google, or any other content platform.

**You are solely responsible for how you use this software.**

* Only download content that you own, have explicit permission to download, or are otherwise legally entitled to access and reproduce.
* Respect copyright, intellectual property rights and the Terms of Service of the platforms you use.
* Do not distribute copyrighted material without authorization.
* This software grants no rights to download, reproduce or redistribute third-party content.

The developer does not encourage or condone copyright infringement, unauthorized distribution or misuse.

This project is provided **"AS IS"**, without warranty of any kind. To the extent permitted by applicable law, the developer is not responsible for any misuse, damages, claims or legal consequences arising from its use.

### Third-party components

MediaFetch relies on external software and libraries, each subject to its own licenses and terms:

* [yt-dlp](https://github.com/yt-dlp/yt-dlp)
* [FFmpeg](https://ffmpeg.org/legal.html)
* [Mutagen](https://github.com/quodlibet/mutagen)
* [Pillow](https://github.com/python-pillow/Pillow)
* [Deno](https://github.com/denoland/deno) / [Node.js](https://github.com/nodejs/node)

> [!NOTE]
> Some of the text above was re-generated with help of an AI.
