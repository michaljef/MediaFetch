"""Video encoder built on HandBrakeCLI. FFmpeg stays responsible for everything that is not encoding."""
import json
import re
import subprocess
import threading
from functools import lru_cache
from pathlib import Path

from . import paths, proc
from .convert import VIDEO_IN, probe
from .deps import find, need
from .text import join, translate
from .util import UserError, expand, read_json, safe, unique, write_json

BASE = {"encoder": "x264", "rate_mode": "quality", "quality": 21, "bitrate": 5000, "multipass": False, "speed": "",
        "height": "source", "fps": "source", "fps_mode": "vfr", "container": "mp4", "aencoder": "av_aac", "abitrate": 160,
        "audio": "first", "subs": "none", "chapters": True, "crop": "auto", "deinterlace": False, "denoise": "off",
        "grayscale": False, "rotate": "0", "optimize": False, "preset": "", "preset_file": ""}
BUILTIN = {
    "h264": (translate("Encoder", "H.264 compatible"), {"encoder": "x264", "quality": 21}),
    "h265": (translate("Encoder", "H.265 compact"), {"encoder": "x265", "quality": 24}),
    "av1": ("AV1", {"encoder": "svt_av1", "quality": 32, "aencoder": "opus", "abitrate": 128, "container": "mkv"}),
    "hq": (translate("Encoder", "High quality"), {"encoder": "x265_10bit", "quality": 18, "abitrate": 256, "speed": "slow", "container": "mkv"}),
    "archive": (translate("Encoder", "Archiving"), {"encoder": "x265_10bit", "quality": 16, "speed": "slow", "container": "mkv", "aencoder": "copy",
                              "audio": "all", "subs": "all", "crop": "none"}),
    "web": (translate("Encoder", "Web"), {"encoder": "x264", "quality": 23, "height": "1080", "optimize": True}),
    "social": (translate("Encoder", "Social media"), {"encoder": "x264", "quality": 24, "height": "1080", "fps": "30", "fps_mode": "pfr", "optimize": True}),
}
HARDWARE = {"nvenc": "NVIDIA NVENC", "qsv": "Intel Quick Sync", "vce": "AMD AMF", "vt": "Apple VideoToolbox", "mf": "Media Foundation"}
MUX = {"mp4": "av_mp4", "mkv": "av_mkv", "webm": "av_webm"}
CUSTOM = paths.DATA / "profiles.json"


# ---- capabilities reported by HandBrake itself

@lru_cache(maxsize=4)
def _help(exe):
    return proc.run([exe, "--help"], timeout=60).stdout


def _choices(option) -> list[str]:
    exe = find("HandBrakeCLI")
    if not exe:
        return []
    m = re.search(rf"--{option} <string>[^\n]*\n((?:\s{{20,}}[\w:]+\s*\n)+)", _help(exe))
    return m[1].split() if m else []


def encoders() -> list[dict]:
    """HandBrake lists only what this build and this hardware can really use."""
    names = [e for e in _choices("encoder") if e not in ("mpeg4", "mpeg2", "theora", "VP8", "ffv1")]
    out = []
    for e in names:
        hw = next((label for key, label in HARDWARE.items() if e.startswith(key + "_")), "")
        out.append({"id": e, "label": f"{e} · {hw}" if hw else e, "hw": bool(hw)})
    return out


def audio_encoders() -> list[str]:
    wanted = ("av_aac", "opus", "mp3", "ac3", "eac3", "flac16", "flac24", "copy")
    have = _choices("aencoder")
    return [e for e in wanted if e in have]


@lru_cache(maxsize=16)
def speeds(encoder) -> tuple:
    exe = find("HandBrakeCLI")
    if not exe or not re.fullmatch(r"\w+", encoder):
        return ()
    r = proc.run([exe, "--encoder-preset-list", encoder], timeout=30)
    return tuple(l.strip() for l in (r.stdout + "\n" + r.stderr).splitlines() if re.fullmatch(r"\s{4,}[\w-]+\s*", l))


@lru_cache(maxsize=2)
def _presets(exe) -> tuple:
    r = proc.run([exe, "--preset-list"], timeout=60)
    return tuple(m.strip() for m in re.findall(r"^ {4}(\S.*)$", r.stderr + "\n" + r.stdout, re.M))


def presets() -> list[str]:
    exe = find("HandBrakeCLI")
    return list(_presets(exe)) if exe else []


# ---- profiles

def profiles() -> list[dict]:
    out = [{"id": k, "name": name, "builtin": True, "settings": {**BASE, **s}} for k, (name, s) in BUILTIN.items()]
    return out + [{"id": k, "name": p["name"], "builtin": False, "settings": {**BASE, **p["settings"]}}
                  for k, p in read_json(CUSTOM, {}).items()]


def profile(key) -> dict:
    found = next((p for p in profiles() if p["id"] == key), None)
    if not found:
        raise UserError(translate("Encoder", "The encoding profile no longer exists."))
    return found


def save_profile(name, settings) -> str:
    name = name.strip()
    if not name:
        raise UserError(translate("Encoder", "Enter a profile name."))
    data = read_json(CUSTOM, {})
    key = "user-" + (re.sub(r"\W+", "-", name.lower()).strip("-") or "profil")
    data[key] = {"name": name, "settings": {k: settings[k] for k in BASE if k in settings}}
    write_json(CUSTOM, data)
    return key


def delete_profile(key):
    data = read_json(CUSTOM, {})
    data.pop(key, None)
    write_json(CUSTOM, data)


def export_profile(key, target):
    p = profile(key)
    write_json(target, {"mediafetch_profile": 1, "name": p["name"], "settings": p["settings"]})


def import_profile(path) -> str:
    """Our own export or a preset file exported from the HandBrake GUI."""
    data = read_json(path, {})
    if data.get("mediafetch_profile"):
        settings = {k: v for k, v in data.get("settings", {}).items() if k in BASE and isinstance(v, type(BASE[k]))}
        settings.update(preset="", preset_file="")
        return save_profile(str(data.get("name") or Path(path).stem), settings)
    names = []

    def walk(items):
        for i in items or []:
            walk(i["ChildrenArray"]) if i.get("Folder") else names.append(i.get("PresetName"))
    walk(data.get("PresetList"))
    if not [n for n in names if n]:
        raise UserError(translate("Encoder", "The file contains neither a MediaFetch profile nor a HandBrake preset."))
    paths.PROFILES.mkdir(parents=True, exist_ok=True)
    copy = unique(paths.PROFILES / f"{safe(Path(path).stem)}.json")
    copy.write_bytes(Path(path).read_bytes())
    return [save_profile(n, {**BASE, "preset": n, "preset_file": str(copy)}) for n in names if n][0]


# ---- encoding

def command(src, dest, s, tracks) -> list[str]:
    """Arguments only, never a shell string."""
    cmd = [need("HandBrakeCLI"), "--json", "-i", str(src), "-o", str(dest)]
    if s["preset"]:
        if s["preset_file"]:
            cmd += ["--preset-import-file", s["preset_file"]]
        return cmd + ["-Z", s["preset"], "-f", MUX[s["container"]]]
    available = [e["id"] for e in encoders()]
    if s["encoder"] not in available:
        raise UserError(
            translate("Encoder", "The encoder {encoder} is not available on this computer. Choose another, for example x264.").put(
                encoder=s["encoder"]))
    cmd += ["-f", MUX[s["container"]], "-e", s["encoder"]]
    if s["rate_mode"] == "quality":
        cmd += ["-q", str(s["quality"])]
    else:
        cmd += ["-b", str(int(s["bitrate"]))] + (["--multi-pass"] if s["multipass"] else [])
    if s["speed"] and s["speed"] in speeds(s["encoder"]):
        cmd += ["--encoder-preset", s["speed"]]
    if s["height"] != "source":
        cmd += ["--maxHeight", str(int(s["height"])), "--maxWidth", str(int(s["height"]) * 4)]
    if s["fps"] != "source":
        cmd += ["-r", str(s["fps"]), f"--{s['fps_mode'] if s['fps_mode'] in ('cfr', 'pfr') else 'pfr'}"]
    else:
        cmd += ["--cfr" if s["fps_mode"] == "cfr" else "--vfr"]
    audio, subs = tracks
    chosen = {"none": [], "first": audio[:1], "all": audio}.get(s["audio"])
    if chosen is None:  # explicit list "1,3"
        chosen = [int(x) for x in re.findall(r"\d+", s["audio"]) if int(x) in audio]
    if chosen:
        cmd += ["-a", ",".join(map(str, chosen)), "-E", ",".join([s["aencoder"]] * len(chosen))]
        if s["aencoder"] == "copy":
            cmd += ["--audio-fallback", "opus" if s["container"] == "webm" else "av_aac"]
        elif not s["aencoder"].startswith("flac"):
            cmd += ["-B", ",".join([str(int(s["abitrate"]))] * len(chosen))]
    else:
        cmd += ["-a", "none"]
    if s["subs"] == "all" and subs:
        cmd += ["-s", ",".join(map(str, subs))]
    elif s["subs"] == "burn" and subs:
        cmd += ["-s", "1", "--subtitle-burned"]
    cmd += ["--markers" if s["chapters"] else "--no-markers"]
    if s["crop"] == "none":
        cmd += ["--crop-mode", "none"]
    elif re.fullmatch(r"\d+:\d+:\d+:\d+", s["crop"]):
        cmd += ["--crop-mode", "custom", "--crop", s["crop"]]
    else:
        cmd += ["--crop-mode", "auto"]
    if s["deinterlace"]:
        cmd += ["--comb-detect", "--decomb"]
    if s["denoise"] in ("light", "medium", "strong"):
        cmd += [f"--nlmeans={s['denoise']}"]
    if s["grayscale"]:
        cmd += ["--grayscale"]
    if str(s["rotate"]) in ("90", "180", "270"):
        cmd += [f"--rotate=angle={s['rotate']}:hflip=0"]
    if s["optimize"] and s["container"] == "mp4":
        cmd += ["--optimize"]
    return cmd


def progress_blocks(stream):
    """HandBrake --json prints 'Progress: {' ... '}' blocks; everything else is ignored."""
    block = None
    for line in stream:
        if block is None:
            if line.startswith("Progress: {"):
                block = ["{"]
            continue
        block.append(line)
        if line.startswith("}"):
            try:
                yield json.loads("".join(block))
            except ValueError:
                pass
            block = None


def add_jobs(queue, inputs, key, dest="", recursive=True, keep_tree=False, skip_existing=True, template="", overrides=None) -> int:
    """One queue job per file. Folder structure is kept only on request."""
    p, count = profile(key), 0
    for root in map(Path, inputs):
        for src in expand([root], VIDEO_IN, recursive):
            folder = Path(dest) if dest else src.parent
            if dest and keep_tree and root.is_dir():
                folder = folder / root.name / src.parent.relative_to(root)
            queue.add("encode", src.name, {"input": str(src), "profile": key, "dest": str(folder), "skip": skip_existing,
                                           "template": template, "settings": (overrides or {}).get(str(src))},
                      platform=p["name"], dest=str(folder))
            count += 1
    return count


def job(spec, ctx):
    src, p = Path(spec["input"]), profile(spec["profile"])
    s = {**p["settings"], **(spec.get("settings") or {})}
    if not src.is_file():
        raise UserError(translate("Encoder", "The source file no longer exists."))
    folder = Path(spec.get("dest") or src.parent)
    folder.mkdir(parents=True, exist_ok=True)
    data = probe(src)
    kinds = [x["codec_type"] for x in data["streams"]]
    tracks = [list(range(1, kinds.count(k) + 1)) for k in ("audio", "subtitle")]
    name = (spec.get("template") or "{name} [{profile}]").replace("{name}", src.stem).replace("{profile}", p["name"]) \
        .replace("{encoder}", s["encoder"]).replace("{height}", str(s["height"]))
    dest = folder / f"{safe(name) or src.stem}.{s['container']}"
    if dest.exists() and dest.resolve() != src.resolve() and spec.get("skip"):
        ctx.output(dest)
        return translate("Encoder", "Skipped, the output already exists")
    dest = unique(dest)  # this also protects the source file
    tmp = folder / f".{dest.stem}.partial.{s['container']}"
    cmd = command(src, tmp, s, tracks)
    ctx.update(status=s["preset"] or s["encoder"], dest=str(folder), platform=p["name"])
    ctx.log(f"Source: {src}\nTarget: {dest}\nProfile: {p['name']}, encoder: {s['preset'] or s['encoder']}\n$ {subprocess.list2cmdline(cmd)}",
            "handbrake")
    try:
        process = proc.popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding="utf-8", errors="replace")
        diagnostics = []
        reader = threading.Thread(target=lambda: diagnostics.extend(process.stderr), daemon=True)
        reader.start()
        error = 0
        for b in progress_blocks(process.stdout):
            if b.get("State") == "WORKING":
                w = b["Working"]
                part = (w.get("Pass", 1) - 1 + w.get("Progress", 0)) / max(w.get("PassCount", 1), 1)
                ctx.update(progress=min(part * 100, 99.9), rate=f"{w['Rate']:.0f} fps" if w.get("Rate") else "",
                           eta=w["ETASeconds"] if w.get("ETASeconds") else -1)
            elif b.get("State") == "WORKDONE":
                error = b.get("WorkDone", {}).get("Error", 0)
        process.wait()
        reader.join(3)
        ctx.log("".join(diagnostics[-60:]), "handbrake")
        ctx.check()
        if process.returncode or error or not tmp.is_file() or not tmp.stat().st_size:
            why = next((l.strip() for l in reversed(diagnostics) if re.search(r"error|fail|invalid", l, re.I)), "")
            raise RuntimeError(join(" ", [
                translate("Encoder", "HandBrake ended with code {code}.").put(code=process.returncode or error), why]))
        probe(tmp)  # readable?
        dest = unique(dest)
        tmp.rename(dest)
    finally:
        for _ in range(20):  # a killed encoder releases the file a moment later
            try:
                tmp.unlink(missing_ok=True)
                break
            except PermissionError:
                threading.Event().wait(0.1)
    ctx.output(dest)
    before, after = src.stat().st_size, dest.stat().st_size
    return translate("Encoder", "Size change: {percent} %").put(percent=f"{(after / before - 1) * 100:+.0f}")
