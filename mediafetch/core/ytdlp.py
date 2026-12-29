"""yt-dlp as an updatable component.

The copy shipped with MediaFetch is only a fallback. An update is downloaded from PyPI into the data
folder and takes precedence, which also works in the packaged application (no pip, no reinstall).
"""
import importlib
import re
import shutil
import sys
import threading
import zipfile
from pathlib import Path

from . import net, paths, proc
from .logs import log
from .text import translate
from .util import read_json, write_json

PACKAGES = ("yt_dlp", "yt_dlp_ejs")
CURRENT = paths.RUNTIME / "current.json"
_lock = threading.RLock()
_module = None


def module():
    """The yt_dlp package. Always go through here, never 'import yt_dlp' at the top of a file."""
    global _module
    with _lock:
        if _module is None:
            folder = paths.RUNTIME / read_json(CURRENT, {}).get("folder", "-")
            if (folder / "yt_dlp").is_dir():
                try:
                    _module = _load(folder)
                except Exception as e:
                    log(f"Updated yt-dlp is unusable, using the bundled one: {e}", "deps", "error")
            if _module is None:
                _module = _load(None)
        return _module


def _load(folder):
    for name in [n for n in sys.modules if n.split(".")[0] in PACKAGES]:
        del sys.modules[name]
    root = str(paths.RUNTIME)
    sys.path[:] = [p for p in sys.path if not p.startswith(root)]
    if folder:
        sys.path.insert(0, str(folder))
    importlib.invalidate_caches()
    m = importlib.import_module("yt_dlp")
    if folder and Path(folder).resolve() not in Path(m.__file__).resolve().parents:
        raise ImportError("loaded from a wrong place")
    for sub in ("utils", "options", "postprocessor", "postprocessor.metadataparser", "version"):
        importlib.import_module(f"yt_dlp.{sub}")
    _track(m)
    return m


def _track(m):
    """ffmpeg and JS runtimes started by yt-dlp die together with their job."""
    original = m.utils.Popen.__init__

    def init(self, *args, **kwargs):
        original(self, *args, **kwargs)
        proc.adopt(self)
    m.utils.Popen.__init__ = init


def version() -> str:
    return module().version.__version__


def is_updated() -> bool:
    module()
    return str(paths.RUNTIME) in str(module().__file__)


def _key(v):
    return [int(x) for x in re.findall(r"\d+", v)]


def _wheel(package, version_=None, nightly=False):
    data = net.get_json(f"https://pypi.org/pypi/{package}/json")
    releases = data["releases"]
    if version_ is None:
        names = [v for v, files in releases.items() if files and (nightly or "dev" not in v)
                 and not all(f.get("yanked") for f in files)]
        version_ = max(names, key=_key)
    wheel = next(f for f in releases[version_] if f["packagetype"] == "bdist_wheel" and f["filename"].endswith("none-any.whl"))
    return version_, wheel


def latest(channel="stable") -> str:
    return _wheel("yt-dlp", nightly=channel == "nightly")[0]


def newer(a: str, b: str) -> bool:
    return _key(a) > _key(b)


def update(channel="stable", progress=lambda done, total: None) -> str:
    """Install the newest yt-dlp next to the old one and switch to it without a restart."""
    global _module
    new, wheel = _wheel("yt-dlp", nightly=channel == "nightly")
    if _key(new) == _key(version()):
        return new
    folder = paths.RUNTIME / f"yt-dlp-{new}"
    staging = paths.RUNTIME / f"yt-dlp-{new}.new"
    shutil.rmtree(staging, ignore_errors=True)
    staging.mkdir(parents=True)
    try:
        _unpack(wheel, staging, progress)
        meta = next(staging.glob("yt_dlp-*.dist-info/METADATA")).read_text("utf-8")
        ejs = re.search(r"Requires-Dist: yt-dlp-ejs==([\w.]+)", meta)  # exact version, must match
        if ejs:
            _unpack(_wheel("yt-dlp-ejs", ejs[1])[1], staging, progress)
        shutil.rmtree(folder, ignore_errors=True)
        staging.rename(folder)
    finally:
        shutil.rmtree(staging, ignore_errors=True)
    with _lock:
        before = read_json(CURRENT, {})
        try:
            _module = _load(folder)
            _module.YoutubeDL({"quiet": True}).close()
        except Exception:
            _module = None
            write_json(CURRENT, before)
            module()
            raise
        write_json(CURRENT, {"folder": folder.name, "version": new, "channel": channel})
    for old in paths.RUNTIME.glob("yt-dlp-*"):  # our own unpacked copies only
        if old.name != folder.name:
            shutil.rmtree(old, ignore_errors=True)
    log(f"yt-dlp updated to {new} ({channel})", "deps")
    return new


def _unpack(wheel, folder, progress):
    target = folder / wheel["filename"]
    net.download(wheel["url"], target, wheel["digests"]["sha256"], progress)
    with zipfile.ZipFile(target) as z:
        root = folder.resolve()
        for name in z.namelist():
            if not (root / name).resolve().is_relative_to(root):
                raise RuntimeError(translate("Components", "Suspicious package content."))
        z.extractall(folder)
    target.unlink()


def reset():
    """Back to the bundled version."""
    global _module
    with _lock:
        write_json(CURRENT, {})
        _module = None
        module()
