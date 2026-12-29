"""Turns a URL into a compact description the interface can show."""
import re

from .text import join, translate
from . import deps, ytdlp
from .logs import log

ERRORS = [
    (r"Sign in to confirm|not a bot|login required|log in|Use --cookies|requires authentication|account",
     translate("Downloader", "The source requires signing in. Set a browser or cookies.txt in Settings → Sign-in.")),
    (r"Private video|is private", translate("Downloader", "The video is private.")),
    (r"not available in your country|geo.?restrict|blocked it in your country", translate("Downloader", "The content is not available in your country.")),
    (r"Unsupported URL", translate("Downloader", "yt-dlp does not support this page.")),
    (r"DRM", translate("Downloader", "The content is protected by DRM and cannot be downloaded.")),
    (r"HTTP Error 429|Too Many Requests", translate("Downloader", "The server has temporarily limited requests. Try again later.")),
    (r"Requested format is not available", translate("Downloader", "This video does not have the chosen format. Choose another.")),
    (r"Could not copy .* cookie database|Failed to decrypt|could not find .* cookies database",
     translate("Downloader", "Browser cookies cannot be read. Close the browser, use Firefox or a cookies.txt file.")),
    (r"CERTIFICATE_VERIFY_FAILED", translate("Downloader", "The server certificate cannot be verified. Check the computer date and HTTPS scanning in your antivirus.")),
    (r"getaddrinfo|timed out|Connection|Network is unreachable|Temporary failure", translate("Downloader", "Could not connect to the server.")),
    (r"Video unavailable|has been removed|This video is unavailable", translate("Downloader", "The video is not available.")),
]


def explain(error) -> str:
    text = re.sub(r"\x1b\[[\d;]*m", "", str(error)).removeprefix("ERROR: ").strip()
    hint = next((msg for rx, msg in ERRORS if re.search(rx, text, re.I)), "")
    return join("\n", [hint, text])


class Logger:
    """yt-dlp -> MediaFetch log. Checks for cancellation on every message."""
    def __init__(self, check=lambda: None, category="downloader"):
        self.check, self.category, self.errors, self.all = check, category, [], []

    def debug(self, msg):
        self.check()
        self.all.append(msg)
        if not msg.startswith("[debug]"):
            log(msg, self.category)

    info = debug

    def warning(self, msg):
        self.all.append(msg)
        log(msg, self.category, "warning")

    def error(self, msg):
        self.all.append(msg)
        self.errors.append(msg)
        log(msg, self.category, "error")


def common(auth: dict, logger) -> dict:
    opts = {"logger": logger, "noprogress": True, "socket_timeout": 20, "js_runtimes": deps.js_runtimes() or {"deno": {}},
            "color": "never", "compat_opts": {"no-certifi"}}  # system store + certifi, so HTTPS-scanning antivirus works
    if deps.find("ffmpeg"):
        opts["ffmpeg_location"] = deps.find("ffmpeg")
    if auth.get("login") == "cookies.txt" and auth.get("cookiefile"):
        opts["cookiefile"] = auth["cookiefile"]
    elif auth.get("login") not in (None, "none", "cookies.txt"):
        opts["cookiesfrombrowser"] = (auth["login"],)
    return opts


def analyze(url: str, playlist: bool, auth: dict) -> dict:
    logger = Logger()
    opts = {**common(auth, logger), "extract_flat": "in_playlist", "noplaylist": not playlist, "skip_download": True}
    with ytdlp.module().YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=False)
        info = ydl.sanitize_info(info)
    if not info:
        raise RuntimeError(logger.errors[-1] if logger.errors else translate("Downloader", "The source returned no information."))
    return describe(info, url)


def describe(info: dict, url: str) -> dict:
    base = {"url": url, "id": str(info.get("id") or ""), "title": info.get("title") or url,
            "uploader": info.get("uploader") or info.get("channel") or info.get("artist") or "",
            "platform": (info.get("extractor_key") or info.get("extractor") or "").replace("Tab", ""),
            "thumb": thumb(info), "duration": int(info.get("duration") or 0), "webpage": info.get("webpage_url") or url}
    if info.get("_type") in ("playlist", "multi_video") or "entries" in info:
        entries = [e for e in info.get("entries") or [] if e]
        return {**base, "kind": "playlist", "count": info.get("playlist_count") or len(entries), "entries": [
            {"id": str(e.get("id") or ""), "index": n, "title": e.get("title") or e.get("url") or "?",
             "duration": int(e.get("duration") or 0), "uploader": e.get("uploader") or e.get("channel") or "",
             "url": e.get("url") or e.get("webpage_url") or ""} for n, e in enumerate(entries, 1)]}
    formats = [f for f in info.get("formats") or [] if f.get("ext") != "mhtml"]
    langs = {}
    for f in formats:
        if f.get("acodec") not in (None, "none") and f.get("vcodec") in (None, "none") and f.get("language"):
            best = langs.get(f["language"])
            if not best or (f.get("abr") or f.get("tbr") or 0) > best[1]:
                langs[f["language"]] = (f["format_id"], f.get("abr") or f.get("tbr") or 0)
    artists = info.get("artists") or ([info["artist"]] if info.get("artist") else [])
    return {**base, "kind": "single", "live": bool(info.get("is_live")),
            "heights": sorted({f["height"] for f in formats if f.get("height") and f.get("vcodec") != "none"}, reverse=True),
            "has_video": any(f.get("vcodec") not in (None, "none") or f.get("height") for f in formats),
            "has_audio": any(f.get("acodec") != "none" for f in formats),
            "formats": [row(f) for f in reversed(formats)],
            "audio_langs": [{"lang": k, "id": v[0]} for k, v in sorted(langs.items())],
            "subs": sorted(info.get("subtitles") or {}), "auto_subs": sorted(info.get("automatic_captions") or {}),
            "thumbs": [{"url": t["url"], "label": t.get("resolution") or (f"{t['width']}x{t['height']}" if t.get("width")
                       and t.get("height") else str(t.get("id", "")))} for t in reversed(info.get("thumbnails") or [])
                       if t.get("url")],
            "chapters": [{"title": c.get("title") or "", "start": c.get("start_time") or 0, "end": c.get("end_time") or 0}
                         for c in info.get("chapters") or []],
            "description": info.get("description") or "", "tags": (info.get("tags") or [])[:40],
            "views": info.get("view_count") or 0, "date": info.get("upload_date") or "",
            "meta": {"title": info.get("track") or info.get("title") or "", "artist": ", ".join(artists) or base["uploader"],
                     "album": info.get("album") or "", "album_artist": info.get("album_artist") or (artists or [""])[0],
                     "date": str(info.get("release_year") or (info.get("upload_date") or "")[:4]),
                     "genre": info.get("genre") or "", "track": str(info.get("track_number") or ""),
                     "disc": str(info.get("disc_number") or ""), "comment": ""}}


def thumb(info) -> str:
    """Prefer a JPEG of moderate size for previews."""
    thumbs = [t for t in info.get("thumbnails") or [] if t.get("url")]
    mid = [t for t in thumbs if 300 <= (t.get("width") or 0) <= 1000 and ".webp" not in t["url"]]
    return (mid or thumbs or [{"url": info.get("thumbnail") or ""}])[-1]["url"]


def row(f: dict) -> dict:
    v, a = f.get("vcodec") not in (None, "none"), f.get("acodec") not in (None, "none")
    return {"id": f["format_id"], "ext": f.get("ext") or "", "kind": "av" if v and a else "video" if v else "audio" if a else "other",
            "vcodec": f.get("vcodec") if v else "", "acodec": f.get("acodec") if a else "",
            "res": f"{f.get('width') or '?'}×{f['height']}" if f.get("height") else "", "height": f.get("height") or 0,
            "fps": f.get("fps") or 0, "tbr": round(f.get("tbr") or f.get("abr") or f.get("vbr") or 0),
            "size": f.get("filesize") or f.get("filesize_approx") or 0, "hdr": f.get("dynamic_range") or "",
            "lang": f.get("language") or "", "note": f.get("format_note") or "", "proto": f.get("protocol") or ""}


def flat(url, auth) -> list[dict]:
    """Playlist items for synchronization."""
    result = analyze(url, True, auth)
    if result["kind"] != "playlist":
        raise RuntimeError(translate("Downloader", "The link is not a playlist."))
    return result["entries"]


def check_cookies(auth: dict, url="https://youtu.be/dQw4w9WgXcQ") -> tuple[bool, str]:
    logger = Logger()
    opts = {**common(auth, logger), "verbose": True, "skip_download": True, "noplaylist": True}
    try:
        with ytdlp.module().YoutubeDL(opts) as ydl:
            ydl.extract_info(url, download=False)
    except Exception as e:
        if "no longer valid" not in "\n".join(logger.all):
            return False, explain(e)
    out = "\n".join(logger.all)
    if "cookies are no longer valid" in out:
        return False, translate("Downloader", "The cookies have expired, export them again.")
    if "Found YouTube account cookies" not in out:
        return False, translate("Downloader", "The video loads, but the cookies contain no signed-in account.")
    return True, translate("Downloader", "Sign-in works, a Premium account was found.") if "Detected YouTube Premium" in out else translate("Downloader", "Sign-in works.")
