"""Read-only test: how many of your files can Deezer number?  python deezer_test.py <folder>"""
import json, sys, time, urllib.parse, urllib.request

from extras import folder_files, read_tags
from lookup import norm

API = "https://api.deezer.com/"


def get(path):
    for _ in range(4):
        time.sleep(0.15)  # quota is about 50 requests per 5 seconds
        with urllib.request.urlopen(API + path, timeout=10) as response:
            data = json.load(response)
        if data.get("error", {}).get("code") != 4:  # 4 = quota exceeded
            if "error" in data:
                raise OSError(data["error"].get("message"))
            return data
        time.sleep(5)
    raise OSError("quota exceeded")


def find(tags):
    artist = tags["artist"].split(", ")[0]
    for query in (f'artist:"{artist}" track:"{tags["title"]}"', f'{artist} {tags["title"]}'):
        hits = get("search?" + urllib.parse.urlencode({"q": query, "limit": 25}))["data"]
        hits = [h for h in hits
                if norm(h["title"], True) == norm(tags["title"], True)
                and norm(h["artist"]["name"]) == norm(artist)
                and abs(h["duration"] - tags["_seconds"]) <= 10]
        if tags.get("album"):
            hits = [h for h in hits if norm(h["album"]["title"], True) == norm(tags["album"], True)]
        if hits:
            exact = [h for h in hits if norm(h["album"]["title"]) == norm(tags.get("album"))]
            return get(f"track/{(exact or hits)[0]['id']}"), bool(tags.get("album"))
    return None, False


def main(folder):
    total = found = 0
    for path in folder_files(folder):
        tags = read_tags(path)
        if not (tags.get("title") and tags.get("artist")):
            continue
        total += 1
        try:
            track, album_checked = find(tags)
        except (OSError, ValueError, KeyError) as e:
            print(f"ERROR   {path.name}: {e}")
            continue
        if not track:
            print(f"MISSING {path.name}")
            continue
        found += 1
        note = "" if album_checked else "  (no album tag, check by hand)"
        print(f"FOUND   {path.name}: track {track['track_position']}, disc {track['disk_number']}, "
              f"album '{track['album']['title']}'{note}")
    print(f"\nFound {found} of {total} files.")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    sys.stdout.reconfigure(errors="replace")
    main(sys.argv[1])
