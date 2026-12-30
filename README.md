# MediaFetch

**Download. Organize. Enjoy.**

One window for downloading video and music, keeping a music library, converting, encoding and editing metadata.
When you close it, nothing keeps running: no service, no tray icon.

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
<br>
![Windows](https://img.shields.io/badge/Windows-0078D4?logo=data:image%2Fsvg%2Bxml%3Bbase64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCA0NDggNTEyIj48IS0tIUZvbnQgQXdlc29tZSBGcmVlIDcuMy4xIGJ5IEBmb250YXdlc29tZSAtIGh0dHBzOi8vZm9udGF3ZXNvbWUuY29tIExpY2Vuc2UgLSBodHRwczovL2ZvbnRhd2Vzb21lLmNvbS9saWNlbnNlL2ZyZWUgQ29weXJpZ2h0IDIwMjYgRm9udGljb25zLCBJbmMuLS0+PHBhdGggZmlsbD0iI2ZmZmZmZiIgZD0iTTAgOTMuN2wxODMuNi0yNS4zIDAgMTc3LjQtMTgzLjYgMCAwLTE1Mi4xek0wIDQxOC4zbDE4My42IDI1LjMgMC0xNzUuMi0xODMuNiAwIDAgMTQ5Ljl6bTIwMy44IDI4bDI0NC4yIDMzLjcgMC0yMTEuNi0yNDQuMiAwIDAgMTc3Ljl6bTAtMzgwLjZsMCAxODAuMSAyNDQuMiAwIDAtMjEzLjgtMjQ0LjIgMzMuN3oiLz48L3N2Zz4=)
![Linux](https://img.shields.io/badge/Linux-FCC624?logo=linux&logoColor=black)
![macOS](https://img.shields.io/badge/macOS%20(untested)-555555?logo=apple&logoColor=white)
![Android](https://img.shields.io/badge/Android-3DDC84?logo=android&logoColor=white)

[![Download latest release](https://img.shields.io/badge/Download-Latest%20release-2ea44f?style=flat&logo=github&logoColor=white)](https://github.com/michaljef/MediaFetch/releases/latest)

<p align="center"><img src="assets/home.png" width="90%" alt="Home page with a loaded video, quality and format options" /></p>
<p align="center">
  <img src="assets/queue.png" width="49%" alt="Queue with downloads, encoding and conversion" />
  <img src="assets/tags.png" width="49%" alt="Editing the tags of an album" />
</p>
<p align="center">
  <img src="assets/tools.png" width="49%" alt="Tools" />
  <img src="assets/library.png" width="49%" alt="Library" />
</p>

---

> [!NOTE]
> MediaFetch builds upon the original, human-developed concept and core
> principles of its [legacy version](https://github.com/michaljef/MediaFetch/tree/legacy).
> Version 2.0.0 and newer use extensive AI-assisted development.
> [Read more about the development](#ai-assisted-development)

---

## Download

Get the latest version on the [Releases](https://github.com/michaljef/MediaFetch/releases) page.

| System | How to start |
|---|---|
| Windows | Unpack the ZIP and start `MediaFetch.exe` |
| Ubuntu 22.04+, Debian 12+ | `sudo apt install ./mediafetch_<version>_amd64.deb` |
| Other Linux | `flatpak install MediaFetch-<version>-linux-x86_64.flatpak`, then start it from the menu |
| Android 10+ | Install the `arm64-v8a` APK. No Termux needed |
| macOS | Run it from the source code, see below. Not tested there yet |

The Flatpak has FFmpeg and Deno inside, but it only sees your Downloads, Music, Videos and Pictures. HandBrake, ExifTool and signing in with browser
cookies need the DEB or the source code; a `cookies.txt` file works everywhere.

### From the source code

You need Python 3.10 or newer. Start `launch.bat` on Windows or `./launch.sh` on Linux and macOS.
The launcher creates `.venv` and installs the packages by itself.

| Option | What it does |
|---|---|
| `--console` | keeps a terminal open with the output |
| `--reinstall` | installs the packages again |

### Helper programs

**Settings → Components** finds them on your system and can install the missing ones:

| Program | Used for | Needed |
|---|---|---|
| FFmpeg | joining, conversion, tags, covers | yes |
| Deno or Node.js | without it YouTube offers only some formats | recommended |
| HandBrakeCLI | video encoder | no |
| ExifTool | metadata of photos, videos and PDFs | no |
| c2patool | content origin records (C2PA) | no |

## What it can do

- **Home**: a link or a search, preview, choice of quality, codec, subtitles, a part of the video and playlist items.
  Metadata and the cover can be edited **before the download**.
- **Music**: Standard layout (a folder per playlist) or Smart (by album, no duplicates), M3U8 playlists, track numbers from Deezer.
  It uses the same `.library.json` index as the original MediaFetch.
- **Queue**: downloads, conversions, encoding and tag edits in one place, with pause and history. Unfinished jobs are still there after a restart, paused.
- **Library**: downloaded folders, duplicates, syncing a playlist with its source. It never deletes files.
- **Tools**: converter, HandBrake encoder with profiles, music tags, file metadata with backup and undo, images (conversion, Discord version, ZIP),
  format inspector, CD export with an 80-minute check.
- **Log**: live output that can be saved to a file. Cookies are never written to it.

Ctrl+K searches pages, tools and links. A file or a link can be dropped anywhere in the window.

## Updating yt-dlp

**Settings → Components → Check.** It works in the packaged application too: the new version is downloaded from PyPI, its checksum is verified
and it is used immediately, without a restart. You can always go back to the bundled version.

## Android

<p align="center">
  <img src="assets/android-home.png" width="30%" alt="Android: a loaded video" />
  <img src="assets/android-settings.png" width="30%" alt="Android: settings" />
</p>

A separate native app (Kotlin, Compose) in [android](android/). Python, yt-dlp and FFmpeg are inside and yt-dlp updates itself.
It downloads video, audio and playlists, accepts links shared from other apps, edits metadata before the download, converts and edits tags.
Results go to `Downloads/MediaFetch`. The notification and its service exist only while something is being downloaded.

## Languages

English and Czech are complete. Slovak, German and Polish are prepared and wait for translators. The language follows the system and can be changed in
**Settings → General** without a restart. The desktop and the Android app share the same translations.

**You can help without knowing programming:** [CONTRIBUTING_TRANSLATIONS.md](CONTRIBUTING_TRANSLATIONS.md).

## Where the data is

| Started | Folder |
|---|---|
| from the source code | `.cache` in the project |
| packaged, Windows | `%APPDATA%\MediaFetch` |
| packaged, macOS | `~/Library/Application Support/MediaFetch` |
| packaged, Linux | `~/.local/share/MediaFetch` |

`MEDIAFETCH_HOME` sets another one. Settings and the library of the original version can be taken over in **Settings → General**.

> [!caution]
> **Security warning:** cookies give access to your account. A remembered copy is stored **unencrypted** in the data folder: whoever gets it is signed in as you.
> Using your main account with yt-dlp may also lead to its restriction. Consider a secondary one.

## Limitations

- DRM-protected content cannot be downloaded.
- Chrome and Edge encrypt cookies on Windows. Firefox or a `cookies.txt` file is more reliable.

## Development

```
python -m pip install -r requirements-dev.txt
python -m pytest tests
python localization/translations.py check
python packaging/build.py
```

The last command builds `dist/MediaFetch`, starts the finished program, tries a yt-dlp update in it and packs a ZIP. Build on the system you build for.
The Android app: `cd android`, then `./gradlew assembleDebug`. A signed `assembleRelease` needs the key, see `android/app/build.gradle.kts`.
Linux packages: `python packaging/build.py --no-archive`, then `sh packaging/linux/deb.sh`; the Flatpak manifest is next to it.
Pushing a tag such as `v2.1.0` builds, checks and publishes a release.

| Where | What |
|---|---|
| `mediafetch/core` | downloading, library, conversion, metadata, queue. Must not import Qt |
| `mediafetch/ui` | connects the core with the window |
| `mediafetch/qml` | the look: `kit` has shared controls, `pages` the pages |
| `localization` | translations, the tool for them and the glossary |
| `tests/shots.py` | screenshots of all pages; `--long` checks the layout with longer texts |

Tests that need the internet or HandBrake are turned on with `MEDIAFETCH_TEST_NET=1` and `MEDIAFETCH_TEST_TOOLS=<folders with the programs>`.

## AI-assisted development

> [!NOTE]
> **Vibe-coded. Human-conceived. Human-maintained.**

MediaFetch 2.0.0 and newer versions were developed with extensive use
of AI coding tools.

The original concept, core workflow and fundamental design principles
are human-made. They originate from the original MediaFetch, preserved
in the [`legacy` branch](https://github.com/michaljef/MediaFetch/tree/legacy).

The legacy application was developed primarily by its human author,
with GitHub Copilot assistance during the final v1.1.0 release.

The current version is a substantial evolution of that original project.
Its implementation, architecture and feature set have grown considerably
through AI-assisted development, but its foundations remain closely
inspired by the original application.

AI was used as a development tool, not as the origin of the project's idea.

## Licence

MediaFetch is free software under the [GNU General Public License v3.0](LICENSE).

## Disclaimer

MediaFetch is an independent tool built around [yt-dlp](https://github.com/yt-dlp/yt-dlp).
It is not affiliated with, endorsed by, or officially connected to YouTube, Google, or any other content platform.

**You are solely responsible for how you use this software.**

- Only download content that you own, have explicit permission to download, or are otherwise legally entitled to access and reproduce.
- Respect copyright, intellectual property rights and the Terms of Service of the platforms you use.
- Do not distribute copyrighted material without authorization.
- This software grants no rights to download, reproduce or redistribute third-party content.

The developer does not encourage or condone copyright infringement, unauthorized distribution or misuse.

This project is provided **"AS IS"**, without warranty of any kind. To the extent permitted by applicable law, the developer is not responsible for any misuse,
damages, claims or legal consequences arising from its use.

### Third-party components

Each has its own licence and terms: [yt-dlp](https://github.com/yt-dlp/yt-dlp), [FFmpeg](https://ffmpeg.org/legal.html), [HandBrake](https://github.com/HandBrake/HandBrake),
[Qt for Python](https://doc.qt.io/qtforpython-6/), [Mutagen](https://github.com/quodlibet/mutagen), [Pillow](https://github.com/python-pillow/Pillow),
[pikepdf](https://github.com/pikepdf/pikepdf), [ExifTool](https://exiftool.org/), [c2patool](https://github.com/contentauth/c2pa-rs), [Deno](https://github.com/denoland/deno), [Node.js](https://github.com/nodejs/node).

The Android app contains [youtubedl-android](https://github.com/JunkFood02/youtubedl-android) (GPL-3.0).

Screenshots show *Big Buck Bunny* (c) Blender Foundation, CC BY 3.0.
