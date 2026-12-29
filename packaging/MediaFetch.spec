# pyinstaller packaging/MediaFetch.spec --noconfirm   (or: python packaging/build.py)
import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_all

ROOT = Path(SPECPATH).parent
PACKAGE = ROOT / "mediafetch"
datas = [(str(PACKAGE / d), f"mediafetch/{d}") for d in ("qml", "assets")]
datas.append((str(ROOT / "localization" / "compiled"), "localization/compiled"))
binaries, hidden = [], []
for name in ("yt_dlp", "yt_dlp_ejs"):
    d, b, h = collect_all(name)
    datas += d
    binaries += b
    hidden += h

# yt-dlp updates itself inside the finished application, so a future version must find
# the whole standard library here, not only the parts today's version happens to use.
SKIP = {"antigravity", "this", "idlelib", "tkinter", "turtle", "turtledemo", "test", "lib2to3", "ensurepip", "venv"}
hidden += [m for m in sys.stdlib_module_names if m not in SKIP and not m.startswith("_")]
hidden += ["xml.etree.ElementTree", "xml.dom.minidom", "http.cookiejar", "http.cookies", "http.server", "urllib.request", "urllib.robotparser",
           "concurrent.futures.process", "concurrent.futures.thread", "email.mime.multipart", "email.mime.text", "importlib.resources",
           "logging.handlers", "logging.config", "multiprocessing.pool", "unittest.mock", "curses.ascii", "ctypes.wintypes", "json.tool",
           "mutagen", "certifi", "brotli", "websockets", "websockets.sync.client", "requests", "urllib3", "Cryptodome.Cipher.AES"]

a = Analysis([str(ROOT / "packaging" / "start.py")], pathex=[str(ROOT)], datas=datas, binaries=binaries, hiddenimports=hidden,
             excludes=["tkinter", "pytest", "PyInstaller", "PySide6.QtWebEngineCore", "PySide6.QtDesigner"])
UNUSED = ("Qt6Quick3D", "Qt6Designer", "Qt6Test", "Qt6Sql", "Qt6Help", "Qt6QuickTest", "Qt6Bluetooth", "Qt6VirtualKeyboard")
a.binaries = [b for b in a.binaries if not any(u in b[0] for u in UNUSED)]
if sys.platform.startswith("linux"):  # graphics drivers of a newer system need its own, newer C++ library
    a.binaries = [b for b in a.binaries if not b[0].startswith(("libstdc++.so", "libgcc_s.so"))]
a.datas = [d for d in a.datas if "translations" not in d[0] and "__pycache__" not in d[0]]
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, exclude_binaries=True, name="MediaFetch", console=False, icon=str(PACKAGE / "assets" / "icon.ico"))
coll = COLLECT(exe, a.binaries, a.datas, name="MediaFetch")
if sys.platform == "darwin":
    app = BUNDLE(coll, name="MediaFetch.app", bundle_identifier="cz.atrixx.michaljef.mediafetch")
