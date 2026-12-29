"""Analysis and starting of downloads (media and the music library), playlist synchronization."""
import re
from pathlib import Path

from PySide6.QtCore import Property, Signal, Slot

from ..core import extractor, library
from ..core.audio import playlists
from ..core.text import Size, translate
from ..core.util import UserError, clock
from .base import Controller, plain
from .i18n import localized, tr

URL = re.compile(r"(?:https?://|www\.)\S+|(?:youtu\.be|youtube\.com|soundcloud\.com|vimeo\.com|twitch\.tv|tiktok\.com|x\.com)/\S+", re.I)


def urls_in(text) -> list[str]:
    found = [u.rstrip(",;") for u in URL.findall(text or "")]
    return list(dict.fromkeys(u if u.lower().startswith("http") else "https://" + u for u in found))


def is_playlist(url) -> bool:
    return bool(re.search(r"[?&]list=|/playlists?/|/sets/|/album/", url))


class Analyzer(Controller):
    """One analysed link; the home page and the music page have their own."""
    changed = Signal()

    def __init__(self, app, kind):
        super().__init__(app)
        self.kind, self._info, self._busy, self._error, self._serial = kind, {}, False, "", 0

    info = Property("QVariantMap", lambda self: localized(self._info), notify=changed)
    busy = Property(bool, lambda self: self._busy, notify=changed)
    problem = Property(str, lambda self: tr(self._error), notify=changed)

    def _set(self, busy=False, info=None, error=""):
        self._busy, self._info, self._error = busy, info or {}, error
        self.changed.emit()

    @Slot()
    def clear(self):
        self._serial += 1
        self._set()

    @Slot(str, bool)
    def analyze(self, text, playlist):
        """A link, or anything else as a YouTube search."""
        text = text.strip()
        if not text:
            return
        found = urls_in(text)
        search = not found
        target = found[0] if found else f"ytsearch15:{text}"
        self._serial += 1
        serial = self._serial
        self._set(busy=True)

        def done(info):
            if serial != self._serial:
                return
            if search:
                info.update(kind="search", title=text, platform="YouTube")
            info["length"] = clock(info["duration"]) if info["duration"] else ""
            for e in info.get("entries", []):
                e["length"] = clock(e["duration"]) if e["duration"] else ""
            for f in info.get("formats", []):
                f["sizeText"] = Size(f["size"]) if f["size"] else ""
            for c in info.get("chapters", []):
                c["time"] = clock(c["start"])
            info["hasList"] = is_playlist(target)
            self._set(info=info)

        def failed(text):
            if serial == self._serial:
                self._set(error=text)
        self.background(lambda: extractor.analyze(target, playlist or search, self.app.config.auth()), done, failed)

    @Slot("QVariant")
    def start(self, options):
        """Queue what is analysed. options: job values, 'ids' = chosen playlist rows (indexes)."""
        spec, info = dict(plain(options)), self._info
        rows = [int(n) for n in spec.pop("rows", None) or []]
        if not info:
            return
        if info["kind"] == "search":
            for e in info["entries"]:
                if e["index"] in rows:
                    own = {k: v for k, v in spec.get("overrides", {}).items() if k in ("*", e["id"])}
                    self._add(e["url"], e["title"], {**spec, "playlist": False, "overrides": own}, platform="YouTube")
            return
        spec["playlist"] = info["kind"] == "playlist"
        if spec["playlist"] and len(rows) < len(info["entries"]):
            spec["items"] = ranges(rows)
        title = spec.get("overrides", {}).get("*", {}).get("title") if info["kind"] == "single" else ""
        self._add(info["url"], title or info["title"], spec, thumb=info["thumb"], platform=info["platform"])

    @Slot(str, "QVariant", result=int)
    def addMany(self, text, options):
        """Links straight to the queue, without an analysis."""
        links, spec = urls_in(text), dict(plain(options))
        for url in links:
            whole = spec.get("playlist", False) if self.kind == "audio" else "list=" in url and "v=" not in url or "/sets/" in url
            self._add(url, url, {**spec, "playlist": whole})
        if not links:
            self.app.toast.emit(tr(translate("Downloader", "Paste a link that starts with http.")), "error")
        return len(links)

    def _add(self, url, title, spec, **values):
        self.app.queue.add(self.kind, title, {**spec, "url": url}, **values)

    @Slot(str, result=int)
    def count(self, text):
        return len(urls_in(text))


def ranges(rows) -> str:
    """[1, 2, 3, 7] -> '1-3,7'"""
    out = []
    for n in sorted(rows):
        if out and out[-1][1] == n - 1:
            out[-1][1] = n
        else:
            out.append([n, n])
    return ",".join(str(a) if a == b else f"{a}-{b}" for a, b in out)


class Sync(Controller):
    """Stored playlists against their source."""
    changed = Signal()

    def __init__(self, app):
        super().__init__(app)
        self._result_, self._busy = {}, ""

    result = Property("QVariantMap", lambda self: self._result_, notify=changed)
    busy = Property(str, lambda self: self._busy, notify=changed)

    @Slot(str)
    def check(self, m3u8):
        self._busy, self._result_ = m3u8, {}
        self.changed.emit()

        def work():
            state = library.playlist_state(self.app.config["audio_dir"], m3u8)
            if not state:
                raise UserError(translate("Library", "MediaFetch did not create this playlist, or its index is missing."))
            pid, data = state
            url = library.playlist_url(pid, data)
            if not url:
                raise UserError(translate("Library", "The source of the playlist is not known."))
            online = extractor.flat(url, self.app.config.auth())
            result = playlists.compare(data["entries"], online)
            return {**result, "url": url, "file": m3u8, "title": Path(m3u8).stem, "online": len(online)}

        def done(value):
            self._busy, self._result_ = "", value
            self.changed.emit()

        def failed(text):
            done({})
            self.error(text)
        self.background(work, done, failed)

    @Slot()
    def download(self):
        r = self._result_
        if r.get("new"):
            self.app.queue.add("audio", r["title"], {"url": r["url"], "playlist": True, "items": ranges([o["index"] for o in r["new"]])})
            self._result_ = {}
            self.changed.emit()

    @Slot()
    def clear(self):
        self._result_ = {}
        self.changed.emit()
