"""Target folders and detection of already downloaded files (<base>/.library.json)."""
import io
import json
import os
import re
import shutil
import threading
import time
from pathlib import Path

from PIL import Image

from .. import proc, ytdlp
from ..deps import need
from ..util import safe, write_json
from . import AUDIO, VIDEO, metadata, playlists
from .lookup import Lookup
from .tags import probe

OUTTMPL = "%(mt_group)s/%(mt_folder|)s/%(mt_prefix|)s%(title).150s%(mt_suffix|)s [%(id)s].%(ext)s"
_shared: dict[str, tuple[dict, threading.RLock]] = {}
_shared_lock = threading.Lock()


def load_index(base) -> tuple[dict, threading.RLock]:
    """One index object per folder, so parallel jobs never overwrite each other's records."""
    path = Path(base) / ".library.json"
    key = os.path.normcase(os.path.abspath(path))
    with _shared_lock:
        if key in _shared and not path.exists() and _shared[key][0]["files"]:
            del _shared[key]  # the folder was removed meanwhile
        if key not in _shared:
            index = {}
            if path.exists():
                try:
                    index = json.loads(path.read_text("utf-8"))
                    if not isinstance(index, dict):
                        raise ValueError("not an object")
                except ValueError:  # never replace a damaged library silently
                    shutil.copyfile(path, path.with_name(f".library.broken-{int(time.time())}.json"))
                    index = {}
            index.setdefault("files", {})
            index.setdefault("playlists", {})
            _shared[key] = (index, threading.RLock())
        return _shared[key]


def healthy(path, is_audio, seconds, full):
    """Readable, right stream type, expected length and (full) decodable to the end."""
    try:
        length = float(probe(path).get("format", {}).get("duration", 0))
    except (ValueError, OSError):
        return False
    if length <= 0 or (seconds and abs(length - seconds) > max(3, seconds * 0.02)):
        return False
    if not full:
        return True
    maps = ["-map", "0:a:0"] if is_audio else ["-map", "0:v:0", "-map", "0:a?"]
    r = proc.run([need("ffmpeg"), "-v", "error", "-xerror", "-progress", "pipe:1", "-i", path, *maps, "-f", "null", "-"])
    if r.returncode or r.stderr:
        return False
    # A cut MP3 still announces its full length and decodes without an error.
    decoded = re.findall(r"out_time_us=(\d+)", r.stdout)
    return not decoded or length - int(decoded[-1]) / 1e6 <= max(3, length * 0.02)


def height(path):
    r = proc.run([need("ffprobe"), "-v", "error", "-select_streams", "v:0", "-show_entries",
                  "stream=height", "-of", "csv=p=0", path])
    m = re.match(r"\d+", r.stdout.strip())
    return int(m[0]) if m else 0


class Session:
    """One download run. cfg['layout'] is 'library' (audio library) or 'media' (general downloads)."""
    def __init__(self, base, cfg, ctx):
        self.base, self.cfg, self.ctx = Path(base), cfg, ctx
        self.log = ctx.log
        self.audio, self.library = cfg["mode"] == "Audio", cfg.get("layout") == "library"
        self.smart, self.force = self.library and cfg.get("smart", False), cfg.get("force", False)
        self.ydl, self.runs, self.covers = None, {}, {}
        self.lookup = Lookup(ctx.event, ctx.log) if self.library and self.audio and cfg.get("lookup") else None
        self.index, self.lock = load_index(self.base)
        self.disk = {}
        for path in self.base.rglob("*"):
            m = re.search(r"\[([\w-]{6,})\]$", path.stem)
            if m and path.suffix.lower() in AUDIO | VIDEO:
                self.disk.setdefault(m[1], []).append(path)

    def attach(self, ydl):
        self.ydl = ydl
        ydl.add_post_processor(step(self.prepare), when="after_filter")
        ydl.add_post_processor(step(self.finished), when="after_move")
        ydl.add_post_processor(step(self.cover), when="playlist")

    def fields(self, info):
        index, kind = info.get("playlist_index"), metadata.kind(info)
        title = re.sub(r"^Album - ", "", info.get("playlist_title") or "")
        album, source = metadata.album_of({**info, "playlist_title": title}, self.cfg.get("pl_as_album"))
        single = kind == "single"
        out = {"mt_album_source": source, "mt_suffix": "", "mt_folder": "",
               "mt_prefix": f"{index} - " if index else ""}
        if album:
            out["album"] = album
        if not self.library:
            out["mt_group"] = "individually" if single else "playlists"
            out["mt_folder"] = "" if single else safe(title) or "playlist"
            return out
        folder = safe(album if (self.smart or single) else title) or safe(title)
        if single and not self.cfg.get("singles_albums"):
            folder = ""
        out["mt_group"] = "albums-playlists" if folder else "individually"
        out["mt_folder"] = "" if folder.lower() == "_playlists" else folder
        if self.smart and kind != "album":
            out["mt_prefix"] = ""
        return out

    def target(self, info):
        return Path(self.ydl.prepare_filename({**info, **self.fields(info)})).parent

    def fits(self, path, record):
        """Does an existing file satisfy the requested type, format and quality?"""
        ext = path.suffix.lower()
        wanted = self.cfg["afmt" if self.audio else "vfmt"]
        if ext not in (AUDIO if self.audio else VIDEO) or (wanted != "best" and ext != f".{wanted}"):
            return False
        old = record.get("request", {})
        if self.audio:
            if wanted == "best" and old.get("afmt", "best") != "best":
                return False
            new, had = self.cfg["abr"], old.get("abr", "auto")
            return new == "auto" or had == "auto" or int(had) >= int(new)
        new, had = self.cfg["res"], old.get("res")
        if had:
            return had == "best" or (new != "best" and int(had) >= int(new))
        return new == "best" or height(path) >= int(new)

    def find(self, info):
        """A usable existing file, or None. Broken files are renamed, never deleted."""
        vid = info.get("id")
        records = self.index["files"].get(vid, [])
        paths = [self.base / r["path"] for r in records] + self.disk.get(vid, [])
        folder = None if self.smart else self.target(info).resolve()
        for path in dict.fromkeys(paths):
            if not path.is_file() or (folder and path.parent.resolve() != folder):
                continue
            record = next((r for r in records if self.base / r["path"] == path), {})
            if record.get("special"):  # a trimmed or hand-picked variant is not "the" file
                continue
            if record.get("size") != path.stat().st_size:
                if not healthy(path, path.suffix.lower() in AUDIO, info.get("duration"), True):
                    self.log(f"Damaged file kept as .broken: {path.name}")
                    os.replace(path, f"{path}.broken")
                    continue
            if self.fits(path, record):
                return path
        return None

    def skip_existing(self, info, *, incomplete=False):
        """yt-dlp match_filter."""
        if incomplete is True or self.force or self.cfg.get("special") or not info.get("id"):
            return None
        path = self.find(info)
        if not path:
            return None
        self.remember(info, path, None)
        return f"Already downloaded: {path.name}"

    def prepare(self, info):
        info.update(self.fields(info))
        folder, vid = self.target(info), info.get("id")
        same = [p for p in self.disk.get(vid, []) if p.is_file() and p.parent.resolve() == folder.resolve()]
        if same and not self.force:  # keep the older, working file
            tag = f"{self.cfg['afmt']}-{self.cfg['abr']}" if self.audio else f"{self.cfg['res']}p"
            suffix, n = f" ({tag})", 2
            while any(suffix in p.stem for p in same):
                suffix, n = f" ({tag} {n})", n + 1
            info["mt_suffix"] = suffix

    def finished(self, info):
        path = Path(info["filepath"])
        if not healthy(path, self.audio, None if self.cfg.get("special") else info.get("duration"), False):
            return self.log(f"Not added, file looks incomplete: {path.name}", level="error")
        if self.lookup:
            self.lookup.enrich(path)
        self.remember(info, path, {k: self.cfg[k] for k in ("afmt", "abr", "res")})

    def remember(self, info, path, request):
        """Store a usable file (request=None means it was already there)."""
        vid = info.get("id")
        relative = os.path.relpath(path, self.base).replace(os.sep, "/")
        with self.lock:
            records = self.index["files"].setdefault(vid, [])
            record = next((r for r in records if r["path"] == relative), None)
            if not record:
                record = {"path": relative}
                records.append(record)
            record["size"] = path.stat().st_size
            if request:
                record["request"] = request
                record["album_source"] = info.get("mt_album_source", "")
                if self.cfg.get("special"):
                    record["special"] = True
            if path not in self.disk.setdefault(vid, []):
                self.disk[vid].append(path)
            self.ctx.output(path)
            pid, position = info.get("playlist_id"), info.get("playlist_index")
            if self.smart and position and metadata.kind(info) == "playlist":
                run = self.runs.setdefault(pid, {"title": info.get("playlist_title"), "found": {},
                                                 "count": info.get("playlist_count") or 0,
                                                 "url": info.get("playlist_webpage_url") or self.cfg.get("url", "")})
                run["found"][str(position)] = {"id": vid, "path": relative, "label": metadata.label(info),
                                               "seconds": int(info.get("duration") or -1)}
            self.save()

    def save(self):
        with self.lock:
            write_json(self.base / ".library.json", self.index)

    def cover(self, info):
        """Fetch the playlist thumbnail while yt-dlp is still open."""
        thumbs = info.get("thumbnails") or []
        if self.library and self.audio and self.cfg["cover"] and thumbs and info.get("id"):
            try:
                self.covers[info["id"]] = (self.ydl.urlopen(thumbs[-1]["url"]).read(),
                                           re.sub(r"^Album - ", "", info.get("title") or ""))
            except Exception as e:
                self.log(f"Playlist cover not saved: {e}")

    def save_cover(self, data, target):
        try:
            with Image.open(io.BytesIO(data)) as image:
                image.convert("RGB").save(target, "JPEG", quality=90)
        except Exception as e:
            self.log(f"Playlist cover not saved: {e}")

    def write(self):
        """Create or update the M3U8 files, also after a cancelled run."""
        for pid, run in self.runs.items():
            complete = not self.cfg.get("items", "").strip() and 0 < run["count"] <= len(run["found"])
            with self.lock:
                data = playlists.update(self.index["playlists"], pid, run["title"], run["found"], complete, run["url"])
                self.save()
            target = playlists.write(self.base, data)
            if target:
                self.log(f"Playlist saved: {target}")
                if pid in self.covers:
                    self.save_cover(self.covers[pid][0], target.with_suffix(".jpg"))
        for pid, (data, title) in self.covers.items():
            folder = self.base / "albums-playlists" / safe(title)
            if pid not in self.runs and safe(title) and folder.is_dir():
                self.save_cover(data, folder / f"{safe(title)}.jpg")


def step(action):
    """A yt-dlp postprocessor calling action(info); built late because yt-dlp can be replaced at runtime."""
    class Step(ytdlp.module().postprocessor.PostProcessor):
        def run(self, info):
            action(info)
            return [], info
    return Step()
