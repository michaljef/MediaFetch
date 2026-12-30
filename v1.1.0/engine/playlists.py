"""M3U8 files with relative paths. Their state lives in the library index."""
import os
from pathlib import Path

from extras import safe


def update(state, pid, title, found, complete):
    """Merge one run into the stored playlist. A partial run never drops older entries."""
    data = state.setdefault(pid, {"file": f"{safe(title or '') or 'playlist'} [{safe(pid)[-12:]}].m3u8",
                                  "entries": {}})
    if not complete:
        ids = {e["id"] for e in found.values()}
        found = {**{k: e for k, e in data["entries"].items() if e["id"] not in ids}, **found}
    data["entries"] = found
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
