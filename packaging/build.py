"""Builds the finished application for the system it runs on, checks it and packs it.

python packaging/build.py            dist/MediaFetch/ and dist/MediaFetch-<version>-<system>.zip
"""
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from mediafetch import __version__  # noqa: E402

DIST = ROOT / "dist"


def main():
    translations = [sys.executable, ROOT / "localization" / "translations.py"]
    if subprocess.run([*translations, "check"]).returncode:  # an unfinished or broken translation never stops a release
        print("Broken translations are left out, English is shown instead.")
    subprocess.run([*translations, "compile"], check=True)
    subprocess.run([sys.executable, "-m", "PyInstaller", ROOT / "packaging" / "MediaFetch.spec", "--noconfirm", "--log-level", "WARN",
                    "--distpath", DIST, "--workpath", ROOT / "build"], check=True, cwd=ROOT)
    folder = DIST / "MediaFetch"
    exe = folder / ("MediaFetch.exe" if os.name == "nt" else "MediaFetch")
    with tempfile.TemporaryDirectory() as home:  # the finished program has to load its window and update yt-dlp
        report = Path(home) / "report.json"
        subprocess.run([exe, "--self-test", report], env=os.environ | {"MEDIAFETCH_HOME": home}, timeout=180)
        result = json.loads(report.read_text("utf-8")) if report.exists() else {"ok": False, "error": "did not start"}
    print(json.dumps(result, indent=1))
    if not result["ok"]:
        sys.exit("The finished application did not pass its self-test.")
    name = f"MediaFetch-{__version__}-{platform.system().lower()}-{platform.machine().lower()}"
    if "--no-archive" in sys.argv:  # packaging/linux makes its own packages from the folder
        return
    print(shutil.make_archive(str(DIST / name), "zip" if os.name == "nt" else "gztar", DIST, "MediaFetch"))


if __name__ == "__main__":
    main()
