"""External programs: detection, versions and optional installation."""
import os
import platform
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

from . import net, paths, proc
from .logs import log
from .text import translate
from .util import UserError

# id: (label, executables, required, purpose, version arguments, winget, brew, linux packages)
COMPONENTS = {
    "ffmpeg": ("FFmpeg", ("ffmpeg", "ffprobe"), True, translate("Components", "Merging, conversion, tags and covers"), ["-version"], "Gyan.FFmpeg",
               "ffmpeg", {"*": "ffmpeg", "dnf": "ffmpeg-free"}),
    "js": ("Deno / Node.js", ("deno", "node"), True, translate("Components", "Without it YouTube offers only some formats"), ["--version"],
           "DenoLand.Deno", "deno", {"*": "nodejs"}),
    "handbrake": ("HandBrakeCLI", ("HandBrakeCLI",), False, translate("Common", "Video encoder"), ["--version"], "", "handbrake",
                  {"*": "handbrake-cli", "dnf": "HandBrake-cli"}),
    "exiftool": ("ExifTool", ("exiftool",), False, translate("Components", "Metadata of photos, videos and PDFs"), ["-ver"], "OliverBetz.ExifTool",
                 "exiftool", {"apt": "libimage-exiftool-perl", "pacman": "perl-image-exiftool", "zypper": "exiftool",
                              "dnf": "perl-Image-ExifTool", "apk": "exiftool"}),
    "c2patool": ("c2patool", ("c2patool",), False, translate("Components", "Content provenance (C2PA manifests)"), ["--version"], "", "", {}),
}
_extra: list[str] = []
_cache: dict[str, str] = {}


def configure(tool_dirs):
    """Folders chosen in Settings are searched before PATH."""
    _extra[:] = [d for d in tool_dirs if d]
    _cache.clear()
    exe = find("ffmpeg")
    if exe and not shutil.which("ffmpeg"):  # yt-dlp and mutagen helpers look into PATH
        os.environ["PATH"] = str(Path(exe).parent) + os.pathsep + os.environ.get("PATH", "")


def find(name: str) -> str:
    if name in _cache and Path(_cache[name]).is_file():
        return _cache[name]
    file = name + (".exe" if os.name == "nt" else "")
    hit = ""
    for folder in [*_extra, str(paths.TOOLS)]:
        root = Path(folder)
        for pattern in (file, f"*/{file}", f"*/*/{file}"):
            hit = next((str(p) for p in root.glob(pattern) if p.is_file()), "") if root.is_dir() else ""
            if hit:
                break
        if hit:
            break
    if not hit:
        hit = shutil.which(name) or ""
    if not hit and sys.platform == "darwin":
        hit = next((str(p) for p in map(Path, (f"/opt/homebrew/bin/{name}", f"/usr/local/bin/{name}")) if p.is_file()), "")
    if hit:
        _cache[name] = hit
    return hit


def need(name: str) -> str:
    path = find(name)
    if not path:
        raise UserError(translate("Components", "{name} is missing. Install it in Settings → Components.").put(name=name))
    return path


def js_runtimes() -> dict:
    return {n: {"path": find(n)} for n in ("deno", "node") if find(n)}


def status() -> list[dict]:
    out = []
    for key, (label, names, required, purpose, args, winget, brew, linux) in COMPONENTS.items():
        found = [p for p in map(find, names) if p]
        ok = bool(found) if key == "js" else len(found) == len(names)
        version = ""
        if ok:
            try:
                r = proc.run([found[0], *args], timeout=15)
                m = re.search(r"\d+(\.\d+)+|N-\d+", r.stdout + r.stderr)
                version = m[0] if m else ""
            except (OSError, subprocess.SubprocessError):
                ok = False
        out.append({"id": key, "label": label, "ok": ok, "required": required, "purpose": purpose, "version": version,
                    "path": found[0] if found else "", "installable": bool(plan(key)), "how": " ".join(plan(key)[:6])})
    return out


def package_manager() -> str:
    return next((m for m in ("apt-get", "dnf", "pacman", "zypper", "apk") if shutil.which(m)), "")


def plan(key) -> list[str]:
    """The command (or 'download') that would install a component on this system; [] = manual only."""
    _, _, _, _, _, winget, brew, linux = COMPONENTS[key]
    if os.name == "nt":
        if key in ("handbrake", "c2patool"):
            return ["download"]
        if winget and shutil.which("winget"):
            return ["winget", "install", "-e", "--id", winget, "--accept-source-agreements", "--accept-package-agreements"]
        return []
    if sys.platform == "darwin":
        return ["brew", "install", brew] if brew and shutil.which("brew") else []
    manager = package_manager()
    package = linux.get(manager.removesuffix("-get")) or linux.get("*")
    if not manager or not package:
        return []
    install = {"pacman": ["-S", "--needed", "--noconfirm"], "apk": ["add"], "zypper": ["--non-interactive", "install"]}
    return ([] if os.geteuid() == 0 else ["pkexec"]) + [manager, *install.get(manager, ["install", "-y"]), package]


def install(spec, ctx):
    """Job runner. Only ever started by the user from the Components page."""
    key = spec["component"]
    cmd = plan(key)
    if not cmd:
        raise UserError(translate("Components", "This component has to be installed manually on this system."))
    if cmd == ["download"]:
        _github({"handbrake": ("HandBrake/HandBrake", r"HandBrakeCLI-[\d.]+-win-{arch}\.zip"),
                 "c2patool": ("contentauth/c2pa-rs", r"c2patool-v[\d.]+-x86_64-pc-windows-msvc\.zip")}[key], key, ctx)
    else:
        ctx.log("$ " + " ".join(cmd), "deps")
        r = proc.run(cmd, timeout=1800)
        ctx.log(r.stdout + r.stderr, "deps")
        if r.returncode:
            raise RuntimeError(
                translate("Components", "The installation ended with code {code}, details are in the log.").put(code=r.returncode))
        _reload_path()
    _cache.clear()
    return translate("Components", "Installed")


def _github(source, key, ctx):
    repo, pattern = source
    pattern = pattern.replace("{arch}", "aarch64" if platform.machine().lower() in ("arm64", "aarch64") else "x86_64")
    for release in net.get_json(f"https://api.github.com/repos/{repo}/releases?per_page=30"):
        asset = next((a for a in release["assets"] if re.fullmatch(pattern, a["name"])), None)
        if asset and not release["prerelease"]:
            break
    else:
        raise RuntimeError(translate("Components", "No release for this system was found."))
    folder = paths.TOOLS / key
    folder.mkdir(parents=True, exist_ok=True)
    archive = folder / asset["name"]

    def progress(done, total):
        ctx.check()
        ctx.update(done=done, total=total, progress=done / total * 100 if total else 0)
    net.download(asset["browser_download_url"], archive, (asset.get("digest") or "").removeprefix("sha256:"), progress)
    with zipfile.ZipFile(archive) as z:
        for name in z.namelist():
            if not (folder / name).resolve().is_relative_to(folder.resolve()):
                raise RuntimeError(translate("Components", "Suspicious archive content."))
        z.extractall(folder)
    archive.unlink()
    log(f"{asset['name']} installed into {folder}", "deps")


def _reload_path():
    """winget changes PATH only for new processes."""
    if os.name != "nt":
        return
    import winreg
    parts = []
    for root, sub in ((winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment"),
                      (winreg.HKEY_CURRENT_USER, "Environment")):
        try:
            with winreg.OpenKey(root, sub) as k:
                parts.append(os.path.expandvars(winreg.QueryValueEx(k, "Path")[0]))
        except OSError:
            pass
    os.environ["PATH"] = os.pathsep.join([*parts, os.environ.get("PATH", "")])
