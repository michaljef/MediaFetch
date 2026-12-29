"""M3U8 files with relative paths. Their state lives in the library index."""
import os
from pathlib import Path

from ..util import safe


def update(state, pid, title, found, complete, url=""):
    """Merge one run into the stored playlist. A partial run never drops older entries."""
    data = state.setdefault(pid, {"file": f"{safe(title or '') or 'playlist'} [{safe(pid)[-12:]}].m3u8",
                                  "entries": {}})
    if not complete:
        ids = {e["id"] for e in found.values()}
        found = {**{k: e for k, e in data["entries"].items() if e["id"] not in ids}, **found}
    data["entries"] = found
    if url:
        data["url"] = url
    return data


def write(base, data):
    folder = Path(base) / "albums-playlists" / "_Playlists"
    lines = ["#EXTM3U"]
    for _, e in sorted(data["entries"].items(), key=lambda item: int(item[0])):
        path = Path(base) / e["path"]
        if path.is_file():
            lines += [f"#EXTINF:{e['seconds']},{e['label']}",
                      os.path.relpath(path, folder).replace(os.sep, "/")]
    if len(lines) == 1:
        return None
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / data["file"]
    target.write_text("\n".join(lines) + "\n", "utf-8")
    return target


def read_m3u8(path):
    lines = Path(path).read_text("utf-8-sig").splitlines()
    files = [(Path(path).parent / line).resolve() for line in lines if line and not line.startswith("#")]
    return [f for f in files if f.is_file()]


def compare(entries: dict, online: list[dict]) -> dict:
    """Local playlist against its source. online: [{id, title, index}]."""
    local = {e["id"]: e for e in entries.values()}
    remote = {o["id"] for o in online}
    seen, twice = set(), []
    for o in online:
        if o["id"] in seen:
            twice.append(o)
        seen.add(o["id"])
    labels = {}
    for e in entries.values():
        labels.setdefault(e["label"].casefold(), []).append(e)
    return {"have": [o for o in online if o["id"] in local], "new": [o for o in online if o["id"] not in local],
            "removed": [{"id": e["id"], "title": e["label"]} for e in local.values() if e["id"] not in remote],
            "duplicates": [{"id": o["id"], "title": o["title"]} for o in twice]
            + [{"id": g[0]["id"], "title": g[0]["label"]} for g in labels.values() if len({e["id"] for e in g}) > 1]}
