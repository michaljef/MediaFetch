"""Browsing of what is already on the disk."""
import re
from pathlib import Path

from .audio import AUDIO, VIDEO, playlists
from .audio.organizer import load_index
from .util import expand


def folders(audio_dir, media_dir) -> list[dict]:
    """Every folder with media, newest first. Audio and video stay separated."""
    out = []
    for base, kind, ext in ((Path(audio_dir), "audio", AUDIO), (Path(media_dir), "video", AUDIO | VIDEO)):
        groups = {}
        roots = [base / n for n in ("downloaded", "edited")] if kind == "audio" else [base]
        for root in roots:
            for p in root.rglob("*") if root.is_dir() else ():
                if p.suffix.lower() in ext and p.is_file():
                    groups.setdefault(p.parent, []).append(p)
        for folder, files in groups.items():
            stats = [f.stat() for f in files]
            covers = [c for c in folder.glob("*.jpg")]
            out.append({"path": str(folder), "name": folder.name, "group": folder.parent.name, "kind": kind,
                        "count": len(files), "size": sum(s.st_size for s in stats), "time": max(s.st_mtime for s in stats),
                        "cover": str(covers[0]) if covers else ""})
    for f in (Path(audio_dir) / "downloaded" / "albums-playlists" / "_Playlists").glob("*.m3u8"):
        out.append({"path": str(f), "name": re.sub(r" \[[^\]]*\]$", "", f.stem), "group": "M3U8", "kind": "playlist",
                    "count": len(playlists.read_m3u8(f)), "size": 0, "time": f.stat().st_mtime,
                    "cover": str(f.with_suffix(".jpg")) if f.with_suffix(".jpg").is_file() else ""})
    return sorted(out, key=lambda x: -x["time"])


def files(path) -> list[str]:
    if str(path).lower().endswith(".m3u8"):
        return [str(p) for p in playlists.read_m3u8(path)]
    return [str(p) for p in expand([path], AUDIO | VIDEO, recursive=False)]


def duplicates(base) -> list[dict]:
    """The same video ID stored more than once."""
    found = {}
    for p in Path(base).rglob("*"):
        m = re.search(r"\[([\w-]{6,})\]$", p.stem)
        if m and p.suffix.lower() in AUDIO | VIDEO and p.is_file():
            found.setdefault(m[1], []).append(p)
    return [{"id": k, "files": [{"path": str(p), "size": p.stat().st_size} for p in v]} for k, v in found.items() if len(v) > 1]


def playlist_state(audio_dir, m3u8) -> tuple[str, dict] | None:
    """(playlist id, stored data) for an M3U8 file made by MediaFetch."""
    index, _ = load_index(Path(audio_dir) / "downloaded")
    return next(((pid, d) for pid, d in index["playlists"].items() if d.get("file") == Path(m3u8).name), None)


def playlist_url(pid, data) -> str:
    if data.get("url"):
        return data["url"]
    return f"https://www.youtube.com/playlist?list={pid}" if re.match(r"(PL|OLAK|RD|UU|LL|FL)", pid) else ""
