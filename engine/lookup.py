"""Fill missing track/disc numbers from the public Deezer API. Never guesses."""
import json, re, threading, urllib.parse, urllib.request
from pathlib import Path

from extras import CACHE, read_tags

API = "https://api.deezer.com/"
LOCK = threading.Lock()
state = {}


def start(cancel, log):
    """Call at the beginning of every job."""
    state.update(cancel=cancel, log=log, missing=[], skipped=[])


start(threading.Event(), print)


class Unavailable(Exception):
    """Deezer could not be asked. This is not the same as 'nothing found'."""


def load(name):
    try:
        return json.loads((CACHE / name).read_text("utf-8"))
    except (OSError, ValueError):
        return {}


def store(name, key, value):
    CACHE.mkdir(exist_ok=True)
    (CACHE / ".gitignore").write_text("*\n")
    data = load(name)
    data[key] = value
    (CACHE / name).write_text(json.dumps(data), "utf-8")


def get(path):
    """Cached request. The public quota is about 50 requests per 5 seconds."""
    url, error = API + path, "no answer"
    with LOCK:
        cached = load("lookup.json").get(url)
        if cached is not None:
            return cached
        for wait in (3, 8, None):
            if state["cancel"].wait(0.15):
                raise Unavailable("cancelled")
            try:
                with urllib.request.urlopen(url, timeout=10) as response:
                    data = json.load(response)
                if "error" not in data:
                    store("lookup.json", url, data)
                    return data
                error = data["error"].get("message")
                if data["error"].get("code") not in (4, 700):  # quota / busy are worth a retry
                    break
            except (OSError, ValueError) as e:
                error = e
            if wait is None:
                break
            state["log"](f"Deezer busy or unreachable, retrying in {wait} s")
            state["cancel"].wait(wait)
    raise Unavailable(f"Deezer: {error}")


def norm(text, base=False):
    text = (text or "").casefold()
    text = re.sub(r"[(\[](official|feat|ft\.|lyric|audio|video|with )[^)\]]*[)\]]", "", text)
    text = re.sub(r"\s(feat|ft)\.\s.*$", "", text)
    if base:  # ignore edition notes such as (Deluxe), - Remastered 2011 or - EP
        words = r"(deluxe|remaster|edition|version|anniversary|expanded|bonus)"
        text = re.sub(rf"[(\[][^)\]]*{words}[^)\]]*[)\]]|\s-\s[^-]*{words}.*$|\s-\s(ep|single)$", "", text)
        text = re.sub(r"^album - ", "", text)
    return re.sub(r"[\W_]+", "", text)


def find(tags):
    """(track details or None, reason)"""
    artist, title = tags["artist"].split(", ")[0], tags["title"]
    reason = "not found on Deezer"
    for query in (f'artist:"{artist}" track:"{title}"', f"{artist} {title}"):
        hits = get("search?" + urllib.parse.urlencode({"q": query, "limit": 25})).get("data", [])
        hits = [h for h in hits
                if norm(h["title"], True) == norm(title, True)
                and norm(h["artist"]["name"]) == norm(artist)
                and abs(h["duration"] - tags["_seconds"]) <= 10]
        if hits:
            reason = f"found, but not on the album '{tags['album']}'"
        hits = [h for h in hits if norm(h["album"]["title"], True) == norm(tags["album"], True)]
        if hits:
            exact = [h for h in hits if norm(h["album"]["title"]) == norm(tags["album"])]
            return get(f"track/{(exact or hits)[0]['id']}"), ""
    return None, reason


def enrich(path, write_tags, log=print):
    """Write only missing numbers into the file. Returns True when the file changed."""
    path = Path(path)
    try:
        if path.suffix.lower() == ".wav":
            return False
        tags = read_tags(path)
        plain = {k: str(tags[k]).split("/")[0] for k in ("track", "disc") if "/" in str(tags.get(k, ""))}
        if plain:
            write_tags(path, plain, "", path)
            tags.update(plain)
            log(f"Numbers simplified: {path.name} -> {plain}")
        if tags.get("track") and tags.get("disc"):
            return bool(plain)
        if not all(tags.get(k) for k in ("title", "artist", "album")):
            found, reason = None, "title, artist or album tag is missing"
        else:
            found, reason = find(tags)
        if found and tags.get("track") and str(tags["track"]) != str(found.get("track_position")):
            found, reason = None, "existing track number differs, nothing changed"
        new = {}
        if found:
            for key, field in (("track", "track_position"), ("disc", "disk_number")):
                if not tags.get(key) and found.get(field):
                    new[key] = str(found[field])
        if not new:
            state["missing"].append(path.name)
            log(f"Numbers left empty for {path.name}: {reason or 'Deezer has no number'}")
            return bool(plain)
        write_tags(path, new, "", path)
        store("provenance.json", str(path.resolve()), {**new, "source": "deezer", "id": found.get("id")})
        log(f"Deezer: {path.name} -> {new}")
        return True
    except Unavailable as e:
        state["skipped"].append(path.name)
        log(f"NOT CHECKED (try again later): {path.name}: {e}")
    except Exception as e:  # a lookup must never break a download
        state["skipped"].append(path.name)
        log(f"Lookup failed for {path.name}: {e}")
    return False


def report():
    """Warning text about files without numbers, or ''."""
    parts = []
    for title, names in (("No numbers found", state["missing"]), ("Not checked, try again later", state["skipped"])):
        if names:
            more = f"\n... and {len(names) - 12} more (see the log)" if len(names) > 12 else ""
            parts.append(f"{title} ({len(names)}):\n" + "\n".join(names[:12]) + more)
    return "\n\n".join(parts)


def origin(path):
    record = load("provenance.json").get(str(Path(path).resolve()))
    return f"Track/disc from {record['source']}" if record else ""
