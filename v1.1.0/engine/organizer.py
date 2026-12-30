"""Target folders and detection of already downloaded files (output/downloaded/.library.json)."""
import io, json, os, re, subprocess
from pathlib import Path

from PIL import Image
from yt_dlp.postprocessor.common import PostProcessor

import lookup, metadata, playlists
from extras import NOWIN, probe, safe

AUDIO = {".mp3", ".m4a", ".flac", ".opus", ".ogg", ".wav"}
VIDEO = {".mp4", ".mkv", ".webm"}
OUTTMPL = "%(mt_group)s/%(mt_folder|)s/%(mt_prefix|)s%(title).150s%(mt_suffix|)s [%(id)s].%(ext)s"


def healthy(path, is_audio, seconds, full):
    """Readable, right stream type, expected length and (full) decodable to the end."""
    try:
        data = probe(path)
        length = float(data.get("format", {}).get("duration", 0))
    except (ValueError, OSError):
        return False
    if length <= 0 or (seconds and abs(length - seconds) > max(3, seconds * 0.02)):
        return False
    if not full:
        return True
    maps = ["-map", "0:a:0"] if is_audio else ["-map", "0:v:0", "-map", "0:a?"]
    r = subprocess.run(["ffmpeg", "-v", "error", "-xerror", "-i", str(path), *maps, "-f", "null", "-"],
                       capture_output=True, creationflags=NOWIN)
    return r.returncode == 0 and not r.stderr


def height(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=height", "-of", "csv=p=0", str(path)],
                       capture_output=True, text=True, creationflags=NOWIN)
    return int(r.stdout.strip() or 0)


class Session:
    """One download run."""
    def __init__(self, base, cfg, on_file, log, write_tags=None):
        self.base, self.cfg, self.on_file, self.log = Path(base), cfg, on_file, log
        self.audio = cfg["mode"] == "Audio"
        self.smart, self.force = cfg.get("smart", False), cfg.get("force", False)
        self.ydl, self.runs, self.covers = None, {}, {}
        self.write_tags = write_tags
        self.index_path = self.base / ".library.json"
        try:
            self.index = json.loads(self.index_path.read_text("utf-8"))
        except (OSError, ValueError):
            self.index = {}
        self.index.setdefault("files", {})
        self.index.setdefault("playlists", {})
        self.disk = {}
        for path in self.base.rglob("*"):
            m = re.search(r"\[([\w-]{6,})\]$", path.stem)
            if m and path.suffix.lower() in AUDIO | VIDEO:
                self.disk.setdefault(m[1], []).append(path)

    def attach(self, ydl):
        self.ydl = ydl
        ydl.add_post_processor(Step(self.prepare), when="after_filter")
        ydl.add_post_processor(Step(self.finished), when="after_move")
        ydl.add_post_processor(Step(self.cover), when="playlist")

    def fields(self, info):
        index, kind = info.get("playlist_index"), metadata.kind(info)
        title = re.sub(r"^Album - ", "", info.get("playlist_title") or "")
        album, source = metadata.album_of({**info, "playlist_title": title}, self.cfg["pl_as_album"])
        single = kind == "single"
        out = {"mt_album_source": source, "mt_suffix": "", "mt_folder": "",
               "mt_prefix": f"{index} - " if index else ""}
        if album:
            out["album"] = album
        if not self.audio:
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
        if incomplete is True or self.force or not info.get("id"):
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
        if not healthy(path, self.audio, info.get("duration"), False):
            return self.log(f"Not added, file looks incomplete: {path.name}")
        if self.audio and self.cfg.get("lookup") and self.write_tags:
            lookup.enrich(path, self.write_tags, self.log)
        self.remember(info, path, {k: self.cfg[k] for k in ("afmt", "abr", "res")})

    def remember(self, info, path, request):
        """Store a usable file (request=None means it was already there)."""
        vid = info.get("id")
        relative = os.path.relpath(path, self.base).replace(os.sep, "/")
        records = self.index["files"].setdefault(vid, [])
        record = next((r for r in records if r["path"] == relative), None)
        if not record:
            record = {"path": relative}
            records.append(record)
        record["size"] = path.stat().st_size
        if request:
            record["request"] = request
            record["album_source"] = info.get("mt_album_source", "")
        if path not in self.disk.setdefault(vid, []):
            self.disk[vid].append(path)
        self.on_file(path)
        pid, position = info.get("playlist_id"), info.get("playlist_index")
        if self.smart and position and metadata.kind(info) == "playlist":
            run = self.runs.setdefault(pid, {"title": info.get("playlist_title"), "found": {},
                                             "count": info.get("playlist_count") or 0})
            run["found"][str(position)] = {"id": vid, "path": relative, "label": metadata.label(info),
                                           "seconds": int(info.get("duration") or -1)}
        self.save()

    def save(self):
        self.base.mkdir(parents=True, exist_ok=True)
        temp = self.index_path.with_suffix(".tmp")
        temp.write_text(json.dumps(self.index, indent=1), "utf-8")
        os.replace(temp, self.index_path)

    def cover(self, info):
        """Fetch the playlist thumbnail while yt-dlp is still open."""
        thumbs = info.get("thumbnails") or []
        if self.audio and self.cfg["cover"] and thumbs and info.get("id"):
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
            complete = not self.cfg["items"].strip() and 0 < run["count"] <= len(run["found"])
            data = playlists.update(self.index["playlists"], pid, run["title"], run["found"], complete)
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


class Step(PostProcessor):
    def __init__(self, action):
        super().__init__()
        self.action = action

    def run(self, info):
        self.action(info)
        return [], info
