"""Controllers of the pages in Tools and of the library."""
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PySide6.QtCore import Property, QObject, Signal, Slot

from ..core import convert, deps, filemeta, handbrake, images, library
from ..core.audio import AUDIO, cdexport, lookup, tags
from ..core.text import Size, join, translate
from ..core.util import UserError, clock
from .base import Controller, plain
from .files import FileList, local, paths_of
from .i18n import localized, tr


def song(path) -> dict:
    t = tags.read_tags(path)
    seconds = t["_seconds"]
    shown = {k: str(t.get(k) or "") for k in tags.FIELDS}
    return {"tags": {**shown, "_seconds": seconds}, "length": clock(seconds), "info": " – ".join(filter(None, (shown["artist"], shown["album"]))),
            "size": Size(Path(path).stat().st_size), "origin": lookup.origin(path)}


def named(files):
    return Path(files[0]).name if len(files) == 1 else translate("Common", "%n file(s)", "", len(files))


class Library(Controller):
    changed = Signal()

    def __init__(self, app):
        super().__init__(app)
        self._folders, self._files, self._open, self._twice, self._busy = [], [], {}, None, False

    folders = Property("QVariantList", lambda self: localized(self._folders), notify=changed)
    files = Property("QVariantList", lambda self: localized(self._files), notify=changed)
    folder = Property("QVariantMap", lambda self: localized(self._open), notify=changed)
    busy = Property(bool, lambda self: self._busy, notify=changed)
    duplicates = Property("QVariantList", lambda self: localized(self._twice or []), notify=changed)
    searched = Property(bool, lambda self: self._twice is not None, notify=changed)

    def _load(self, work, done):
        self._busy = True
        self.changed.emit()

        def finish(value):
            self._busy = False
            done(value)
            self.changed.emit()

        def failed(text):
            finish([])
            self.error(text)
        self.background(work, finish, failed)

    @Slot()
    def refresh(self):
        c = self.app.config

        def work():
            return [{**f, "sizeText": Size(f["size"]) if f["size"] else "",
                     "cover": f"image://cover/{f['cover']}" if f["cover"] else f"image://cover/{next(iter(library.files(f['path'])), '')}"}
                    for f in library.folders(c["audio_dir"], c["video_dir"])]
        self._load(work, lambda v: setattr(self, "_folders", v))
        if self._open:
            self.open(self._open)

    @Slot("QVariant")
    def open(self, folder):
        self._open, self._files = dict(plain(folder)), []

        def read(path):
            try:
                return {"path": path, "name": Path(path).name, **song(path)}
            except Exception:
                return {"path": path, "name": Path(path).name, "tags": {}, "length": "", "info": "", "size": "", "origin": ""}

        def work():
            with ThreadPoolExecutor(6) as pool:
                return list(pool.map(read, library.files(self._open["path"])))
        self._load(work, lambda v: setattr(self, "_files", v))

    @Slot()
    def close(self):
        self._open, self._files = {}, []
        self.changed.emit()

    @Slot()
    def findDuplicates(self):
        c = self.app.config

        def work():
            found = library.duplicates(c["audio_dir"]) + library.duplicates(c["video_dir"])
            return [{"id": d["id"], "files": [{**f, "sizeText": Size(f["size"])} for f in d["files"]]} for d in found]
        self._load(work, lambda v: setattr(self, "_twice", v))

    @Slot()
    def closeDuplicates(self):
        self._twice = None
        self.changed.emit()


class Convert(Controller):
    def __init__(self, app):
        super().__init__(app)
        self._files = FileList(app, convert.ALL_IN, lambda p: {"info": convert.describe(p), "type": self.kind(p)})

    files = Property(QObject, lambda self: self._files, constant=True)
    targets = Property("QVariantMap", lambda self: {
        "video": [*convert.VIDEO_OUT, "gif"], "audio": list(convert.AUDIO_OUT), "image": sorted(convert.IMAGE_OUT)}, constant=True)

    @staticmethod
    def kind(path):
        e = Path(path).suffix.lower()
        return "video" if e in convert.VIDEO_IN else "audio" if e in convert.AUDIO_IN else "image"

    @Slot("QVariant")
    def start(self, options):
        o = dict(plain(options))
        files = self._files.paths
        if o["target"] in convert.VIDEO_OUT and any(self.kind(p) != "video" for p in files):
            return self.error(translate("Converter", "Only video can be converted to video."))
        if o["target"] in convert.AUDIO_OUT and any(self.kind(p) == "image" for p in files):
            return self.error(translate("Converter", "An image cannot be converted to audio."))
        if o["target"] in convert.IMAGE_OUT and any(self.kind(p) == "audio" for p in files):
            return self.error(translate("Converter", "Audio cannot be converted to an image."))
        title = named(files)
        self.app.queue.add("convert", join(" → ", [title, o["target"].upper()]), {**o, "files": files}, dest=o.get("dest") or str(Path(files[0]).parent))
        self._files.clear()


class Encode(Controller):
    changed = Signal()

    def __init__(self, app):
        super().__init__(app)
        self._files = FileList(app, convert.VIDEO_IN, lambda p: {"info": convert.describe(p)})
        self._caps, self._speeds = {}, {}

    files = Property(QObject, lambda self: self._files, constant=True)
    ready = Property(bool, lambda self: bool(deps.find("HandBrakeCLI")), notify=changed)
    caps = Property("QVariantMap", lambda self: self._caps, notify=changed)
    speeds = Property("QVariantMap", lambda self: self._speeds, notify=changed)
    profiles = Property("QVariantList", lambda self: localized(handbrake.profiles()), notify=changed)

    @Slot()
    def load(self):
        """Ask HandBrake what it can do on this computer."""
        self.changed.emit()
        if self.ready and not self._caps:
            def done(caps):
                self._caps = caps
                self.changed.emit()
            self.background(lambda: {"encoders": handbrake.encoders(), "audio": handbrake.audio_encoders(), "presets": handbrake.presets()}, done)

    @Slot(str)
    def loadSpeeds(self, encoder):
        if self.ready and encoder not in self._speeds:
            def done(names):
                self._speeds = {**self._speeds, encoder: names}
                self.changed.emit()
            self.background(lambda: list(handbrake.speeds(encoder)), done)

    def _guard(self, work, message=""):
        try:
            value = work()
        except (UserError, OSError) as e:
            self.error(e)
            return ""
        self.changed.emit()
        if message:
            self.info(message)
        return value or ""

    @Slot(str, "QVariant", result=str)
    def saveProfile(self, name, settings):
        return self._guard(lambda: handbrake.save_profile(name, plain(settings)), translate("Encoder", "Profile saved"))

    @Slot(str)
    def deleteProfile(self, key):
        self._guard(lambda: handbrake.delete_profile(key))

    @Slot("QVariant", result=str)
    def importProfile(self, url):
        return self._guard(lambda: handbrake.import_profile(paths_of(url)[0]), translate("Encoder", "Profile loaded"))

    @Slot(str, "QVariant")
    def exportProfile(self, key, url):
        self._guard(lambda: handbrake.export_profile(key, paths_of(url)[0]), translate("Encoder", "Profile saved"))

    @Slot("QVariant")
    def start(self, options):
        o = dict(plain(options))
        overrides = {p: o["settings"] for p in self._files.paths} if o.get("settings") else None
        count = handbrake.add_jobs(self.app.queue, self._files.paths, o["profile"], o.get("dest", ""), skip_existing=o.get("skip", True),
                                   template=o.get("template", ""), overrides=overrides)
        self._files.clear()
        self.info(translate("Queue", "%n item(s) added to queue", "", count))


class Tags(Controller):
    def __init__(self, app):
        super().__init__(app)
        self._files = FileList(app, AUDIO, song)

    files = Property(QObject, lambda self: self._files, constant=True)

    @Slot("QVariant")
    def save(self, options):
        o = dict(plain(options))
        files = self._files.paths
        spec = {"files": files, "tags": {}, "overrides": {}, "cover": "", "fit": "crop", "number": False, "from_name": False,
                "by_album": True, "overwrite": False, "to": "keep", "base": self.app.config["audio_dir"], **o}
        spec["cover"] = local(spec["cover"])
        dest = str(Path(files[0]).parent) if spec["overwrite"] else str(Path(spec["base"]) / "edited")
        self.app.queue.add("tags", named(files), spec, dest=dest)

    @Slot()
    def lookup(self):
        files = self._files.paths
        self.app.queue.add("lookup", translate("Common", "%n file(s)", "", len(files)), {"files": files}, dest=str(Path(files[0]).parent))


class Cd(Controller):
    def __init__(self, app):
        super().__init__(app)
        self._files = FileList(app, AUDIO, song)

    files = Property(QObject, lambda self: self._files, constant=True)

    @Slot(result=str)
    def length(self):
        return clock(sum(i["tags"].get("_seconds", 0) + 2 for i in self._files.items))

    @Slot()
    def sort(self):
        table = {i["path"]: i for i in self._files.items}
        self._files._items = [table[p] for p in tags.sort_tracks(self._files.paths, {p: i["tags"] for p, i in table.items()})]
        self._files.changed.emit()

    @Slot(result="QVariantList")
    def check(self):
        """Warnings that were not switched off."""
        table = {i["path"]: {"_seconds": 0, **i["tags"]} for i in self._files.items}
        muted = self.app.config["warnings"]
        return [c for c in cdexport.check(self._files.paths, table) if not muted.get(f"cd_{c['key']}")]

    @Slot("QVariant")
    def start(self, options):
        o = dict(plain(options))
        items = [{"path": i["path"], "tags": {k: v for k, v in i["tags"].items() if v or k == "_seconds"}} for i in self._files.items]
        self.app.queue.add("cd", translate("Common", "CD export"), {**o, "items": items, "base": self.app.config["audio_dir"]})
        self._files.clear()


class Images(Controller):
    changed = Signal()

    def __init__(self, app):
        super().__init__(app)
        self._items = []

    items = Property("QVariantList", lambda self: [
        {"value": i, "label": i if len(i) < 160 else i[:80] + "…", "source": "" if i.startswith("data:") else i if images.is_url(i)
         else f"image://cover/{i}"} for i in self._items], notify=changed)

    def _add(self, values):
        fresh = [v for v in values if v not in self._items]
        self._items = self._items + fresh
        self.changed.emit()
        return len(fresh)

    @Slot(str, str, result=int)
    def addText(self, html, text):
        return self._add(images.urls_from(html, text))

    @Slot("QVariant", result=int)
    def add(self, values):
        from ..core.util import expand
        values = paths_of(values)
        links = [v for v in values if images.is_url(v)]
        return self._add(links + [str(p) for p in expand([v for v in values if v not in links], convert.IMAGE_IN)])

    @Slot(str)
    def remove(self, value):
        self._items = [i for i in self._items if i != value]
        self.changed.emit()

    @Slot()
    def clear(self):
        self._items = []
        self.changed.emit()

    @Slot("QVariant")
    def start(self, options):
        o = {"dest": self.app.config["tools_dir"], **{k: v for k, v in plain(options).items() if v != ""}}
        o.setdefault("convert", "")
        self.app.queue.add("images", translate("ImageDownloader", "%n image(s)", "", len(self._items)), {**o, "items": self._items}, dest=o["dest"])
        self.clear()


class Meta(Controller):
    """Metadata of any file through ExifTool / FFmpeg / pikepdf."""
    changed = Signal()

    def __init__(self, app):
        super().__init__(app)
        self._data, self._busy, self._path = {}, False, ""

    data = Property("QVariantMap", lambda self: localized(self._data), notify=changed)
    busy = Property(bool, lambda self: self._busy, notify=changed)
    ready = Property(bool, lambda self: bool(deps.find("exiftool")), notify=changed)

    def _work(self, action, message=""):
        self._busy = True
        self.changed.emit()
        path = self._path

        def work():
            note = action(path) if action else ""
            d = filemeta.load(path)
            rows = []
            for r in d["rows"]:
                if r["g0"] == "ExifTool":
                    continue
                value = r["val"] if isinstance(r["val"], str) else ", ".join(map(str, r["val"])) if isinstance(r["val"], list) else str(r["val"])
                rows.append({"key": r["key"], "tag": r["tag"], "value": value[:2000]})
            c2pa = d["c2pa"]
            return note, {"path": path, "name": d["name"], "dir": d["dir"], "basic": d["basic"], "facts": d["facts"], "gps": d["gps"],
                          "ai": d["ai"], "undo": d["undo"]["op"] if d["undo"] else "", "warnings": d["warnings"],
                          "manifest": json.dumps(c2pa.get("store") or c2pa.get("error") or "", ensure_ascii=False, indent=2)[:60000] if c2pa.get("present") else "",
                          "rows": rows}

        def done(result):
            self._busy, self._data = False, result[1]
            self.changed.emit()
            if result[0] or message:
                self.info(result[0] or message)

        def failed(text):
            self._busy = False
            self.changed.emit()
            self.error(text)
        self.background(work, done, failed)

    @Slot("QVariant")
    def load(self, value):
        found = filemeta.expand(paths_of(value)[:1])
        if not found:
            return self.error(translate("FileMetadata", "This file type is not supported."))
        self._path = found[0]
        self._work(None)

    @Slot()
    def clear(self):
        self._data, self._path = {}, ""
        self.changed.emit()

    @Slot("QVariant", "QVariant")
    def save(self, basic, tags_):
        basic, more = dict(plain(basic)), {k: v or None for k, v in plain(tags_).items()}
        self._work(lambda p: filemeta.save(p, basic, more), translate("FileMetadata", "Metadata saved"))

    @Slot(str, "QVariant")
    def act(self, action, value):
        value = plain(value)
        self._work({"strip": lambda p: filemeta.strip_all(p), "gps": lambda p: filemeta.strip_gps(p), "undo": lambda p: filemeta.undo(p) and "",
                    "manifest": lambda p: filemeta.remove_manifest(p), "shift": lambda p: filemeta.shift_dates(p, value),
                    "copy": lambda p: filemeta.copy_from(p, paths_of(value)[0])}[action], translate("Common", "Done"))
