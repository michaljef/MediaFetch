"""Reading and writing audio tags and covers."""
import base64
import json
import os
import re
import tempfile
from pathlib import Path

from mutagen.flac import FLAC, Picture
from mutagen.id3 import APIC, ID3, ID3NoHeaderError
from mutagen.mp4 import MP4, MP4Cover
from mutagen.oggopus import OggOpus
from mutagen.oggvorbis import OggVorbis
from PIL import Image, ImageOps

from .. import proc
from ..deps import need
from ..text import join, translate
from ..util import safe

FIELDS = ("title", "artist", "album_artist", "album", "date", "genre", "track", "disc", "comment")
CODECS = {".mp3": ["libmp3lame", "-q:a", "0"], ".m4a": ["aac", "-b:a", "256k"], ".flac": ["flac"],
          ".wav": ["pcm_s16le"], ".opus": ["libopus", "-b:a", "160k"], ".ogg": ["libvorbis", "-q:a", "6"]}


def probe(path):
    r = proc.run([need("ffprobe"), "-v", "error", "-show_entries",
                  "format=duration:format_tags:stream_tags", "-of", "json", path])
    return json.loads(r.stdout or "{}")


def read_tags(path):
    data, tags = probe(path), {}
    for part in data.get("streams", [])[:1] + [data.get("format", {})]:
        tags.update({k.lower(): v for k, v in part.get("tags", {}).items()})
    tags["_seconds"] = float(data.get("format", {}).get("duration", 0))
    return tags


def number(value):
    m = re.match(r"\d+", str(value or ""))
    return int(m.group()) if m else 0


def sort_tracks(paths, tags):
    """Album/disc/track order when every file has a track number, else keep import order."""
    if not all(number(tags[p].get("track")) for p in paths):
        return list(paths)
    return sorted(paths, key=lambda p: (tags[p].get("album", "").lower(),
                                        number(tags[p].get("disc")), number(tags[p]["track"])))


def embedded_cover(path, size=None):
    """PNG bytes of the embedded cover, or b'' when there is none."""
    cmd = [need("ffmpeg"), "-v", "error", "-i", path, "-an", "-frames:v", "1"]
    if size:
        cmd += ["-vf", f"scale={size}:{size}:force_original_aspect_ratio=decrease"]
    return proc.run(cmd + ["-f", "image2pipe", "-c:v", "png", "-"], text=False).stdout


def prepare_cover(src, mode="crop", dest=None, size=1000):
    """Any image -> square RGB baseline JPEG."""
    with Image.open(src) as im:
        im = ImageOps.exif_transpose(im).convert("RGBA")
    flat = Image.new("RGB", im.size, "white")
    flat.paste(im, mask=im.getchannel("A"))
    side = min(size, min(flat.size) if mode == "crop" else max(flat.size))
    fit = ImageOps.fit if mode == "crop" else ImageOps.pad
    out = fit(flat, (side, side), Image.LANCZOS)
    if dest is None:
        fd, dest = tempfile.mkstemp(suffix=".jpg")
        os.close(fd)
    out.save(dest, "JPEG", quality=90, progressive=False)
    return dest


def set_cover(path, jpg):
    """Embed the JPEG with mutagen in the standard place for each format."""
    path = Path(path)
    data, ext = Path(jpg).read_bytes(), path.suffix.lower()
    pic = Picture()
    pic.data, pic.type, pic.mime = data, 3, "image/jpeg"
    if ext == ".mp3":
        try:
            f = ID3(path)
        except ID3NoHeaderError:
            f = ID3()
        f.delall("APIC")
        f.add(APIC(encoding=0, mime="image/jpeg", type=3, desc="", data=data))
        return f.save(path, v2_version=3)
    if ext in (".m4a", ".mp4"):
        f = MP4(path)
        f["covr"] = [MP4Cover(data, imageformat=MP4Cover.FORMAT_JPEG)]
    elif ext == ".flac":
        f = FLAC(path)
        f.clear_pictures()
        f.add_picture(pic)
    elif ext in (".opus", ".ogg"):
        f = (OggOpus if ext == ".opus" else OggVorbis)(path)
        f["metadata_block_picture"] = [base64.b64encode(pic.write()).decode()]
    else:
        return
    f.save()


def refresh_explorer(path):
    """Tell Windows Explorer to drop its cached thumbnail."""
    if os.name == "nt":
        import ctypes
        ctypes.windll.shell32.SHChangeNotify(0x2000, 0x0005, ctypes.c_wchar_p(str(path)), None)


def write_tags(path, tags, cover, dest):
    """Rewrite tags without touching the audio. Goes through a temporary file, so a crash is harmless."""
    path, dest = Path(path), Path(dest)
    ext = path.suffix.lower()
    ogg = {".opus": OggOpus, ".ogg": OggVorbis}.get(ext)
    pictures = list(ogg(path).get("metadata_block_picture", [])) if ogg else []
    fd, tmp = tempfile.mkstemp(suffix=ext, dir=dest.parent)
    os.close(fd)
    cmd = [need("ffmpeg"), "-y", "-v", "error", "-i", path, "-map", "0:a", "-c", "copy"]
    if not ogg and ext != ".wav":
        cmd += ["-map", "0:v?", "-disposition:v", "attached_pic"]
    cmd += ["-map_metadata", "0"]
    flag = "-metadata:s:a:0" if ogg else "-metadata"
    for k, v in tags.items():
        cmd += [flag, f"{k}={v}"]
    if ext == ".mp3":
        cmd += ["-id3v2_version", "3"]
    try:
        r = proc.run(cmd + [tmp])
        if r.returncode:
            raise RuntimeError(r.stderr.strip()[-400:])
        if ogg and pictures:
            f = ogg(tmp)
            f["metadata_block_picture"] = pictures
            f.save()
        if cover:
            set_cover(tmp, cover)
        os.replace(tmp, dest)
        refresh_explorer(dest)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def transcode(src, dest):
    r = proc.run([need("ffmpeg"), "-y", "-v", "error", "-i", src, "-map", "0:a:0",
                  "-map_metadata", "-1", "-c:a", *CODECS[dest.suffix], dest])
    if r.returncode:
        raise RuntimeError(r.stderr[-300:])


def convert_and_tag(src, tags, jpg, dest):
    merged = {k: v for k, v in read_tags(src).items() if k in FIELDS}
    merged.update(tags)
    with tempfile.TemporaryDirectory() as tmp:
        audio = Path(tmp) / f"audio{dest.suffix}"
        transcode(src, audio)
        old = embedded_cover(src)
        if not jpg and old:
            (Path(tmp) / "old.png").write_bytes(old)
            jpg = prepare_cover(Path(tmp) / "old.png", "pad", Path(tmp) / "old.jpg")
        write_tags(audio, merged, jpg, dest)


def target_path(src, base, album, used):
    folder = Path(base) / "edited" / (safe(album or "") or "individually")
    folder.mkdir(parents=True, exist_ok=True)
    dest, n = folder / src.name, 2
    while dest in used:  # two sources with the same name in one run
        dest, n = folder / f"{src.stem} ({n}){src.suffix}", n + 1
    used.add(dest)
    return dest


def save_job(spec, ctx):
    """Tag editor. Empty fields leave the old value alone; originals stay unless 'overwrite' is set."""
    files = [Path(p) for p in spec["files"]]
    base = {k: v.strip() for k, v in spec["tags"].items() if v.strip()}
    if len(files) > 1:
        base.pop("title", None)
        base.pop("track", None)
    overwrite, to, used, errors = spec["overwrite"], spec["to"], set(), []
    jpg = prepare_cover(spec["cover"], spec["fit"]) if spec.get("cover") else ""
    try:
        for n, p in enumerate(files, 1):
            ctx.check()
            ctx.update(status=f"[{n}/{len(files)}] {p.name}", progress=(n - 1) / len(files) * 100)
            tags = dict(base)
            if spec["number"]:
                tags["track"] = str(n)
            if spec["from_name"]:
                tags["title"] = p.stem
            tags.update(spec["overrides"].get(str(p), {}))
            try:
                album = (tags.get("album") or read_tags(p).get("album")) if spec["by_album"] else ""
                ext = p.suffix.lower() if to == "keep" else f".{to}"
                dest = p.with_suffix(ext) if overwrite else target_path(p.with_suffix(ext), spec["base"], album, used)
                if overwrite and ext != p.suffix.lower() and dest.exists():
                    raise FileExistsError(translate("TagEditor", "{name} already exists").put(name=dest.name))
                if ext == p.suffix.lower():
                    write_tags(p, tags, jpg, dest)
                else:
                    convert_and_tag(p, tags, jpg, dest)
                ctx.output(dest)
                ctx.log(f"Saved: {dest}", "metadata")
            except Exception as e:
                errors.append(join(": ", [p.name, str(e)]))
                ctx.log(f"{p.name}: {e}", "metadata", "error")
    finally:
        if jpg:
            os.remove(jpg)
    if errors:
        raise RuntimeError(
            translate("TagEditor", "Files not saved: {failed} of {total}. First error: {error}").put(
                failed=len(errors), total=len(files), error=errors[0]))
    return translate("TagEditor", "%n file(s) saved", "", len(files))
