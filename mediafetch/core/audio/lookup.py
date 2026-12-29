"""Fill missing track/disc numbers from the public Deezer API. Never guesses."""
import json
import re
import threading
import urllib.parse
import urllib.request
from pathlib import Path

from .. import paths
from ..text import join, translate
from ..util import read_json, write_json
from .tags import read_tags, write_tags

API = "https://api.deezer.com/"
LOCK = threading.Lock()


class Unavailable(Exception):
    """Deezer could not be asked. This is not the same as 'nothing found'."""


def norm(text, base=False):
    text = (text or "").casefold()
    text = re.sub(r"[(\[](official|feat|ft\.|lyric|audio|video|with )[^)\]]*[)\]]", "", text)
    text = re.sub(r"\s(feat|ft)\.\s.*$", "", text)
    if base:  # ignore edition notes such as (Deluxe), - Remastered 2011 or - EP
        words = r"(deluxe|remaster|edition|version|anniversary|expanded|bonus)"
        text = re.sub(rf"[(\[][^)\]]*{words}[^)\]]*[)\]]|\s-\s[^-]*{words}.*$|\s-\s(ep|single)$", "", text)
        text = re.sub(r"^album - ", "", text)
    return re.sub(r"[\W_]+", "", text)


class Lookup:
    """One run (a download or a pass over selected files)."""
    def __init__(self, stop_event, log):
        self.stop, self.log = stop_event, log
        self.missing, self.skipped = [], []

    def get(self, path):
        """Cached request. The public quota is about 50 requests per 5 seconds."""
        url, error, file = API + path, "no answer", paths.DATA / "lookup.json"
        with LOCK:
            cache = read_json(file, {})
            if url in cache:
                return cache[url]
            for wait in (3, 8, None):
                if self.stop.wait(0.15):
                    raise Unavailable("cancelled")
                try:
                    with urllib.request.urlopen(url, timeout=10) as response:
                        data = json.load(response)
                    if "error" not in data:
                        cache[url] = data
                        write_json(file, cache)
                        return data
                    error = data["error"].get("message")
                    if data["error"].get("code") not in (4, 700):  # quota / busy are worth a retry
                        break
                except (OSError, ValueError) as e:
                    error = e
                if wait is None:
                    break
                self.log(f"Deezer busy or unreachable, retrying in {wait} s", "metadata")
                self.stop.wait(wait)
        raise Unavailable(f"Deezer: {error}")

    def find(self, tags):
        """(track details or None, reason)"""
        artist, title = tags["artist"].split(", ")[0], tags["title"]
        reason = "not found on Deezer"
        for query in (f'artist:"{artist}" track:"{title}"', f"{artist} {title}"):
            hits = self.get("search?" + urllib.parse.urlencode({"q": query, "limit": 25})).get("data", [])
            hits = [h for h in hits
                    if norm(h["title"], True) == norm(title, True)
                    and norm(h["artist"]["name"]) == norm(artist)
                    and abs(h["duration"] - tags["_seconds"]) <= 10]
            if hits:
                reason = f"found, but not on the album '{tags['album']}'"
            hits = [h for h in hits if norm(h["album"]["title"], True) == norm(tags["album"], True)]
            if hits:
                exact = [h for h in hits if norm(h["album"]["title"]) == norm(tags["album"])]
                return self.get(f"track/{(exact or hits)[0]['id']}"), ""
        return None, reason

    def enrich(self, path):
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
                self.log(f"Numbers simplified: {path.name} -> {plain}", "metadata")
            if tags.get("track") and tags.get("disc"):
                return bool(plain)
            if not all(tags.get(k) for k in ("title", "artist", "album")):
                found, reason = None, "title, artist or album tag is missing"
            else:
                found, reason = self.find(tags)
            if found and tags.get("track") and str(tags["track"]) != str(found.get("track_position")):
                found, reason = None, "existing track number differs, nothing changed"
            new = {}
            if found:
                for key, field in (("track", "track_position"), ("disc", "disk_number")):
                    if not tags.get(key) and found.get(field):
                        new[key] = str(found[field])
            if not new:
                self.missing.append(path.name)
                self.log(f"Numbers left empty for {path.name}: {reason or 'Deezer has no number'}", "metadata")
                return bool(plain)
            write_tags(path, new, "", path)
            with LOCK:
                file = paths.DATA / "provenance.json"
                write_json(file, {**read_json(file, {}), str(path.resolve()): {**new, "source": "deezer", "id": found.get("id")}})
            self.log(f"Deezer: {path.name} -> {new}", "metadata")
            return True
        except Unavailable as e:
            self.skipped.append(path.name)
            self.log(f"NOT CHECKED (try again later): {path.name}: {e}", "metadata")
        except Exception as e:  # a lookup must never break a download
            self.skipped.append(path.name)
            self.log(f"Lookup failed for {path.name}: {e}", "metadata", "error")
        return False

    def report(self):
        parts = []
        if self.missing:
            parts.append(translate("TagLookup", "Without a track number: {count}").put(count=len(self.missing)))
        if self.skipped:
            parts.append(translate("TagLookup", "Not checked on Deezer: {count}").put(count=len(self.skipped)))
        return parts


def origin(path):
    record = read_json(paths.DATA / "provenance.json", {}).get(str(Path(path).resolve()))
    return translate("TagLookup", "Track number from: {source}").put(source=record['source']) if record else ""


def job(spec, ctx):
    run, files = Lookup(ctx.event, ctx.log), [Path(p) for p in spec["files"]]
    for n, p in enumerate(files, 1):
        ctx.check()
        ctx.update(status=f"[{n}/{len(files)}] {p.name}", progress=(n - 1) / len(files) * 100)
        if run.enrich(p):
            ctx.output(p)
    changed = len(ctx.job.outputs)
    return join(" · ", [translate("TagLookup", "Files completed: {count}").put(count=changed), *run.report()])
