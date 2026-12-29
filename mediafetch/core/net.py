"""Verified HTTPS downloads for the app's own components."""
import hashlib
import json
import os
import urllib.request

from .text import translate

AGENT = {"User-Agent": "Mozilla/5.0 (compatible; MediaFetch)"}


def get_json(url, timeout=20):
    with urllib.request.urlopen(urllib.request.Request(url, headers=AGENT), timeout=timeout) as r:
        return json.load(r)


def download(url, dest, sha256, progress=lambda done, total: None):
    """The file only appears under its final name when the checksum matches."""
    if not sha256:
        raise RuntimeError(translate("Components", "The checksum is missing, the file will not be downloaded."))
    tmp, digest = f"{dest}.part", hashlib.sha256()
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=AGENT), timeout=30) as r, open(tmp, "wb") as f:
            total, done = int(r.headers.get("Content-Length") or 0), 0
            while chunk := r.read(1 << 18):
                f.write(chunk)
                digest.update(chunk)
                done += len(chunk)
                progress(done, total)
        if digest.hexdigest() != sha256.lower():
            raise RuntimeError(translate("Components", "The checksum does not match, the file was discarded."))
        os.replace(tmp, dest)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
