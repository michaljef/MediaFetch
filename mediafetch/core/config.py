"""Settings (config.json). The original settings.json is imported once and never modified."""
import copy
import os
import shutil
import threading
from pathlib import Path

from . import paths
from .logs import log
from .text import translate
from .util import UserError, read_json, write_json

FILE = "config.json"
OUT = paths.default_output()
DEFAULTS = {
    "version": 2, "language": "auto", "theme": "dark", "accent": "orange",
    "audio_dir": str(OUT / "audio"), "video_dir": str(OUT / "video"), "tools_dir": str(OUT / "tools"),
    "max_downloads": 2, "max_encodes": 1, "rate_limit": "", "clipboard": True, "check_updates": True,
    "ytdlp_channel": "stable", "tool_dirs": [], "login": "none", "cookiefile": "",
    "media": {
        "mode": "video", "height": "best", "container": "mp4", "vcodec": "auto", "audio_lang": "default",
        "afmt": "best", "abr": "auto", "meta": True, "cover": True, "chapters": True, "sponsorblock": False,
        "subs": False, "sub_langs": "cs,en", "sub_auto": False, "sub_format": "srt", "sub_embed": True,
        "thumb": False, "thumb_format": "original", "description": False, "infojson": False, "comments": False,
        "template": "", "args": "", "encode_profile": "",
    },
    "audio": {
        "profile": "original", "afmt": "best", "abr": "auto", "playlist": True, "meta": True, "cover": True,
        "square": True, "pl_as_album": False, "smart": False, "singles_albums": False, "lookup": True,
    },
    "encode": {"profile": "h264"}, "convert": {"target": "mp3"}, "warnings": {},
}


class Config:
    def __init__(self):
        self.lock = threading.RLock()
        self.path = paths.DATA / FILE
        self.data = copy.deepcopy(DEFAULTS)
        stored = read_json(self.path, {})
        if stored:
            merge(self.data, stored)
        elif self.path.exists():  # unreadable: keep the evidence, start with defaults
            shutil.copyfile(self.path, self.path.with_suffix(".broken.json"))
            log("config.json is damaged, a copy was kept as config.broken.json", level="error")
        else:
            legacy = read_json(paths.DATA / "settings.json", {})
            if legacy:
                merge(self.data, migrate_legacy(legacy, paths.ROOT))
                log("Settings imported from the original MediaFetch (settings.json was left untouched)")
                self.save()
        if not self.data["cookiefile"] and paths.COOKIES.is_file():
            self.data["cookiefile"] = str(paths.COOKIES)

    def __getitem__(self, key):
        return self.data[key]

    def set(self, key, value):
        """'media.height' addresses a nested value. The type of the default is kept."""
        with self.lock:
            node, *rest = key.split(".")
            target, name = (self.data[node], rest[0]) if rest else (self.data, node)
            if name not in target:
                raise KeyError(key)
            old = target[name]
            if isinstance(old, bool):
                value = bool(value)
            elif isinstance(old, int):
                value = max(1, min(int(value), 16))
            target[name] = value
            self.save()

    def save(self):
        with self.lock:
            write_json(self.path, self.data)

    def auth(self) -> dict:
        return {"login": self["login"], "cookiefile": self["cookiefile"]}

    def remember_cookies(self, source: str, on: bool):
        """Optional unencrypted copy in the data folder, as in the original application."""
        if not on:
            paths.COOKIES.unlink(missing_ok=True)
            if self["cookiefile"] == str(paths.COOKIES):
                self.set("cookiefile", "")
            return
        if not Path(source).is_file():
            raise UserError(translate("Settings", "First choose an existing cookies.txt file."))
        paths.ensure()
        if Path(source).resolve() != paths.COOKIES.resolve():
            shutil.copyfile(source, paths.COOKIES)
        os.chmod(paths.COOKIES, 0o600)
        self.set("cookiefile", str(paths.COOKIES))

    def import_legacy(self, folder: str) -> str:
        """Take settings and folders from another copy of the original MediaFetch."""
        root = Path(folder)
        old = read_json(root / ".cache" / "settings.json", {})
        if not old and not (root / "output").is_dir():
            raise UserError(translate("Settings", "The folder does not contain the original MediaFetch (no .cache/settings.json or output)."))
        with self.lock:
            merge(self.data, migrate_legacy(old, root))
            self.save()
        return self["audio_dir"]


def merge(base: dict, new: dict):
    for k, v in new.items():
        if isinstance(v, dict) and isinstance(base.get(k), dict):
            merge(base[k], v)
        elif k not in base or isinstance(v, type(base[k])):
            base[k] = v


def migrate_legacy(old: dict, root: Path) -> dict:
    out = Path(old.get("output") or root / "output")
    d = old.get("download", {})
    audio = {k: d[k] for k in ("afmt", "abr", "playlist", "meta", "cover", "square", "pl_as_album", "smart",
                               "singles_albums", "lookup") if k in d}
    if audio.get("afmt", "best") != "best" or audio.get("abr", "auto") != "auto":
        audio["profile"] = "custom"
    media = {new: d[k] for k, new in (("res", "height"), ("vfmt", "container")) if k in d}
    return {"audio_dir": old.get("audio_dir") or str(out / "audio"), "video_dir": old.get("video_dir") or str(out / "video"),
            "login": old.get("login", "none"), "audio": audio, "media": media, "warnings": old.get("warnings", {})}
