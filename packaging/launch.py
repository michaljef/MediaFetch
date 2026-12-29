"""Used by launch.bat and launch.sh: keeps .venv in step with requirements.txt, then starts the app.

launch --reinstall   rebuilds the installed packages
launch --console     keeps the terminal attached
"""
import hashlib
import os
import subprocess
import sys
import venv
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENV = ROOT / ".venv"
BIN = ENV / ("Scripts" if os.name == "nt" else "bin")
PYTHON = BIN / ("python.exe" if os.name == "nt" else "python")
WANTED = ROOT / "requirements.txt"
STAMP = ENV / "mediafetch.stamp"


def main():
    if sys.version_info < (3, 10):
        sys.exit("MediaFetch needs Python 3.10 or newer. Get it from https://www.python.org/downloads/")
    args = sys.argv[1:]
    if not PYTHON.exists() or subprocess.run([PYTHON, "-c", ""], capture_output=True).returncode:
        print("Creating the private Python environment...")
        venv.create(ENV, with_pip=True, clear=ENV.exists())
    mark = hashlib.sha256(WANTED.read_bytes()).hexdigest()
    if "--reinstall" in args or not STAMP.exists() or STAMP.read_text("utf-8") != mark:
        print("Installing packages, the first time this takes a few minutes...")
        extra = ["--force-reinstall"] if "--reinstall" in args else []
        if subprocess.run([PYTHON, "-m", "pip", "install", "--disable-pip-version-check", "-r", WANTED, *extra]).returncode:
            sys.exit("\nInstallation failed. Check the internet connection and the message above, then run the launcher again.")
        if subprocess.run([PYTHON, "-m", "pip", "check"]).returncode:
            sys.exit("\nThe installed packages do not fit together. Run the launcher with --reinstall.")
        STAMP.write_text(mark, "utf-8")
    rest = [a for a in args if a not in ("--reinstall", "--console")]
    if os.name == "nt" and "--console" not in args and not rest:
        subprocess.Popen([BIN / "pythonw.exe", "-m", "mediafetch"], cwd=ROOT)
        return 0
    return subprocess.run([PYTHON, "-m", "mediafetch", *rest], cwd=ROOT).returncode


if __name__ == "__main__":
    sys.exit(main())
