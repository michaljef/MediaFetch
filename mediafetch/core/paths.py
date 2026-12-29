"""Where things live. MEDIAFETCH_HOME overrides the data folder (tests, portable use)."""
import os
import sys
from pathlib import Path

FROZEN = bool(getattr(sys, "frozen", False))
PACKAGE = Path(__file__).resolve().parent.parent
ROOT = PACKAGE.parent


def _data_dir() -> Path:
    if os.environ.get("MEDIAFETCH_HOME"):
        return Path(os.environ["MEDIAFETCH_HOME"])
    if not FROZEN:
        return ROOT / ".cache"  # same place the original MediaFetch used
    if os.name == "nt":
        return Path(os.environ.get("APPDATA") or Path.home()) / "MediaFetch"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "MediaFetch"
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share") / "MediaFetch"


DATA = _data_dir()
RUNTIME = DATA / "runtime"      # updatable yt-dlp
TOOLS = DATA / "tools"          # HandBrakeCLI and friends installed by the app
PROFILES = DATA / "handbrake"   # imported HandBrake presets
LATEST_LOG = DATA / "latest.log"
COOKIES = DATA / "cookies.txt"


def ensure():
    DATA.mkdir(parents=True, exist_ok=True)
    ignore = DATA / ".gitignore"
    if not ignore.exists():
        ignore.write_text("*\n", "utf-8")


def default_output() -> Path:
    """Existing installs keep ROOT/output, new ones use the Downloads folder."""
    legacy = ROOT / "output"
    if not FROZEN and legacy.is_dir():
        return legacy
    return Path.home() / "Downloads" / "MediaFetch"
