#!/bin/sh
# Linux (apt, dnf, pacman, zypper, apk) and macOS (Homebrew)
cd "$(dirname "$0")" || exit 1
have() { command -v "$1" >/dev/null 2>&1; }
SUDO=""; [ "$(id -u)" -ne 0 ] && SUDO="sudo"
ok() { have ffmpeg && have ffprobe && python3 -c 'import tkinter, venv, ensurepip' 2>/dev/null; }

if ! ok; then
  if [ "$(uname)" = "Darwin" ]; then
    have brew || { echo "Install Homebrew first: https://brew.sh"; exit 1; }
    brew install python python-tk ffmpeg deno
  elif have apt-get; then $SUDO apt-get update && $SUDO apt-get install -y python3 python3-tk python3-venv ffmpeg
  elif have dnf; then $SUDO dnf install -y python3 python3-tkinter && { have ffmpeg || $SUDO dnf install -y ffmpeg-free; }
  elif have pacman; then $SUDO pacman -S --needed --noconfirm python tk ffmpeg
  elif have zypper; then $SUDO zypper install -y python3 python3-tk ffmpeg
  elif have apk; then $SUDO apk add python3 py3-tkinter py3-pip ffmpeg
  else echo "Unsupported system"; exit 1
  fi
  ok || { echo "Dependencies are still missing."; exit 1; }
fi
have deno || have node || echo "WARNING: install Deno (or a recent Node.js), YouTube downloads may fail."

PY=engine/.venv/bin/python
[ -x "$PY" ] || python3 -m venv engine/.venv || exit 1
if [ "$1" = "update" ] || ! "$PY" -c 'import yt_dlp, yt_dlp_ejs, mutagen, PIL' 2>/dev/null; then
  "$PY" -m pip install -U -r engine/requirements.txt || exit 1
fi
exec "$PY" engine/main.py
