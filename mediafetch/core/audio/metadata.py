"""Interpretation of yt-dlp metadata. track_number and disc_number are never touched."""


def kind(info):
    """album = YouTube release playlist, playlist = any other list, single."""
    pid = str(info.get("playlist_id") or "")
    if pid.startswith(("OLAK5uy_", "MPREb_")):
        return "album"
    return "playlist" if pid else "single"


def album_of(info, playlist_as_album):
    """(name, source): source is 'source', 'playlist' (derived, user allowed it) or ''."""
    if info.get("album") and info.get("mt_album_source") != "playlist":
        return info["album"], "source"
    if playlist_as_album and info.get("playlist_title"):
        return info["playlist_title"], "playlist"
    return "", ""


def label(info):
    artist = ", ".join(info.get("artists") or []) or info.get("artist") or info.get("uploader")
    return " ".join(" - ".join(filter(None, [artist, info.get("track") or info.get("title")])).split())
