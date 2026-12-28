\# Media Tool



A desktop app (Python, tkinter, yt-dlp, ffmpeg) with three tabs: \*\*Download\*\* from YouTube and YouTube Music, edit \*\*Metadata \& covers\*\*, and \*\*CD export\*\*.



!\[Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python\&logoColor=white)

!\[Platform](https://img.shields.io/badge/platform-Windows%20%7C%20Linux%20%7C%20macOS-lightgrey)



> \[!IMPORTANT]

> Only download content you own or are otherwise allowed to download. See the \[Disclaimer](#disclaimer).



\*\*Contents:\*\* \[Quick start](#quick-start) · \[Folders](#folders) · \[Download](#download) · \[Metadata \& covers](#metadata--covers) · \[CD export](#cd-export) · \[Troubleshooting](#troubleshooting) · \[Disclaimer](#disclaimer)



\## Quick start



| System | Command |

|---|---|

| Windows | double-click `launch.bat` |

| Linux / macOS | `chmod +x launch.sh \&\& ./launch.sh` |



The launcher checks for dependencies, installs missing ones and starts the app. To update the libraries (try this first when downloads stop working), run it with `update`, for example `launch.bat update`.



\*\*Requirements:\*\* Python 3.10+ with tkinter, FFmpeg (with ffprobe), Deno or a recent Node.js, and the packages in `engine/requirements.txt`. Windows installation uses `winget`, macOS uses Homebrew, Linux uses apt, dnf, pacman, zypper or apk.



\## Folders



```

engine/            main.py, extras.py, requirements.txt

output/

&#x20; downloaded/      <playlist or album>/ or individually/

&#x20; edited/          <album>/ or individually/

&#x20; cd-export/       <album> or mix/ (disc-1, disc-2 ... when split)

.cache/            settings and optional cookies

```



The output folder can be changed at the top of the window.



\## Download



1\. Paste one or more links, one per line (video, playlist, album, YT Music).

2\. Choose \*\*Audio\*\* or \*\*Video\*\* and the format or resolution.

3\. Set the options (metadata, cover, playlist items such as `1-5,8`).

4\. Click \*\*Download\*\*. The last used settings are remembered.



The `best` audio format avoids unnecessary re-encoding. A higher bitrate setting cannot improve the source.



\### Login and cookies



Login is optional. Pick a browser, or `cookies.txt` and select the file. The \*\*\[?]\*\* icon explains how to export it, and \*\*Verify cookies\*\* tests the login. Higher Premium quality requires a YouTube Premium account. Firefox is usually the most reliable browser source, as Chrome and Edge on Windows often block cookie reading.



> \[!WARNING]

> Cookies give access to your account. "Remember cookies" stores an \*\*unencrypted\*\* copy in `.cache/`. Never share or commit it. Using an account with yt-dlp can get it restricted, so consider a secondary one.



\## Metadata \& covers



\- Add files or folders (mp3, m4a, flac, opus, ogg, wav). Tracks are sorted by album and track number when available.

\- Form values apply to all selected tracks, or to all tracks if none is selected. Empty fields stay unchanged.

\- Double-click a track to override its values (marked `\*`).

\- \*\*Album mode\*\* keeps the shared fields when you click a track.

\- Covers are converted to a square JPEG (crop or pad). WAV files get no cover.

\- \*\*Convert all to\*\* changes the format of everything you save.

\- Originals are never modified. Results go to `output/edited/`, and an earlier result with the same name is overwritten.



\## CD export



Double-click a folder in the library (★ = current session) or add your own files and folders. Export produces 44.1 kHz / 16-bit stereo:



\- \*\*FLAC\*\* (default) keeps tags and cover.

\- \*\*WAV\*\* has limited tags and no cover.



The app warns about missing metadata, duplicate track numbers and playlists longer than 80 minutes (which can be split into discs). Warnings can be turned off and restored with \*\*Reset warnings\*\*. The app prepares files only; burn them with your usual software.



\## Troubleshooting



<details>

<summary>YouTube downloads fail</summary>



Run the launcher with `update` and check that Deno or Node.js is installed.

</details>



<details>

<summary>Windows Explorer still shows the old cover</summary>



Check the file in VLC, then clear thumbnails with Disk Cleanup. Explorer usually shows no cover for opus/ogg.

</details>



<details>

<summary>Something else</summary>



Read the log at the bottom of the window.

</details>



\## Disclaimer



This is an independent media downloading and management tool built around \[yt-dlp](https://github.com/yt-dlp/yt-dlp). It is not affiliated with, endorsed by, or officially connected to YouTube, Google, or any other content platform.



\*\*You are solely responsible for how you use this software.\*\*



\- Only download content that you own, have explicit permission to download, or are otherwise legally entitled to access and reproduce.

\- Respect copyright, intellectual property rights and the Terms of Service of the platforms you use.

\- Do not distribute copyrighted material without authorization.

\- This software grants no rights to download, reproduce or redistribute third-party content.



The developer does not encourage or condone copyright infringement, unauthorized distribution or misuse.



This project is provided \*\*"AS IS"\*\*, without warranty of any kind. To the extent permitted by applicable law, the developer is not responsible for any misuse, damages, claims or legal consequences arising from its use.



\## Third-party components



This project relies on external software, which remains subject to its own licenses and terms:



\- \[yt-dlp](https://github.com/yt-dlp/yt-dlp)

\- \[FFmpeg](https://ffmpeg.org/legal.html)

\- \[Mutagen](https://github.com/quodlibet/mutagen)

\- \[Pillow](https://github.com/python-pillow/Pillow)

\- \[Deno](https://github.com/denoland/deno) / \[Node.js](https://github.com/nodejs/node)

