"""Small helpers shared by the whole engine."""
import json
import os
import re
import tempfile
from pathlib import Path

from .text import translate


class UserError(Exception):
    """An expected problem; the message is meant for the user."""


def safe(name: str) -> str:
    """File name valid on Windows, Linux and macOS."""
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name or "").strip(" .")[:120].rstrip(" .")
    if re.fullmatch(r"(con|prn|aux|nul|com\d|lpt\d)(\..*)?", name, re.I):
        name = "_" + name
    return name


def clock(seconds) -> str:
    seconds = int(seconds or 0)
    h, rest = divmod(seconds, 3600)
    return f"{h}:{rest // 60:02d}:{rest % 60:02d}" if h else f"{rest // 60}:{rest % 60:02d}"


def parse_time(text) -> float | None:
    """'90', '1:30' or '1:02:03.5' -> seconds, '' -> None."""
    text = str(text or "").strip().replace(",", ".")
    if not text:
        return None
    if not re.fullmatch(r"(\d+:){0,2}\d+(\.\d+)?", text):
        raise UserError(translate("Common", "Invalid time: {time}").put(time=text))
    total = 0.0
    for part in text.split(":"):
        total = total * 60 + float(part)
    return total


def parse_rate(text) -> int | None:
    """'2M', '500K' or '1.5 MB' -> bytes per second."""
    m = re.fullmatch(r"\s*(\d+(?:[.,]\d+)?)\s*([kmg]?)(?:i?b)?(?:/s)?\s*", str(text or ""), re.I)
    if not m:
        return None
    return int(float(m[1].replace(",", ".")) * {"": 1, "k": 1024, "m": 1024**2, "g": 1024**3}[m[2].lower()]) or None


def read_json(path, default):
    try:
        data = json.loads(Path(path).read_text("utf-8"))
        return data if isinstance(data, type(default)) else default
    except (OSError, ValueError):
        return default


def write_json(path, data):
    """Atomic, so a crash never leaves half a file behind."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=path.name, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def unique(path) -> Path:
    """First free name: 'a.mp3', 'a (2).mp3', ..."""
    path = Path(path)
    dest, n = path, 2
    while dest.exists():
        dest, n = path.with_name(f"{path.stem} ({n}){path.suffix}"), n + 1
    return dest


def expand(paths, extensions, recursive=True) -> list[Path]:
    """Files as given, folders turned into the supported files inside."""
    out = []
    for p in map(Path, paths):
        if p.is_dir():
            found = p.rglob("*") if recursive else p.glob("*")
            out += sorted((f for f in found if f.suffix.lower() in extensions and f.is_file()),
                          key=lambda f: [int(s) if s.isdigit() else s for s in re.split(r"(\d+)", str(f).lower())])
        elif p.is_file() and p.suffix.lower() in extensions:
            out.append(p)
    return list(dict.fromkeys(out))
