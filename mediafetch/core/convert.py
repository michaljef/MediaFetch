"""General FFmpeg converter for video, audio and images. Sources are never touched."""
import json
import re
import subprocess
import time
from pathlib import Path

from . import images, proc
from .deps import need
from .text import Size, join, translate
from .util import UserError, parse_time, unique

AUDIO_IN = {".mp3", ".m4a", ".aac", ".flac", ".opus", ".ogg", ".oga", ".wav", ".wma", ".aiff", ".aif", ".mka", ".ac3"}
VIDEO_IN = {".mp4", ".mkv", ".webm", ".mov", ".avi", ".m4v", ".ts", ".m2ts", ".mpg", ".mpeg", ".wmv", ".flv", ".3gp", ".ogv", ".vob"}
IMAGE_IN = {".jpg", ".jpeg", ".jfif", ".png", ".webp", ".gif", ".bmp", ".tif", ".tiff", ".avif", ".apng", ".ico"}
ALL_IN = AUDIO_IN | VIDEO_IN | IMAGE_IN
X264 = ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "medium"]
VIDEO_OUT = {  # container -> (video args by quality, audio args)
    "mp4": (X264, ["-c:a", "aac", "-b:a", "192k"]), "mkv": (X264, ["-c:a", "aac", "-b:a", "192k"]),
    "mov": (X264, ["-c:a", "aac", "-b:a", "192k"]), "avi": (["-c:v", "mpeg4"], ["-c:a", "libmp3lame", "-b:a", "192k"]),
    "webm": (["-c:v", "libvpx-vp9", "-b:v", "0", "-row-mt", "1"], ["-c:a", "libopus", "-b:a", "128k"]),
}
CRF = {"high": {"libx264": "17", "libvpx-vp9": "24", "mpeg4": "2"}, "medium": {"libx264": "21", "libvpx-vp9": "31", "mpeg4": "4"},
       "small": {"libx264": "27", "libvpx-vp9": "38", "mpeg4": "8"}}
BITRATE = {"high": "320k", "medium": "192k", "small": "128k"}
AUDIO_OUT = {"mp3": ["-c:a", "libmp3lame", "-id3v2_version", "3"], "m4a": ["-c:a", "aac"], "aac": ["-c:a", "aac"],
             "opus": ["-c:a", "libopus"], "ogg": ["-c:a", "libvorbis"], "flac": ["-c:a", "flac"], "wav": ["-c:a", "pcm_s16le"]}
IMAGE_OUT = set(images.TARGETS)
FITS = {"mp4": {"h264", "hevc", "av1", "mpeg4", "aac", "mp3", "ac3", "alac", "opus"}, "mov": {"h264", "hevc", "mpeg4", "aac", "mp3", "prores"},
        "webm": {"vp8", "vp9", "av1", "opus", "vorbis"}}


def probe(path) -> dict:
    r = proc.run([need("ffprobe"), "-v", "error", "-of", "json", "-show_format", "-show_streams", path])
    try:
        data = json.loads(r.stdout or "{}")
    except ValueError:
        data = {}
    if not data.get("streams"):
        raise UserError(translate("Common", "The file cannot be read: {name}").put(name=Path(path).name))
    return data


def seconds(data) -> float:
    return float(data.get("format", {}).get("duration") or 0)


def describe(path) -> str:
    """One line for the file list."""
    try:
        d = probe(path)
    except UserError:
        return translate("Converter", "Unreadable file")
    from .util import clock
    parts = []
    for s in d["streams"]:
        if s["codec_type"] == "video" and not s.get("disposition", {}).get("attached_pic"):
            parts.append(f"{s.get('width')}×{s.get('height')} {s['codec_name']}")
        elif s["codec_type"] == "audio":
            parts.append(s["codec_name"])
    if seconds(d) and Path(path).suffix.lower() not in IMAGE_IN:
        parts.append(clock(seconds(d)))
    return join(" · ", [*dict.fromkeys(parts), Size(Path(path).stat().st_size)])


def command(src, dest, spec, data) -> list:
    target, quality = spec["target"], spec.get("quality", "high")
    start, end = parse_time(spec.get("start")), parse_time(spec.get("end"))
    if end is not None and end <= (start or 0):
        raise UserError(translate("Common", "The end of the cut must be later than its start."))
    cmd = [need("ffmpeg"), "-y", "-v", "error", "-nostats", "-progress", "pipe:1"]
    if start:
        cmd += ["-ss", str(start)]
    if end is not None:
        cmd += ["-t", str(end - (start or 0))]
    cmd += ["-i", src]
    streams = [s for s in data["streams"] if not s.get("disposition", {}).get("attached_pic")]
    video, audio = [s for s in streams if s["codec_type"] == "video"], [s for s in streams if s["codec_type"] == "audio"]
    if target in AUDIO_OUT:
        if not audio:
            raise UserError(translate("Converter", "The file has no audio track."))
        cmd += ["-map", "0:a:0", "-map_metadata", "0"]
        if target in ("mp3", "m4a", "flac"):  # keep the cover, but never a video stream
            cover = next((s["index"] for s in data["streams"] if s.get("disposition", {}).get("attached_pic")), None)
            if cover is not None:
                cmd += ["-map", f"0:{cover}", "-c:v", "copy" if target != "m4a" else "mjpeg", "-disposition:v", "attached_pic"]
        cmd += AUDIO_OUT[target]
        if target not in ("flac", "wav"):
            cmd += ["-b:a", BITRATE[quality] if target != "opus" else {"high": "192k", "medium": "128k", "small": "80k"}[quality]]
        return cmd + [dest]
    if not video:
        raise UserError(translate("Converter", "The file has no picture."))
    height = spec.get("height") or "source"
    scale = [f"scale=-2:'min(ih,{int(height)})'"] if height != "source" else []
    if target == "gif":
        width = {"high": 640, "medium": 480, "small": 320}[quality]
        graph = f"fps=15,scale='min(iw,{width})':-2:flags=lanczos,split[a][b];[a]palettegen[p];[b][p]paletteuse"
        return cmd + ["-map", "0:v:0", "-vf", graph, "-an", dest]
    codecs = {s["codec_name"] for s in video + audio}
    can_copy = target == "mkv" or codecs <= FITS.get(target, set())
    if spec.get("copy") and not scale:
        if not can_copy:
            raise UserError(
                translate("Converter", "Codecs {codecs} do not fit into {format} without conversion. Turn off changing the container only.").put(
                    codecs=", ".join(sorted(codecs)), format=target.upper()))
        cmd += ["-map", "0:v", "-map", "0:a?", "-c", "copy"]
        return cmd + (["-movflags", "+faststart"] if target in ("mp4", "mov") else []) + [dest]
    vargs, aargs = VIDEO_OUT[target]
    codec = vargs[1]
    cmd += ["-map", "0:v:0", "-map", "0:a?", "-map_metadata", "0", *vargs, "-q:v" if codec == "mpeg4" else "-crf", CRF[quality][codec]]
    # yuv420p needs even dimensions
    cmd += ["-vf", ",".join(scale + ["scale=trunc(iw/2)*2:trunc(ih/2)*2"]), *aargs]
    return cmd + (["-movflags", "+faststart"] if target in ("mp4", "mov") else []) + [dest]


def frame(src, dest, at):
    r = proc.run([need("ffmpeg"), "-y", "-v", "error", "-ss", str(parse_time(at) or 0), "-i", src, "-frames:v", "1", "-update", "1", dest])
    if r.returncode or not Path(dest).is_file():
        raise UserError(translate("Converter", "The frame could not be created (is the time inside the video?)."))


def run_ffmpeg(cmd, total, report):
    """Runs ffmpeg and reports progress from its machine readable output."""
    import threading
    p = proc.popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding="utf-8", errors="replace")
    errors = []
    reader = threading.Thread(target=lambda: errors.extend(p.stderr), daemon=True)
    reader.start()
    last = 0.0
    for line in p.stdout:
        key, _, value = line.strip().partition("=")
        if key == "out_time_us" and value.lstrip("-").isdigit() and total and time.time() - last > 0.2:
            last = time.time()
            report(min(int(value) / 1e6 / total, 1), None)
        elif key == "speed":
            report(None, value.strip())
    p.wait()
    reader.join(2)
    return p.returncode, "".join(errors).strip()


def job(spec, ctx):
    files = [Path(p) for p in spec["files"]]
    target, errors = spec["target"], []
    for n, src in enumerate(files):
        ctx.check()
        ctx.update(status=f"[{n + 1}/{len(files)}] {src.name}", progress=n / len(files) * 100)
        folder = Path(spec["dest"]) if spec.get("dest") else src.parent
        folder.mkdir(parents=True, exist_ok=True)
        dest = unique(folder / f"{src.stem}.{target}")
        tmp = folder / f".{dest.stem}.partial.{target}"
        try:
            if target in IMAGE_OUT and src.suffix.lower() in IMAGE_IN:
                tmp.write_bytes(images.convert(src.read_bytes(), target)[0])
            elif target in IMAGE_OUT and target != "gif":
                frame(src, tmp, spec.get("start"))
            else:
                data = probe(src)
                start, end = parse_time(spec.get("start")) or 0, parse_time(spec.get("end"))
                length = max((end if end is not None else seconds(data)) - start, 0)

                def report(fraction, speed):
                    if fraction is not None:
                        ctx.update(progress=(n + fraction) / len(files) * 100)
                    if speed:
                        ctx.update(rate=speed)
                cmd = command(src, tmp, spec, data)
                ctx.log("$ " + subprocess.list2cmdline([str(c) for c in cmd]), "ffmpeg")
                code, error = run_ffmpeg(cmd, length, report)
                ctx.check()
                if code or not tmp.is_file() or not tmp.stat().st_size:
                    raise RuntimeError(re.sub(r"\s+", " ", error)[-300:] or 
                                       translate("Converter", "FFmpeg ended with code {code}").put(code=code))
            dest = unique(dest)
            tmp.rename(dest)
            ctx.output(dest)
        except Exception as e:
            errors.append(join(": ", [src.name, str(e)]))
            ctx.log(f"{src.name}: {e}", "ffmpeg", "error")
        finally:
            tmp.unlink(missing_ok=True)
    if errors:
        raise UserError(translate("Converter", "Failed files: {failed} of {total}. {error}").put(
            failed=len(errors), total=len(files), error=errors[0]))
    return translate("Converter", "%n file(s) converted", "", len(files))
