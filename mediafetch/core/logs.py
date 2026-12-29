"""One log for everything: memory for the viewer, latest.log on disk. Secrets are masked."""
import re
import shutil
import threading
from collections import deque
from datetime import datetime

from . import paths

CATEGORIES = ("app", "downloader", "queue", "metadata", "ffmpeg", "handbrake", "deps")
_lock = threading.Lock()
_lines: deque = deque(maxlen=5000)
_serial = 0
_SECRET = re.compile(r"(?i)((?:cookie|authorization|password|passwd|sapisid|access_token|refresh_token|api_key|sig|signature)"
                     r"[\"']?\s*[=:]\s*[\"']?)([^\s\"'&;,]+)")


def mask(text: str) -> str:
    return _SECRET.sub(r"\1***", re.sub(r"(https?://)[^/\s@]+@", r"\1***@", str(text)))


def start():
    paths.ensure()
    paths.LATEST_LOG.write_text(f"Session started {datetime.now():%Y-%m-%d %H:%M:%S}\n", "utf-8")


def log(text, category="app", level="info"):
    global _serial
    text = mask(text).rstrip()
    if not text:
        return
    now = datetime.now()
    with _lock:
        _serial += 1
        _lines.append({"n": _serial, "time": f"{now:%H:%M:%S}", "cat": category, "level": level, "text": text})
        try:
            with open(paths.LATEST_LOG, "a", encoding="utf-8") as f:
                f.write(f"{now:%H:%M:%S} [{category}] {'ERROR ' if level == 'error' else ''}{text}\n")
        except OSError:
            pass


def since(serial: int) -> list[dict]:
    with _lock:
        return [x for x in _lines if x["n"] > serial]


def export():
    """Save Log: timestamped copy next to latest.log."""
    target = paths.DATA / f"log-{datetime.now():%Y%m%d-%H%M%S}.log"
    shutil.copyfile(paths.LATEST_LOG, target)
    return target
