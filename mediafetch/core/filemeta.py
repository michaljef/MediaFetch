"""Metadata libovolných souborů: čtení, úpravy, čištění, C2PA. Převzato z nástroje Metadata.

Volá exiftool, c2patool, ffmpeg a pikepdf. Před každou změnou vzniká záloha, jde ji vrátit.
"""
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import threading
import uuid
from pathlib import Path

from . import deps, paths, proc
from .text import pack, translate, unpack
from .util import UserError as ToolError

DATA = paths.DATA / "filemeta"
BACKUPS = DATA / "backups"
BACKUP_LIMIT = 5 * 1024**3
BACKUP_COUNT = 300

# exiftool tyto formáty jen čte, zapisuje se přes ffmpeg
FFMPEG_EXT = {"mp3", "wav", "flac", "ogg", "oga", "opus", "mkv", "mka", "webm", "avi", "wma", "wmv", "flv", "aac"}
STREAM_TAG_EXT = {"ogg", "oga", "opus"}  # tagy jsou uložené u stopy, ne u kontejneru
QT_EXT = {"mp4", "mov", "m4v", "m4a", "m4b", "3gp", "3g2", "qt"}
AV_EXT = FFMPEG_EXT | QT_EXT
RAW_EXT = {"3fr", "arw", "cr2", "cr3", "crw", "dng", "erf", "fff", "gpr", "iiq", "mef", "mos", "mrw", "nef", "nrw",
           "orf", "pef", "raf", "raw", "rw2", "rwl", "sr2", "srw", "x3f"}
IMAGE_EXT = {"jpg", "jpeg", "jpe", "jfif", "png", "apng", "gif", "webp", "tif", "tiff", "heic", "heif", "avif", "jxl",
             "jp2", "psd", "psb", "bmp", "svg"}
KNOWN_EXT = IMAGE_EXT | RAW_EXT | AV_EXT | {"pdf", "xmp", "ai", "eps", "indd", "docx", "xlsx", "pptx", "c2pa"}


def ext(path):
    return Path(path).suffix.lower().lstrip(".")


def run(cmd, timeout=1800):
    p = proc.run(cmd, timeout)
    return p.returncode, p.stdout, p.stderr


# ---------------------------------------------------------------- exiftool

class ExifTool:
    """Jeden trvale běžící exiftool; odpověď pak trvá milisekundy místo půl sekundy."""

    def __init__(self):
        self.lock = threading.Lock()
        self.proc = None
        self.n = 0

    def _start(self):
        self.proc = subprocess.Popen([deps.need("exiftool"), "-stay_open", "True", "-@", "-"], stdin=subprocess.PIPE,
                                     stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=proc.NOWIN)

    @staticmethod
    def _until(stream, mark, out):
        buf = []
        for line in iter(stream.readline, b""):
            if line.strip().endswith(mark):
                buf.append(line.strip()[:-len(mark)])
                out.append(b"".join(buf))
                return
            buf.append(line)
        out.append(None)

    def __call__(self, *args):
        with self.lock:
            if not self.proc or self.proc.poll() is not None:
                self._start()
            self.n += 1
            out_mark, err_mark = f"{{ready{self.n}}}".encode(), f"{{err{self.n}}}".encode()
            lines = ["-charset", "filename=utf8", "-charset", "utf8", "-api", "QuickTimeUTC=1", *map(arg_line, args),
                     "-echo4", err_mark.decode(), f"-execute{self.n}"]
            out, err = [], []
            t = threading.Thread(target=self._until, args=(self.proc.stderr, err_mark, err), daemon=True)
            t.start()
            self.proc.stdin.write(("\n".join(lines) + "\n").encode("utf-8"))
            self.proc.stdin.flush()
            self._until(self.proc.stdout, out_mark, out)
            t.join(10)
            if not out or out[0] is None:
                self.proc = None
                raise ToolError(translate("FileMetadata", "exiftool ended unexpectedly."))
            return out[0].decode("utf-8", "replace"), (err[0] or b"").decode("utf-8", "replace") if err else ""

    def close(self):
        if self.proc and self.proc.poll() is None:
            try:
                self.proc.stdin.write(b"-stay_open\nFalse\n")
                self.proc.stdin.flush()
                self.proc.wait(3)
            except Exception:
                self.proc.kill()


def arg_line(a):
    """Jeden argument = jeden řádek. Víceřádkové hodnoty jdou zapsat jen jako C řetězec."""
    a = str(a).replace("\r\n", "\n").replace("\r", "\n").replace("\0", "")
    if "\n" not in a:
        return a
    return "#[CSTR]" + a.replace("\\", "\\\\").replace("\n", "\\n")


et = ExifTool()


def et_write(path, args, keep_date=True):
    if not args:
        return ""
    base = ["-m", "-overwrite_original"] + (["-P"] if keep_date else [])
    out, err = et(*base, *args, path)
    problems = [l.strip() for l in err.splitlines() if l.strip()]
    errors = [l for l in problems if l.startswith("Error")]
    done = re.search(r"\b([1-9]\d*) image files? (updated|created)", out)
    if errors or not done:
        if not errors and "unchanged" in out and not problems:
            return ""
        raise ToolError("\n".join(errors or problems) or out.strip() or translate("FileMetadata", "The file could not be changed."))
    return "\n".join(problems)


# předpočítaný seznam zapisovatelných tagů; chybějící skupiny se doptají exiftoolu
try:
    _writable = {k: set(v) for k, v in json.loads((paths.PACKAGE / "assets" / "writable.json").read_text("utf-8")).items()}
except (OSError, ValueError):
    _writable = {}


def writable(g0):
    if g0 not in _writable:
        _, out, _ = run([deps.need("exiftool"), "-listw", f"-{g0}:all"])
        _writable[g0] = set(out.split(":", 1)[-1].split())
    return _writable[g0]


READONLY_G0 = {"Composite", "ExifTool", "JUMBF", "CBOR", "JSON", "APP11", "Trailer"}
FILE_WRITABLE = {"FileModifyDate", "FileCreateDate", "Comment"}


def read_rows(path):
    if ext(path) in FFMPEG_EXT and not deps.find("exiftool"):
        return probe_rows(path)  # tyhle formáty se stejně zapisují přes ffmpeg
    out, err = et("-j", "-l", "-a", "-G0:1:4", "-api", "largefilesupport=1", path)
    try:
        raw = json.loads(out, parse_float=str, parse_int=str)[0]
    except (ValueError, IndexError):
        raise ToolError(err.strip() or translate("FileMetadata", "The file cannot be read."))
    raw.pop("SourceFile", None)
    rows = []
    for key, v in raw.items():
        *groups, tag = key.split(":")
        dup = bool(groups and re.fullmatch(r"Copy\d+", groups[-1]))
        if dup:
            groups.pop()
        g0 = groups[0] if groups else "File"
        g1 = groups[1] if len(groups) > 1 else g0
        val = v.get("val") if isinstance(v, dict) else v
        num = v.get("num") if isinstance(v, dict) else None
        binary = isinstance(val, str) and val.startswith("(Binary data ")
        if g0 in READONLY_G0 or dup or ext(path) in FFMPEG_EXT:
            can = False
        elif g0 == "File":
            can = tag in FILE_WRITABLE
        else:
            can = tag in writable(g0)
        rows.append({"g0": g0, "g1": g1, "tag": tag, "desc": v.get("desc", tag) if isinstance(v, dict) else tag,
                     "val": val, "num": num, "key": f"{g1}:{tag}", "edit": can and not binary, "del": can and g0 != "File"
                     or can and tag == "Comment"})
    if ext(path) in AV_EXT:
        rows += probe_rows(path)
    return rows


# ---------------------------------------------------------------- ffmpeg

def probe(path):
    code, out, err = run([deps.need("ffprobe"), "-v", "error", "-of", "json", "-show_format", "-show_streams", "-show_chapters", path])
    try:
        return json.loads(out)
    except ValueError:
        return {}


def ff_tags(path, info=None):
    info = info or probe(path)
    if ext(path) in STREAM_TAG_EXT:
        audio = next((s for s in info.get("streams", []) if s.get("codec_type") == "audio"), {})
        return audio.get("tags", {})
    return info.get("format", {}).get("tags", {})


def probe_rows(path):
    info = probe(path)
    rows = []

    def add(group, tag, val, key=None):
        rows.append({"g0": "FFmpeg", "g1": group, "tag": tag, "desc": tag, "val": val, "num": None,
                     "key": key or f"{group}:{tag}", "edit": bool(key), "del": bool(key)})

    if ext(path) in FFMPEG_EXT:
        for k, v in ff_tags(path, info).items():
            add("Tagy souboru", k, v, f"FF:{k}")
    for s in info.get("streams", []):
        g = f"Stopa {s.get('index')} · {s.get('codec_type', '?')}"
        for k in ("codec_long_name", "profile", "width", "height", "pix_fmt", "color_space", "color_transfer",
                  "r_frame_rate", "sample_rate", "channel_layout", "bit_rate", "duration", "nb_frames"):
            if s.get(k) not in (None, "", "0/0", "unknown"):
                add(g, k, s[k])
        for k, v in s.get("tags", {}).items():
            if ext(path) not in STREAM_TAG_EXT:
                add(g, k, v)
    return rows


def replace_file(tmp, path):
    st = os.stat(path)
    try:
        os.replace(tmp, path)
    except PermissionError:
        raise ToolError(translate("FileMetadata", "The file is open in another program. Close it and try again."))
    os.utime(path, ns=(st.st_atime_ns, st.st_mtime_ns))


def tmp_beside(path):
    p = Path(path)
    return str(p.with_name(f".~{uuid.uuid4().hex[:8]}{p.suffix}"))


def ff_rewrite(path, opts, maps=("-map", "0")):
    tmp = tmp_beside(path)
    extra = ["-id3v2_version", "3", "-write_id3v1", "1"] if ext(path) == "mp3" else []
    if ext(path) == "flac":
        extra = ["-disposition:v", "attached_pic"]
    try:
        code, _, err = run([deps.need("ffmpeg"), "-v", "error", "-y", "-i", path, *maps, "-c", "copy", *opts, *extra, tmp])
        if code or not os.path.getsize(tmp):
            raise ToolError(err.strip()[-600:] or "ffmpeg selhal.")
        replace_file(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def ff_write_tags(path, tags):
    flag = "-metadata:s:a:0" if ext(path) in STREAM_TAG_EXT else "-metadata"
    opts = []
    for k, v in tags.items():
        opts += [flag, f"{k}={v}"]
    ff_rewrite(path, ["-map_metadata", "0", *opts])


# ---------------------------------------------------------------- základní pole

# id: (popisek, typ, odkud číst v pořadí, kam vždy zapsat u fotek, kam zapsat jen když už tam hodnota je)
FIELDS = {
    "title": (translate("Common", "Title"), "text", ["XMP-dc:Title", "IPTC:ObjectName", "IFD0:XPTitle", "PNG:Title", "ItemList:Title",
                                "Keys:Title", "UserData:Title", "PDF:Title"],
              ["XMP-dc:Title"], ["IPTC:ObjectName", "IFD0:XPTitle"]),
    "author": (translate("FileMetadata", "Author"), "list", ["XMP-dc:Creator", "IFD0:Artist", "IPTC:By-line", "IFD0:XPAuthor", "PNG:Artist",
                                 "PNG:Author", "ItemList:Artist", "Keys:Artist", "Keys:Author", "UserData:Artist",
                                 "PDF:Author"],
               ["XMP-dc:Creator", "IFD0:Artist"], ["IPTC:By-line", "IFD0:XPAuthor"]),
    "description": (translate("FileMetadata", "Description"), "area", ["XMP-dc:Description", "IFD0:ImageDescription", "IPTC:Caption-Abstract",
                                      "IFD0:XPComment", "PNG:Description", "PNG:Comment", "File:Comment",
                                      "ItemList:Description", "ItemList:Comment", "Keys:Description",
                                      "UserData:Comment", "PDF:Subject"],
                    ["XMP-dc:Description", "IFD0:ImageDescription"],
                    ["IPTC:Caption-Abstract", "IFD0:XPComment", "File:Comment"]),
    "keywords": (translate("FileMetadata", "Keywords"), "list", ["XMP-dc:Subject", "IPTC:Keywords", "IFD0:XPKeywords", "ItemList:Keyword",
                                           "PDF:Keywords"],
                 ["XMP-dc:Subject"], ["IPTC:Keywords", "IFD0:XPKeywords"]),
    "copyright": (translate("FileMetadata", "Copyright"), "text", ["XMP-dc:Rights", "IFD0:Copyright", "IPTC:CopyrightNotice",
                                             "PNG:Copyright", "ItemList:Copyright", "Keys:Copyright",
                                             "UserData:Copyright"],
                  ["XMP-dc:Rights", "IFD0:Copyright"], ["IPTC:CopyrightNotice"]),
    "date": (translate("FileMetadata", "Date taken"), "date", ["ExifIFD:DateTimeOriginal", "Keys:CreationDate", "XMP-exif:DateTimeOriginal",
                                        "XMP-photoshop:DateCreated", "ExifIFD:CreateDate", "QuickTime:CreateDate",
                                        "XMP-xmp:CreateDate", "PDF:CreateDate"],
             ["ExifIFD:DateTimeOriginal", "ExifIFD:CreateDate", "XMP-xmp:CreateDate"],
             ["XMP-photoshop:DateCreated", "XMP-exif:DateTimeOriginal"]),
    "gps": (translate("FileMetadata", "Location (GPS)"), "gps", [], [], []),
    "software": (translate("FileMetadata", "Software"), "text", ["IFD0:Software", "XMP-xmp:CreatorTool", "PNG:Software", "ItemList:Encoder",
                                      "PDF:Creator"],
                 ["IFD0:Software"], ["XMP-xmp:CreatorTool", "PNG:Software"]),
    "rating": (translate("FileMetadata", "Rating"), "rating", ["XMP-xmp:Rating"], ["XMP-xmp:Rating"], []),
}
QT_WRITE = {"title": ["ItemList:Title"], "author": ["ItemList:Artist"], "description": ["ItemList:Description"],
            "keywords": ["ItemList:Keyword"], "copyright": ["ItemList:Copyright"],
            "date": ["QuickTime:CreateDate"], "software": ["ItemList:Encoder"], "rating": ["XMP-xmp:Rating"]}
PDF_WRITE = {"title": ["PDF:Title", "XMP-dc:Title"], "author": ["PDF:Author", "XMP-dc:Creator"],
             "description": ["PDF:Subject", "XMP-dc:Description"], "keywords": ["PDF:Keywords", "XMP-dc:Subject"],
             "copyright": ["XMP-dc:Rights"], "date": ["PDF:CreateDate", "XMP-xmp:CreateDate"],
             "software": ["PDF:Creator", "XMP-xmp:CreatorTool"]}
FF_FIELDS = {"title": (translate("Common", "Title"), "text", "title"), "author": (translate("FileMetadata", "Artist / author"), "text", "artist"),
             "album": (translate("Common", "Album"), "text", "album"), "track": (translate("Common", "Track number"), "text", "track"),
             "genre": (translate("Common", "Genre"), "text", "genre"), "date": (translate("FileMetadata", "Date"), "text", "date"),
             "copyright": (translate("FileMetadata", "Copyright"), "text", "copyright"), "description": (translate("Common", "Comment"), "area", "comment")}


def as_list(v):
    if v is None:
        return []
    return [str(x) for x in v] if isinstance(v, list) else [str(v)]


def basic_fields(path, rows):
    e = ext(path)
    if e in FFMPEG_EXT:
        tags = {k.lower(): v for k, v in ff_tags(path).items()}
        return [{"id": i, "label": l, "type": t, "value": tags.get(k, "")} for i, (l, t, k) in FF_FIELDS.items()]
    by = {}
    for r in rows:
        by.setdefault(r["key"], r)
    out = []
    for i, (label, typ, sources, *_rest) in FIELDS.items():
        if e == "pdf" and i not in PDF_WRITE:
            continue
        if i == "gps":
            lat = by.get("Composite:GPSLatitude") or by.get("XMP-exif:GPSLatitude")
            lon = by.get("Composite:GPSLongitude") or by.get("XMP-exif:GPSLongitude")
            value = f"{float(lat['num']):.6f}, {float(lon['num']):.6f}" if lat and lon and lat["num"] and lon["num"] else ""
        else:
            src = next((by[s] for s in sources if s in by and as_list(by[s]["val"]) != [""]), None)
            value = src["val"] if src else ""
            if typ == "list":
                items = as_list(value) if src else []
                if len(items) == 1 and i == "keywords":
                    items = re.split(r"\s*[;,]\s*", items[0])
                value = ", ".join(x for x in items if x) if i == "keywords" else "; ".join(x for x in items if x)
            else:
                value = "\n".join(as_list(value))
                if typ == "date" and value.startswith("0000"):
                    value = ""
        out.append({"id": i, "label": label, "type": typ, "value": value})
    return out


def basic_args(path, changes, rows):
    e, present, args = ext(path), {r["key"] for r in rows}, []
    for i, value in changes.items():
        if i not in FIELDS:
            continue
        value = str(value).strip()
        if i == "gps":
            args += gps_args(value, e, present)
            continue
        _, typ, sources, always, cond = FIELDS[i]
        if e in QT_EXT:
            targets = list(QT_WRITE[i])
            targets += [s for s in sources if s in present and s.split(":")[0] in ("Keys", "UserData", "XMP-dc")]
        elif e == "pdf":
            targets = PDF_WRITE.get(i, [])
        else:
            targets = always + [c for c in cond if c in present]
            if e in ("png", "apng"):
                targets += {"title": ["PNG:Title"], "author": ["PNG:Author"], "description": ["PNG:Description"],
                            "copyright": ["PNG:Copyright"]}.get(i, [])
            if e == "gif" and i == "software":
                targets.append("XMP-xmp:CreatorTool")
            if not value:  # mazání musí zasáhnout všechna místa, odkud se hodnota čte
                targets += [s for s in sources if s in present]
        if typ == "list":
            sep = r"\s*[;,\n]\s*" if i == "keywords" else r"\s*[;\n]\s*"
            values = [v for v in re.split(sep, value) if v]
        elif typ == "date" and value:
            values = [normalize_date(value)]
        else:
            values = [value] if value else []
        for t in dict.fromkeys(targets):
            multi = t.split(":")[0].startswith(("XMP", "IPTC"))
            if not values:
                args.append(f"-{t}=" + ("0000:00:00 00:00:00" if t == "QuickTime:CreateDate" else ""))
            elif typ == "list" and multi:
                args += [f"-{t}={v}" for v in values]
            else:
                args.append(f"-{t}=" + (", " if i == "keywords" else "; ").join(values))
    if any(a.startswith("-IPTC:") for a in args):
        # překódovat celý blok do UTF-8, jinak by se rozbila česká diakritika
        args = ["-tagsfromfile", "@", "-iptc:all", "-IPTC:CodedCharacterSet=UTF8", *args]
        if "Photoshop:IPTCDigest" in present:
            args.append("-Photoshop:IPTCDigest=new")
    return args


def normalize_date(s):
    m = re.fullmatch(r"\s*(\d{4})[-:./](\d\d?)[-:./](\d\d?)(?:[T ]+(\d\d?):(\d\d)(?::(\d\d))?(?:\.\d+)?)?\s*(Z|[+-]\d\d:?\d\d)?\s*", s)
    if not m:
        raise ToolError(translate("FileMetadata", "I don't understand the date “{date}”. Use the form 2026-12-24 18:30.").put(date=s))
    y, mo, d, h, mi, se, tz = m.groups()
    try:
        dt.datetime(int(y), int(mo), int(d), int(h or 0), int(mi or 0), int(se or 0))
    except ValueError:
        raise ToolError(translate("FileMetadata", "The date “{date}” does not exist.").put(date=s))
    return f"{y}:{int(mo):02}:{int(d):02} {int(h or 0):02}:{mi or '00'}:{se or '00'}{tz or ''}"


GPS_DELETE = ["-gps:all=", "-XMP-exif:GPS*=", "-Keys:GPSCoordinates=", "-ItemList:GPSCoordinates=",
              "-UserData:GPSCoordinates=", "-Keys:LocationName=", "-XMP-iptcCore:Location="]


def gps_args(value, e, present):
    if not value:
        return GPS_DELETE
    m = re.fullmatch(r"\s*(-?\d+(?:\.\d+)?)\s*[,; ]\s*(-?\d+(?:\.\d+)?)\s*", value)
    if not m or abs(float(m[1])) > 90 or abs(float(m[2])) > 180:
        raise ToolError(translate("FileMetadata", "Enter the location as “50.0875, 14.4213” (latitude, longitude)."))
    lat, lon = m[1], m[2]
    if e in QT_EXT:
        return [f"-Keys:GPSCoordinates={lat}, {lon}"] + \
               [f"-{k}={lat}, {lon}" for k in ("UserData:GPSCoordinates", "ItemList:GPSCoordinates") if k in present]
    args = [f"-GPS:GPSLatitude={lat}", f"-GPS:GPSLatitudeRef={lat}", f"-GPS:GPSLongitude={lon}",
            f"-GPS:GPSLongitudeRef={lon}"]
    if e == "gif" or any(k.startswith("XMP-exif:GPS") for k in present):
        args += [f"-XMP-exif:GPSLatitude={lat}", f"-XMP-exif:GPSLongitude={lon}"]
    return args


# ---------------------------------------------------------------- zálohy

_backup_lock = threading.Lock()


def _index():
    try:
        return json.loads((BACKUPS / "index.json").read_text("utf-8"))
    except (OSError, ValueError):
        return []


def _save_index(items):
    BACKUPS.mkdir(parents=True, exist_ok=True)
    tmp = BACKUPS / "index.tmp"
    tmp.write_text(json.dumps(items, ensure_ascii=False, indent=1), "utf-8")
    os.replace(tmp, BACKUPS / "index.json")


def _norm(p):
    return os.path.normcase(os.path.abspath(p))


def backup(path, op):
    with _backup_lock:
        items = _index()
        bid = dt.datetime.now().strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:6]
        dst = BACKUPS / bid / Path(path).name
        dst.parent.mkdir(parents=True)
        shutil.copy2(path, dst)
        items.append({"id": bid, "path": os.path.abspath(path), "file": str(dst.relative_to(BACKUPS)), "op": pack(op),
                      "size": dst.stat().st_size, "time": dt.datetime.now().isoformat(timespec="seconds")})
        while len(items) > 1 and (len(items) > BACKUP_COUNT or sum(i["size"] for i in items) > BACKUP_LIMIT):
            shutil.rmtree(BACKUPS / items.pop(0)["id"], ignore_errors=True)
        _save_index(items)
        return str(dst), bid


def drop_backup(bid):
    with _backup_lock:
        _save_index([i for i in _index() if i["id"] != bid])
        shutil.rmtree(BACKUPS / bid, ignore_errors=True)


def last_backup(path):
    return next((i for i in reversed(_index()) if _norm(i["path"]) == _norm(path)), None)


def undo(path):
    item = last_backup(path)
    if not item:
        raise ToolError(translate("FileMetadata", "There is nothing to undo for this file."))
    tmp = tmp_beside(path)
    shutil.copy2(BACKUPS / item["file"], tmp)
    try:
        os.replace(tmp, path)
    except PermissionError:
        os.remove(tmp)
        raise ToolError(translate("FileMetadata", "The file is open in another program. Close it and try again."))
    drop_backup(item["id"])
    return unpack(item["op"])


def guarded(path, op, work):
    """Záloha → změna. Když změna selže, soubor se vrátí do původního stavu."""
    if not os.path.isfile(path):
        raise ToolError(translate("FileMetadata", "The file no longer exists."))
    if not os.access(path, os.W_OK):
        raise ToolError(translate("FileMetadata", "The file is read-only."))
    saved, bid = backup(path, op)
    try:
        return work(saved)
    except Exception:
        try:
            shutil.copy2(saved, path)
            drop_backup(bid)
        except OSError:
            pass  # záloha zůstává, jde vrátit ručně
        raise


# ---------------------------------------------------------------- C2PA

trust_own = False  # přepíná uživatel, platí jen pro kontrolu v této aplikaci


def c2pa_settings():
    """--settings jen když vedle c2patool leží c2pa.toml se seznamem důvěryhodných autorit."""
    config = Path(deps.need("c2patool")).with_name("c2pa.toml")
    return ["--settings", config] if config.is_file() else []


def c2pa_read(path):
    if not deps.find("c2patool"):
        return {"present": False, "unknown": True}
    code, out, err = run([deps.need("c2patool"), *c2pa_settings(), path], 300)
    try:
        store = json.loads(out)
    except ValueError:
        msg = err.strip().removeprefix("Error: ")
        if re.search(r"no claim found|no jumbf|not supported|unsupported|type is unsupported", msg, re.I) or not msg:
            return {"present": False}
        return {"present": True, "error": msg}
    return {"present": True, "store": store}


def has_c2pa(path):
    return c2pa_read(path)["present"]


def c2pa_remove(path):
    e = ext(path)
    if e in FFMPEG_EXT:
        ff_rewrite(path, ["-map_metadata", "0"])
    elif e == "pdf":
        pdf_clean(path, only_c2pa=True)
    else:
        et_write(path, ["-JUMBF:all=", "-XMP-dcterms:Provenance="])
    if has_c2pa(path):
        raise ToolError(translate("FileMetadata", "The manifest could not be removed from this format."))


# ---------------------------------------------------------------- PDF

def pdf_clean(path, only_c2pa=False):
    """exiftool v PDF původní data jen skryje, proto se soubor zapisuje celý znovu."""
    import pikepdf
    tmp = tmp_beside(path)
    try:
        with pikepdf.open(path) as pdf:
            root = pdf.Root

            def is_c2pa(spec):
                try:
                    return "C2PA" in str(spec.get("/AFRelationship", "")).upper() or str(spec.get("/F", "")).endswith(".c2pa")
                except (AttributeError, TypeError, ValueError):
                    return False

            if "/AF" in root:
                keep = [a for a in root.AF if not is_c2pa(a)]
                if keep:
                    root.AF = pikepdf.Array(keep)
                else:
                    del root["/AF"]
            for name in [n for n, a in pdf.attachments.items() if is_c2pa(a.obj)]:
                del pdf.attachments[name]
            for page in pdf.pages:
                if "/Annots" in page:
                    keep = [a for a in page.Annots if not ("/FS" in a and is_c2pa(a.FS))]
                    if len(keep) != len(page.Annots):
                        page.Annots = pikepdf.Array(keep)
            if not only_c2pa:
                for obj in pdf.objects:
                    if isinstance(obj, (pikepdf.Dictionary, pikepdf.Stream)):
                        for k in ("/Metadata", "/PieceInfo", "/LastModified"):
                            if k in obj:
                                del obj[k]
                if "/Info" in pdf.trailer:
                    del pdf.trailer["/Info"]
            pdf.save(tmp)
        replace_file(tmp, path)
    except pikepdf.PasswordError:
        raise ToolError(translate("FileMetadata", "The PDF is password-protected."))
    except pikepdf.PdfError as x:
        raise ToolError(translate("FileMetadata", "The PDF cannot be processed: {error}").put(error=x))
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


# ---------------------------------------------------------------- operace pro rozhraní

def load(path):
    if not os.path.isfile(path):
        raise ToolError(translate("FileMetadata", "The file no longer exists."))
    rows = read_rows(path)
    c = c2pa_read(path)
    b = last_backup(path)
    by = {r["key"]: r for r in rows}

    def v(*keys):
        return next((as_list(by[k]["val"])[0] for k in keys if k in by and as_list(by[k]["val"])), "")

    w, h = v("File:ImageWidth", "PNG:ImageWidth", "Track1:ImageWidth"), v("File:ImageHeight", "PNG:ImageHeight", "Track1:ImageHeight")
    size = v("Composite:ImageSize") or (f"{w}x{h}" if w and h else "")
    make, model = v("IFD0:Make"), v("IFD0:Model")
    camera = model if model and model.lower().startswith(make.lower()) else f"{make} {model}".strip()
    facts = [v("File:FileType"), size.replace("x", " × "), v("System:FileSize"), v("Composite:Duration", "QuickTime:Duration"),
             camera, v("Composite:LensID", "ExifIFD:LensModel")]
    text = json.dumps([r["val"] for r in rows if r["g0"] in ("XMP", "JUMBF", "CBOR")]) + json.dumps(c.get("store", ""))
    ai = bool(re.search(r"(?<![a-z])(trainedAlgorithmicMedia|compositeWithTrainedAlgorithmicMedia)", text, re.I)) or \
        bool({"PNG:Parameters", "PNG:Prompt", "PNG:Workflow"} & set(by))
    return {"path": path, "name": Path(path).name, "dir": str(Path(path).parent), "ext": ext(path), "rows": rows,
            "basic": basic_fields(path, rows), "c2pa": c, "facts": [f for f in facts if f], "ai": ai,
            "gps": any(r["tag"].startswith("GPS") and r["tag"] != "GPSVersionID" for r in rows),
            "undo": {"op": unpack(b["op"]), "time": b["time"]} if b else None,
            "warnings": [as_list(r["val"])[0] for r in rows if r["g0"] == "ExifTool" and r["tag"] in ("Warning", "Error")]}


TAG_RE = re.compile(r"[A-Za-z][\w-]*(:[A-Za-z][\w-]*)*")


def save(path, basic, tags, c2pa_mode="keep"):
    """basic: {id: hodnota}, tags: {"skupina:tag": hodnota|seznam|None}. c2pa_mode: keep | remove."""
    def work(saved):
        warn = ""
        if ext(path) in FFMPEG_EXT:
            new = {FF_FIELDS[i][2]: str(v).strip() for i, v in basic.items() if i in FF_FIELDS}
            for k, v in tags.items():
                name = k.split(":", 1)[-1]
                if not name or "=" in name:
                    raise ToolError(translate("FileMetadata", "Invalid tag name: {tag}").put(tag=k))
                new[name] = "" if v is None else "\n".join(as_list(v))
            if new:
                ff_write_tags(path, new)
        else:
            args = basic_args(path, basic, read_rows(path))
            for k, v in tags.items():
                if not TAG_RE.fullmatch(k):
                    raise ToolError(translate("FileMetadata", "Invalid tag name: {tag}").put(tag=k))
                vals = [x for x in as_list(v) if x != ""]
                args += [f"-{k}={x}" for x in vals] or [f"-{k}="]
            keep = not any(k.endswith(("FileModifyDate", "FileCreateDate")) for k in tags)
            warn = et_write(path, args, keep)
        if c2pa_mode == "remove":
            c2pa_remove(path)
        return warn
    return guarded(path, translate("FileMetadata", "metadata edit"), work)


def strip_all(path):
    e = ext(path)

    def work(_):
        if e == "pdf":
            pdf_clean(path)
        elif e in AV_EXT:
            maps = ("-map", "0:v?", "-map", "0:a?", "-map", "0:s?")
            ff_rewrite(path, ["-map_metadata", "-1", "-map_metadata:s", "-1", "-map_chapters", "-1",
                              "-fflags", "+bitexact", "-flags:v", "+bitexact", "-flags:a", "+bitexact"], maps)
        elif e in RAW_EXT:
            et_write(path, ["-XMP:all=", "-IPTC:all=", *GPS_DELETE, "-IFD0:Artist=", "-IFD0:Copyright=",
                            "-ExifIFD:OwnerName=", "-ExifIFD:SerialNumber=", "-ExifIFD:UserComment="])
            return translate("FileMetadata", "Only personal details were removed from the RAW file. Programs need the rest to develop the picture.")
        else:
            # barevný profil a otočení zůstávají, jinak by fotka vypadala jinak
            et_write(path, ["-all=", "--ICC_Profile:all", "-tagsfromfile", "@", "-ColorSpaceTags", "-Orientation"])
            if e in ("tif", "tiff"):  # u TIFFu -all= nechává popisné tagy hlavního bloku
                et_write(path, [f"-IFD0:{t}=" for t in (
                    "Artist", "ImageDescription", "Copyright", "Software", "Make", "Model", "ModifyDate", "HostComputer",
                    "DocumentName", "PageName", "XPTitle", "XPComment", "XPAuthor", "XPKeywords", "XPSubject",
                    "ImageHistory", "Rating", "RatingPercent", "CameraSerialNumber", "UniqueCameraModel")])
        if has_c2pa(path):
            c2pa_remove(path)
        return ""
    return guarded(path, translate("FileMetadata", "removal of all metadata"), work)


def strip_gps(path):
    if ext(path) in FFMPEG_EXT:
        keys = [k for k in ff_tags(path) if re.search(r"location|gps", k, re.I)]
        if not keys:
            return translate("FileMetadata", "The file contains no location.")
        return guarded(path, translate("FileMetadata", "location removal"), lambda _: ff_write_tags(path, dict.fromkeys(keys, "")) or "")
    return guarded(path, translate("FileMetadata", "location removal"), lambda _: et_write(path, GPS_DELETE))


def shift_dates(path, minutes):
    minutes = int(minutes)
    if not minutes:
        raise ToolError(translate("FileMetadata", "Enter a shift other than zero."))
    if ext(path) in FFMPEG_EXT:
        raise ToolError(translate("FileMetadata", "The date cannot be shifted in this format."))
    h, m = divmod(abs(minutes), 60)
    op = f"{'+' if minutes > 0 else '-'}=0:0:0 {h}:{m}:0"
    tags = ["AllDates"]
    if ext(path) in QT_EXT:
        tags += ["Track*Date", "Media*Date", "Keys:CreationDate"]
    return guarded(path, translate("FileMetadata", "date shift"), lambda _: et_write(path, [f"-{t}{op}" for t in tags]))


def copy_from(path, src):
    if _norm(path) == _norm(src):
        raise ToolError(translate("FileMetadata", "The source and the target are the same file."))
    if ext(path) in FFMPEG_EXT:
        raise ToolError(translate("FileMetadata", "Metadata cannot be copied into this format."))
    return guarded(path, translate("FileMetadata", "metadata copy"), lambda _: et_write(
        path, ["-tagsfromfile", src, "-all:all", "--JUMBF:all", "--Orientation", "--ICC_Profile:all", "--ThumbnailImage"]))


def remove_manifest(path):
    if not has_c2pa(path):
        return translate("FileMetadata", "The file contains no manifest.")
    return guarded(path, translate("FileMetadata", "manifest removal"), lambda _: c2pa_remove(path) or "")


def expand(paths):
    """Složky rozbalí na podporované soubory, jednotlivé soubory nechá být."""
    out = []
    for p in paths:
        if os.path.isdir(p):
            for d, dirs, files in os.walk(p):
                dirs[:] = sorted(x for x in dirs if not x.startswith("."))
                out += [os.path.join(d, f) for f in sorted(files) if ext(f) in KNOWN_EXT and not f.startswith(".~")]
        elif os.path.isfile(p):
            out.append(os.path.abspath(p))
    seen = {}
    for p in out:
        seen.setdefault(_norm(p), p)
    return list(seen.values())


def all_tags():
    return sorted(set().union(*(writable(g) for g in ("EXIF", "XMP", "IPTC", "QuickTime", "PNG", "PDF"))))
