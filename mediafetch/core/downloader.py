"""Download jobs: 'media' (general) and 'audio' (library). Both build options for the same yt-dlp run."""
import optparse
import re
import shlex
import tempfile
import urllib.request
from pathlib import Path

from . import deps, net, ytdlp
from .audio import AUDIO, tags as audio_tags
from .audio.organizer import OUTTMPL, Session, step
from .extractor import Logger, common, explain
from .jobs import DOWNLOADING, PROCESSING, Stopped
from .text import join, translate
from .util import UserError, parse_rate, parse_time, safe

SPONSOR = ["sponsor", "selfpromo", "interaction", "intro", "outro", "preview", "music_offtopic"]
PROFILES = {  # audio library presets; "custom" keeps the user's own values
    "original": {"afmt": "best", "abr": "auto"}, "portable": {"afmt": "mp3", "abr": "192"},
    "archival": {"afmt": "best", "abr": "auto", "meta": True, "cover": True}, "cd": {"afmt": "wav", "abr": "auto"},
}
# options that run programs, read other files or belong to the application
BLOCKED = re.compile(r"--(exec|netrc|config|ignore-config|downloader|external-downloader|ffmpeg-location|plugin|cookies|user|pass|"
                     r"video-pass|ap-|client-cert|output|paths|batch|load-info|update|print-to-file|alias|preset-alias|no-exec|"
                     r"enable-file-urls|js-runtimes|remote-components|cache-dir|twofactor)|-[oPaUupn2]($|[^-])")


def custom_args(text: str) -> dict:
    """Extra yt-dlp arguments -> options that differ from the defaults."""
    args = shlex.split(text or "", posix=True)
    if not args:
        return {}
    for a in args:
        if BLOCKED.match(a):
            raise UserError(translate("Downloader", "The argument {argument} cannot be used here for safety reasons.").put(argument=a))
        if re.match(r"\w+://", a):
            raise UserError(translate("Downloader", "Links do not belong in the extra arguments."))
    parse = ytdlp.module().parse_options
    try:
        base, new = parse(["--ignore-config"]).ydl_opts, parse(["--ignore-config", *args]).ydl_opts
    except (SystemExit, optparse.OptParseError):
        raise UserError(translate("Downloader", "yt-dlp does not understand the extra arguments. Check them.")) from None
    return {k: v for k, v in new.items() if k != "postprocessors" and repr(v) != repr(base.get(k))}


def metadata_steps(c):
    parser = ytdlp.module().postprocessor.metadataparser.MetadataParserPP
    return {"key": "MetadataParser", "when": "pre_process", "actions": [
        (parser.Actions.INTERPRET, "%(release_year|)s", r"(?P<meta_date>\d{4})"),
        (parser.Actions.INTERPRET, "%(artists.0|)s", r"(?P<meta_album_artist>.+)")]}


def audio_opts(c) -> dict:
    """Same options as the original application, plus the profiles."""
    pps, opts, wav = [], {}, c["afmt"] == "wav"
    cover = c["cover"] and not wav  # WAV cannot hold a picture
    if c["meta"]:
        pps.append(metadata_steps(c))
    if cover:
        opts["writethumbnail"] = True
        pps.append({"key": "FFmpegThumbnailsConvertor", "format": "png", "when": "before_dl"})
        if c["square"]:
            opts["postprocessor_args"] = {"thumbnailsconvertor+ffmpeg_o": ["-vf", "crop='min(iw,ih)':'min(iw,ih)'"]}
    opts["format"] = "ba[acodec=flac]/ba[acodec=alac]/ba[ext=wav]/ba/b" if c.get("profile") == "archival" else "bestaudio/best"
    pp = {"key": "FFmpegExtractAudio", "preferredcodec": c["afmt"]}
    if c["abr"] != "auto":
        pp["preferredquality"] = c["abr"]
    if wav:
        opts["postprocessor_args"] = {"extractaudio+ffmpeg_o": ["-ar", "44100", "-ac", "2", "-sample_fmt", "s16"]}
    pps.append(pp)
    if c["meta"]:
        pps.append({"key": "FFmpegMetadata", "add_metadata": True, "add_chapters": True})
    if cover:
        pps.append({"key": "EmbedThumbnail"})
    opts["postprocessors"] = pps
    return opts


def video_format(c) -> str:
    if c.get("format_id"):
        return c["format_id"]
    h = "" if c["height"] == "best" else f"[height<={int(c['height'])}]"
    lang = c.get("audio_lang") or "default"
    if lang == "__all__" and c.get("audio_ids"):
        ids = "+".join(i for i in c["audio_ids"] if re.fullmatch(r"[\w.-]+", i))
        return f"bv*{h}+{ids}/bv*{h}+ba/b{h}"
    if lang not in ("default", "__all__"):
        return f"bv*{h}+ba[language={lang}]/bv*{h}+ba/b{h}"
    return f"bv*{h}+ba/b{h}"


def media_opts(c) -> dict:
    mode, pps, opts = c["mode"], [], {}
    video, audio, box = mode == "video", mode == "audio", c["container"]
    wav = audio and c["afmt"] == "wav"
    embed_cover = c["cover"] and not wav and not (video and box in ("webm", "avi"))
    if mode == "other":
        opts["skip_download"], embed_cover = True, False
    if c["meta"] and mode != "other":
        pps.append(metadata_steps(c))
    if c["sponsorblock"] and mode != "other":
        pps.append({"key": "SponsorBlock", "categories": SPONSOR, "when": "after_filter"})
    # subtitles
    if c["subs"]:
        opts.update(writesubtitles=True, writeautomaticsub=c["sub_auto"], subtitlesformat="best",
                    subtitleslangs=[x.strip() for x in c["sub_langs"].split(",") if x.strip()] or ["all"])
        if c["sub_format"] != "best":
            opts["subtitlesformat"] = f"{c['sub_format']}/best"
            pps.append({"key": "FFmpegSubtitlesConvertor", "format": c["sub_format"], "when": "before_dl"})
    # thumbnails
    if c["thumb"] or embed_cover:
        opts["writethumbnail"] = True
        wanted = c["thumb_format"] if c["thumb"] else "png"
        if wanted != "original":
            pps.append({"key": "FFmpegThumbnailsConvertor", "format": wanted, "when": "before_dl"})
    opts.update(writedescription=c["description"], writeinfojson=c["infojson"] or c["comments"], getcomments=c["comments"])
    if audio:
        lang = c.get("audio_lang") or "default"
        opts["format"] = c.get("format_id") or (f"ba[language={lang}]/ba/b" if lang not in ("default", "__all__") else "ba/b")
        pp = {"key": "FFmpegExtractAudio", "preferredcodec": c["afmt"]}
        if c["abr"] != "auto":
            pp["preferredquality"] = c["abr"]
        pps.append(pp)
    elif video:
        opts["format"] = video_format(c)
        opts["allow_multiple_audio_streams"] = c.get("audio_lang") == "__all__" or c.get("format_id", "").count("+") > 1
        if c["vcodec"] != "auto":
            opts["format_sort"] = [f"vcodec:{c['vcodec']}", "res", "fps"]
        elif box == "mp4":  # H.264 + AAC also plays in Discord
            opts["format_sort"] = ["res", "fps", "vcodec:h264", "acodec:aac"]
        elif box == "webm":
            opts["format_sort"] = ["res", "fps", "vcodec:vp9", "acodec:opus"]
        if box != "auto":
            opts["merge_output_format"] = box if box in ("mp4", "mkv", "webm", "mov") else "mkv"
            pps.append({"key": "FFmpegVideoRemuxer" if box in ("mp4", "mkv") else "FFmpegVideoConvertor", "preferedformat": box})
        if c["subs"] and c["sub_embed"] and box != "avi":
            pps.append({"key": "FFmpegEmbedSubtitle", "already_have_subtitle": True})
    start, end = parse_time(c.get("start")), parse_time(c.get("end"))
    if mode != "other" and (start is not None or end is not None):
        if end is not None and end <= (start or 0):
            raise UserError(translate("Common", "The end of the cut must be later than its start."))
        opts["download_ranges"] = ytdlp.module().utils.download_range_func([], [(start or 0, end or float("inf"))])
        opts["force_keyframes_at_cuts"] = True
    if c["sponsorblock"] and mode != "other":
        pps.append({"key": "ModifyChapters", "remove_sponsor_segments": SPONSOR})
    if mode != "other" and (c["meta"] or c["chapters"] or c.get("audio_lang") == "__all__"):
        pps.append({"key": "FFmpegMetadata", "add_metadata": c["meta"] or c.get("audio_lang") == "__all__",
                    "add_chapters": c["chapters"]})
    if embed_cover:
        pps.append({"key": "EmbedThumbnail", "already_have_thumbnail": c["thumb"]})
    opts["postprocessors"] = pps
    return opts


# ---- metadata chosen before the download

def override(info: dict, table: dict) -> dict:
    """Apply user metadata. '*' is shared by the whole job, an ID addresses one playlist item."""
    values = {k: str(v).strip() for part in (table.get("*", {}), table.get(str(info.get("id")), {}))
              for k, v in part.items() if str(v).strip()}
    for key, value in values.items():
        info[f"meta_{key}"] = value
    if "title" in values:
        info["title"] = info["track"] = values["title"]
    if "artist" in values:
        info["artist"], info["artists"] = values["artist"], [values["artist"]]
        info.setdefault("meta_album_artist", values.get("album_artist") or values["artist"])
    if "album" in values:
        info["album"] = values["album"]
        info.pop("mt_album_source", None)
    return values


def custom_cover(source: str, mode: str, folder: str) -> str:
    """Local file or URL -> square JPEG in folder."""
    if re.match(r"https?://", source):
        with urllib.request.urlopen(urllib.request.Request(source, headers=net.AGENT), timeout=30) as r:
            raw = Path(folder) / "cover.bin"
            raw.write_bytes(r.read(40 << 20))
        source = str(raw)
    if not Path(source).is_file():
        raise UserError(translate("Downloader", "The custom cover does not exist."))
    return audio_tags.prepare_cover(source, mode, str(Path(folder) / "cover.jpg"))


# ---- the run

def media_job(c, ctx):
    config = ctx.queue.config
    c = {**config.data["media"], **c}
    base = Path(c.get("dest") or config["video_dir"])
    other = c["mode"] == "other"
    if other and not any(c[k] for k in ("thumb", "subs", "description", "infojson", "comments")):
        raise UserError(translate("Downloader", "Choose at least one thing to save."))
    session_cfg = {"layout": "media", "mode": "Audio" if c["mode"] == "audio" else "Video", "afmt": c["afmt"], "abr": c["abr"],
                   "res": c["height"], "vfmt": "best" if c["container"] == "auto" else c["container"], "cover": False,
                   "force": c.get("force", False), "items": c.get("items", ""),
                   "special": bool(c.get("format_id") or c.get("start") or c.get("end") or c["sponsorblock"]
                                   or c.get("audio_lang", "default") != "default")}
    result = run(c, ctx, media_opts(c), base, None if other else session_cfg, custom_args(c["args"]))
    if c["encode_profile"] and c["mode"] == "video":
        videos = [p for p in ctx.job.outputs if Path(p).suffix.lower() not in AUDIO]
        for path in videos:
            ctx.queue.add("encode", Path(path).name, {"input": path, "profile": c["encode_profile"], "dest": ""}, dest=str(Path(path).parent))
    return result


def audio_job(c, ctx):
    config = ctx.queue.config
    c = {**config.data["audio"], **c}
    c.update(PROFILES.get(c["profile"], {}))
    base = Path(config["audio_dir"]) / "downloaded"
    cfg = {**c, "layout": "library", "mode": "Audio", "res": "best", "vfmt": "best", "url": c["url"]}
    return run(c, ctx, audio_opts(c), base, cfg, {})


def run(c, ctx, opts, base, session_cfg, extra):
    deps.need("ffmpeg")
    config, logger = ctx.queue.config, Logger(ctx.check)
    table = c.get("overrides") or {}
    count = {"total": 0, "n": 0, "new": 0, "existing": set(), "parts": 1, "part": 0, "files": set()}
    base.mkdir(parents=True, exist_ok=True)
    ctx.update(dest=str(base))

    def overall(fraction):
        total = max(count["total"], 1)
        return min(99.9, (max(count["n"] - 1, 0) + (count["part"] + fraction) / max(count["parts"], 1)) / total * 100)

    def progress(d):
        ctx.check()
        if d["status"] == "finished":
            count["files"].add(d.get("filename"))
            count["part"] = min(count["part"] + 1, count["parts"])
            return ctx.update(progress=overall(0), speed=0)
        total, done = d.get("total_bytes") or d.get("total_bytes_estimate") or 0, d.get("downloaded_bytes") or 0
        fraction = done / total if total else (d.get("fragment_index") or 0) / (d.get("fragment_count") or 1)
        ctx.update(state=DOWNLOADING, progress=overall(min(fraction, 1)), done=int(done), total=int(total),
                   speed=d.get("speed") or 0, eta=int(d["eta"]) if d.get("eta") is not None else -1)

    def processing(d):
        ctx.check()
        if d["status"] == "started" and count["files"]:
            ctx.update(state=PROCESSING, speed=0, eta=-1)

    def match(info, *, incomplete=False):
        ctx.check()
        if incomplete is True:
            return None
        count["total"] = max(count["total"], info.get("n_entries") or 1)
        count["n"], count["part"], count["parts"] = info.get("playlist_autonumber") or 1, 0, 1
        prefix = f"[{count['n']}/{count['total']}] " if count["total"] > 1 else ""
        ctx.update(status=prefix + (info.get("title") or ""), platform=info.get("extractor_key") or ctx.job.platform,
                   progress=overall(0))
        if ctx.job.title == c["url"]:
            ctx.update(title=info.get("playlist_title") or info.get("title") or c["url"], thumb=info.get("thumbnail") or "")
        override(info, table)
        reason = session.skip_existing(info, incomplete=incomplete) if session else None
        if reason:
            count["existing"].add(count["n"])
        return reason

    def before(info):
        override(info, table)
        count["parts"] = len(info.get("requested_formats") or [1])

    def after(info):
        path = info.get("filepath")
        if cover and path:
            try:
                attach_cover(Path(path), cover)
            except Exception as e:
                ctx.log(f"Cover not embedded: {e}", "metadata", "error")

    session = Session(base, session_cfg, ctx) if session_cfg else None
    if c.get("rename"):
        name = safe(c["rename"]).replace("%", "%%")
        template = f"%(mt_group|)s/%(mt_folder|)s/%(playlist_index&{{}} - |)s{name}%(mt_suffix|)s.%(ext)s"
    elif c.get("template"):
        template = c["template"]
        if Path(template).is_absolute() or ".." in Path(template).parts:
            raise UserError(translate("Downloader", "The name template must stay inside the target folder."))
    else:
        template = OUTTMPL if session else "extras/%(playlist_title|)s/%(title).150s [%(id)s].%(ext)s"
    opts = {**common(config.auth(), logger), **opts, "paths": {"home": str(base)}, "outtmpl": template,
            "noplaylist": not c.get("playlist", False), "ignoreerrors": "only_download", "windowsfilenames": True,
            "allow_playlist_files": False, "progress_hooks": [progress], "postprocessor_hooks": [processing],
            "match_filter": match, "retries": 5, "fragment_retries": 5, "concurrent_fragment_downloads": 4}
    opts["post_hooks"] = [lambda _path: count.update(new=count["new"] + 1)]
    rate = parse_rate(config["rate_limit"])
    if rate:
        opts["ratelimit"] = rate // max(1, config["max_downloads"])
    if c.get("items", "").strip():
        opts["playlist_items"] = c["items"].strip()
    if c.get("force"):
        opts["overwrites"] = True
    opts.update(extra)
    with tempfile.TemporaryDirectory() as tmp:
        cover = custom_cover(c["custom_cover"], "crop", tmp) if c.get("custom_cover") else ""
        try:
            with ytdlp.module().YoutubeDL(opts) as ydl:
                ydl.add_post_processor(step(before), when="after_filter")
                ydl.add_post_processor(step(after), when="after_move")
                if session:  # last, so the index stores the final file size
                    session.attach(ydl)
                ydl.download([c["url"]])
        except Stopped:
            raise
        except Exception as e:
            ctx.check()
            raise UserError(explain(e)) from e
        finally:
            if session:
                session.write()
    ctx.check()
    existing, new = len(count["existing"]), count["new"]
    if session is None:
        if logger.errors and not count["n"]:
            raise UserError(explain(logger.errors[-1]))
        return translate("Downloader", "Done, errors: {count}").put(count=len(logger.errors)) if logger.errors else translate("Common", "Done")
    failed = max(0, count["total"] - existing - new)
    if not existing and not new:
        raise UserError(explain(logger.errors[-1]) if logger.errors else translate("Downloader", "Nothing was downloaded, details are in the log."))
    text = join(" · ", [
        new and translate("Downloader", "Downloaded: {count}").put(count=new),
        existing and translate("Downloader", "Already existed: {count}").put(count=existing),
        failed and translate("Downloader", "Failed: {count}").put(count=failed),
        *(session.lookup.report() if session.lookup else [])])
    ctx.log(f"Done: {text}")
    return text


def attach_cover(path: Path, jpg: str):
    if path.suffix.lower() in AUDIO | {".mp4"}:
        return audio_tags.set_cover(path, jpg)
    if path.suffix.lower() == ".mkv":
        from . import proc
        tmp = path.with_name(f".{path.stem}.cover.mkv")
        r = proc.run([deps.need("ffmpeg"), "-y", "-v", "error", "-i", path, "-map", "0", "-c", "copy", "-attach", jpg,
                      "-metadata:s:t:0", "mimetype=image/jpeg", "-metadata:s:t:0", "filename=cover.jpg", tmp])
        if r.returncode:
            tmp.unlink(missing_ok=True)
            raise RuntimeError(r.stderr[-300:])
        tmp.replace(path)
