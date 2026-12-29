"""Prepare tracks for burning: 44.1 kHz, 16-bit stereo FLAC or WAV, split into discs when needed."""
from pathlib import Path

from .. import proc
from ..deps import need
from ..text import translate
from ..util import safe
from .tags import number

CD_SECONDS = 80 * 60


def split_discs(files, tags):
    discs, used = [[]], 0
    for p in files:
        length = tags[p]["_seconds"] + 2  # 2 s gap between tracks
        if discs[-1] and used + length > CD_SECONDS:
            discs.append([])
            used = 0
        discs[-1].append(p)
        used += length
    return discs


def cd_convert(src, dest, fmt, tags):
    cmd = [need("ffmpeg"), "-y", "-v", "error", "-i", src, "-map", "0:a:0", "-map_metadata", "-1",
           "-ar", "44100", "-ac", "2"]
    if fmt == "flac":
        cmd += ["-map", "0:v?", "-c:v", "copy", "-disposition:v", "attached_pic",
                "-c:a", "flac", "-sample_fmt", "s16"]
    else:
        cmd += ["-c:a", "pcm_s16le"]
    for k, v in tags.items():
        if not k.startswith("_"):
            cmd += ["-metadata", f"{k}={v}"]
    r = proc.run(cmd + [dest])
    if r.returncode:
        raise RuntimeError(r.stderr[-300:])


def check(files, tags) -> list[dict]:
    """Problems to decide before the export: missing tags, duplicate numbers, too long."""
    out = []
    bad = [p for p in files if not all(tags[p].get(k) for k in ("title", "artist", "album"))]
    if bad:
        out.append({"key": "missing", "count": len(bad)})
    keys = [(tags[p].get("album"), number(tags[p].get("disc")), number(tags[p].get("track"))) for p in files]
    numbered = [k for k in keys if k[2]]
    if len(set(numbered)) < len(numbered):
        out.append({"key": "duplicates", "count": len(numbered) - len(set(numbered))})
    if sum(tags[p]["_seconds"] + 2 for p in files) > CD_SECONDS:
        out.append({"key": "length", "count": len(split_discs(files, tags))})
    return out


def job(spec, ctx):
    """spec: items [{path, tags}], format, base, renumber, split."""
    files = [i["path"] for i in spec["items"]]
    tags = {i["path"]: dict(i["tags"]) for i in spec["items"]}
    if spec.get("renumber"):
        for n, p in enumerate(files, 1):
            tags[p]["track"] = str(n)
    discs = split_discs(files, tags) if spec.get("split") else [files]
    albums = {tags[p].get("album", "") for p in files}
    out = Path(spec["base"]) / "cd-export" / (safe(albums.pop() if len(albums) == 1 else "mix") or "mix")
    ctx.update(dest=str(out))
    done, fmt = 0, spec["format"]
    for d, disc in enumerate(discs, 1):
        folder = out / f"disc-{d}" if len(discs) > 1 else out
        folder.mkdir(parents=True, exist_ok=True)
        for n, p in enumerate(disc, 1):
            ctx.check()
            title = safe(tags[p].get("title") or Path(p).stem) or "track"
            ctx.update(status=f"[{done + 1}/{len(files)}] {title}", progress=done / len(files) * 100)
            target = folder / f"{n:02d} - {title}.{fmt}"
            cd_convert(p, target, fmt, tags[p])
            ctx.output(target)
            done += 1
    return translate("CdExport", "Tracks prepared: {tracks}, discs: {discs}").put(tracks=done, discs=len(discs))
