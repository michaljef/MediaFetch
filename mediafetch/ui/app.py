"""Entry point: builds the queue, the controllers and the QML window."""
import json
import os
import subprocess
import sys
from pathlib import Path

from PySide6.QtCore import Property, QLockFile, QSize, Qt, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices, QGuiApplication, QIcon, QImage
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuick import QQuickImageProvider
from PySide6.QtQuickControls2 import QQuickStyle

from .. import __version__
from ..core import convert, deps, downloader, extractor, filemeta, handbrake, images, logs, paths, ytdlp
from ..core.audio import cdexport, lookup, tags
from ..core.config import DEFAULTS, Config
from ..core.jobs import Queue
from ..core.text import translate
from ..core.util import UserError
from . import i18n
from .base import Controller, plain
from .downloads import Analyzer, Sync, urls_in
from .files import local
from .queue import QueueController
from .tools import Cd, Convert, Encode, Images, Library, Meta, Tags

RUNNERS = {"media": downloader.media_job, "audio": downloader.audio_job, "encode": handbrake.job, "convert": convert.job,
           "images": images.job, "tags": tags.save_job, "lookup": lookup.job, "cd": cdexport.job, "install": deps.install}


class Covers(QQuickImageProvider):
    """image://cover/<path>: embedded cover, first video frame or the picture itself."""
    def __init__(self):
        super().__init__(QQuickImageProvider.ImageType.Image, QQuickImageProvider.Flag.ForceAsynchronousImageLoading)

    def requestImage(self, source, size, requested):
        path, image = Path(QUrl.fromPercentEncoding(source.encode())), QImage()
        if path.is_file():
            if path.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp"):
                image.load(str(path))
            if image.isNull() and deps.find("ffmpeg"):
                image.loadFromData(tags.embedded_cover(path, 480))
        if not image.isNull() and max(image.width(), image.height()) > 480:
            image = image.scaled(QSize(480, 480), Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
        return image if not image.isNull() else QImage(1, 1, QImage.Format.Format_ARGB32_Premultiplied)


class App(Controller):
    toast = Signal(str, str)
    configChanged = Signal()
    componentsChanged = Signal()
    ytdlpChanged = Signal()
    clipboardFound = Signal(str)
    logChanged = Signal()
    languageChanged = Signal()

    def __init__(self, engine):
        super().__init__()
        self.engine, self.config = engine, Config()
        deps.configure(self.config["tool_dirs"])
        self.queue = Queue(self.config)
        self.queue.runners.update(RUNNERS)
        self._components, self._scanning, self._clip, self._checking = [], False, "", False
        self._yt = {"version": "", "latest": "", "updated": False, "busy": False, "progress": 0}

    # ---- facts
    version = Property(str, lambda self: __version__, constant=True)
    dataDir = Property(str, lambda self: str(paths.DATA), constant=True)
    languages = Property("QVariantList", lambda self: i18n.choices(), notify=languageChanged)
    language = Property("QVariantMap", lambda self: i18n.current(), notify=languageChanged)
    musicProfiles = Property("QVariantMap", lambda self: downloader.PROFILES, constant=True)

    # ---- settings
    cfg = Property("QVariantMap", lambda self: self.config.data, notify=configChanged)

    @Slot(str, "QVariant")
    def set(self, key, value):
        value = plain(value)
        if key.endswith("_dir"):
            value = local(value)
        self.config.set(key, value)
        if key.startswith("max_"):
            self.queue.changed()
        if key == "tool_dirs":
            deps.configure(value)
            self.scan()
        if key == "language":
            i18n.use(value)
            self.engine.retranslate()
            self.languageChanged.emit()
        self.configChanged.emit()

    @Slot(str)
    def mute(self, warning):
        self.set("warnings", {**self.config["warnings"], warning: True})

    @Slot(str)
    def resetSection(self, section):
        self.set(section, dict(DEFAULTS[section]))

    @Slot("QVariant", result=str)
    def local(self, url):
        return local(plain(url))

    @Slot("QVariant")
    def importLegacy(self, folder):
        try:
            self.config.import_legacy(local(plain(folder)))
            self.configChanged.emit()
            self.info(translate("Application", "Settings and folders taken over"))
        except UserError as e:
            self.error(e)

    # ---- sign-in
    @Slot()
    def verifyLogin(self):
        self._checking = True
        self.configChanged.emit()

        def done(result):
            self._checking = False
            self.configChanged.emit()
            (self.info if result[0] else self.error)(result[1])
        self.background(lambda: extractor.check_cookies(self.config.auth()), done, lambda text: done((False, text)))
    checking = Property(bool, lambda self: self._checking, notify=configChanged)

    remembered = Property(bool, lambda self: paths.COOKIES.is_file(), notify=configChanged)

    @Slot(bool)
    def rememberCookies(self, on):
        try:
            self.config.remember_cookies(self.config["cookiefile"], on)
        except (UserError, OSError) as e:
            self.error(e)
        self.configChanged.emit()

    # ---- components
    components = Property("QVariantList", lambda self: i18n.localized(self._components), notify=componentsChanged)
    scanning = Property(bool, lambda self: self._scanning, notify=componentsChanged)
    missing = Property("QVariantList", lambda self: [c["label"] for c in self._components if c["required"] and not c["ok"]], notify=componentsChanged)

    @Slot()
    def scan(self):
        self._scanning = True
        self.componentsChanged.emit()

        def done(found):
            self._scanning, self._components = False, found
            self.componentsChanged.emit()
        self.background(deps.status, done)

    @Slot(str)
    def install(self, key):
        if not any(j.kind == "install" and j.spec["component"] == key and j.state not in ("completed", "failed", "cancelled") for j in self.queue.jobs):
            self.queue.add("install", deps.COMPONENTS[key][0], {"component": key})

    # ---- yt-dlp
    ytdlp = Property("QVariantMap", lambda self: {**self._yt, "newer": bool(self._yt["latest"]) and ytdlp.newer(self._yt["latest"], self._yt["version"])},
                     notify=ytdlpChanged)

    def _yt_set(self, **values):
        self._yt = {**self._yt, **values}
        self.ytdlpChanged.emit()

    @Slot(bool)
    def checkYtdlp(self, online):
        def work():
            return {"version": ytdlp.version(), "updated": ytdlp.is_updated(),
                    "latest": ytdlp.latest(self.config["ytdlp_channel"]) if online else ""}
        self._yt_set(busy=online)
        self.background(work, lambda v: self._yt_set(busy=False, **v), lambda text: (self._yt_set(busy=False), self.error(text)))

    @Slot()
    def updateYtdlp(self):
        if self.queue.summary()["active"]:
            return self.error(translate("Application", "First let the active jobs finish or pause them."))
        before = self._yt["version"]
        self._yt_set(busy=True, progress=0)

        def done(version):
            self._yt_set(busy=False, version=version, latest=version, updated=ytdlp.is_updated())
            self.info((translate("Components", "yt-dlp is up to date: {version}") if version == before
                       else translate("Components", "yt-dlp updated to {version}")).put(version=version))
        self.background(lambda: ytdlp.update(self.config["ytdlp_channel"]), done, lambda text: (self._yt_set(busy=False), self.error(text)))

    @Slot()
    def resetYtdlp(self):
        if self.queue.summary()["active"]:
            return self.error(translate("Application", "First let the active jobs finish or pause them."))
        self.background(ytdlp.reset, lambda _: self.checkYtdlp(False))

    # ---- desktop
    @Slot(str)
    def openPath(self, path):
        if not Path(path).exists():
            return self.error(translate("Application", "The file or folder no longer exists."))
        QDesktopServices.openUrl(QUrl.fromLocalFile(path))

    @Slot(str)
    def openUrl(self, url):
        if url.startswith(("http://", "https://")):
            QDesktopServices.openUrl(QUrl(url))

    @Slot(str)
    def reveal(self, path):
        p = Path(path)
        if not p.exists():
            p = p.parent
        if not p.exists():
            return self.error(translate("Application", "The file or folder no longer exists."))
        if p.is_dir():
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(p)))
        elif os.name == "nt":
            subprocess.Popen(f'explorer /select,"{p}"')  # explorer parses this itself; the path comes from the disk
        elif sys.platform == "darwin":
            subprocess.Popen(["open", "-R", str(p)])
        else:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(p.parent)))

    @Slot(result=str)
    def clipboard(self):
        return QGuiApplication.clipboard().text()

    @Slot(str)
    def copy(self, text):
        QGuiApplication.clipboard().setText(text)
        self._clip = text
        self.info(translate("Application", "Copied"))

    @Slot()
    def lookAtClipboard(self):
        """Offer a freshly copied link when the window becomes active. Nothing runs in the background."""
        if not self.config["clipboard"]:
            return
        text = QGuiApplication.clipboard().text().strip()
        if text != self._clip and len(text) < 2000 and "\n" not in text and urls_in(text) == [text]:
            self.clipboardFound.emit(text)
        self._clip = text

    @Slot(str, result=int)
    def linkCount(self, text):
        return len(urls_in(text))

    # ---- log
    @Slot(int, result="QVariantList")
    def logSince(self, serial):
        return logs.since(serial)

    @Slot()
    def saveLog(self):
        self.reveal(str(logs.export()))

    # ---- end
    @Slot()
    def shutdown(self):
        self.queue.close()
        filemeta.et.close()


def build(argv):
    """-> (qt application, engine, controller). The caller keeps them alive."""
    paths.ensure()
    logs.start()
    QQuickStyle.setStyle("Basic")
    qt = QGuiApplication.instance() or QGuiApplication(argv)
    qt.setApplicationName("MediaFetch")
    qt.setApplicationVersion(__version__)
    qt.setDesktopFileName("cz.atrixx.michaljef.mediafetch")
    qt.setWindowIcon(QIcon(str(paths.PACKAGE / "assets" / "icon.png")))
    engine = QQmlApplicationEngine()
    app = App(engine)
    i18n.use(app.config["language"])
    engine.addImageProvider("cover", Covers())
    objects = {"App": app, "Queue": QueueController(app, app.queue), "Home": Analyzer(app, "media"), "Music": Analyzer(app, "audio"),
               "Sync": Sync(app), "Library": Library(app), "Convert": Convert(app), "Encode": Encode(app), "Tags": Tags(app), "Cd": Cd(app),
               "Images": Images(app), "Meta": Meta(app), "Inspect": Analyzer(app, "media")}
    app.objects = objects
    app.languageChanged.connect(objects["Queue"].refresh)
    app.languageChanged.connect(app.componentsChanged)
    for name, value in objects.items():
        engine.rootContext().setContextProperty(name, value)
    engine.addImportPath(str(paths.PACKAGE / "qml"))
    engine.load(QUrl.fromLocalFile(str(paths.PACKAGE / "qml" / "Main.qml")))
    if not engine.rootObjects():
        raise SystemExit("The interface could not be loaded, details are above.")
    qt.aboutToQuit.connect(app.shutdown)
    return qt, engine, app


def self_test(report: Path):
    """Used by packaging/build.py: does the finished program show its window and can it replace yt-dlp?"""
    result = {"ok": False, "version": __version__, "frozen": paths.FROZEN}
    try:
        qt, engine, app = build(sys.argv[:1])
        result["bundled"] = ytdlp.version()
        result["updated"] = ytdlp.update("nightly")
        result["loaded_from_update"] = ytdlp.is_updated()
        ytdlp.reset()
        result["after_reset"] = ytdlp.version()
        result["ok"] = result["loaded_from_update"] and result["after_reset"] == result["bundled"]
        try:  # for information only, the site can be down
            found = extractor.analyze("https://www.youtube.com/watch?v=aqz-KE-bpKQ", False, app.config.auth())
            result["youtube"] = f"{found['title']} ({len(found['formats'])} formats)"
        except Exception as e:
            result["youtube"] = str(e)
        result["components"] = {c["id"]: c["version"] for c in deps.status() if c["ok"]}
        app.shutdown()
    except (Exception, SystemExit) as e:
        result["error"] = f"{type(e).__name__}: {e}"
    report.write_text(json.dumps(result), "utf-8")
    return 0 if result["ok"] else 1


def main():
    if "--version" in sys.argv:
        print(__version__)
        return 0
    if os.name == "nt":  # own taskbar icon instead of the Python one
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("MediaFetch.App")
    if "--self-test" in sys.argv:
        return self_test(Path(sys.argv[sys.argv.index("--self-test") + 1]))
    paths.ensure()
    lock = QLockFile(str(paths.DATA / "running.lock"))
    if not lock.tryLock(100):  # two windows would overwrite each other's queue
        from PySide6.QtWidgets import QApplication, QMessageBox
        _qt = QApplication(sys.argv)
        i18n.use(Config()["language"])
        QMessageBox.information(None, "MediaFetch", i18n.tr(translate("Application", "MediaFetch is already running.")))
        return 1
    qt, engine, app = build(sys.argv)
    app.scan()
    app.checkYtdlp(app.config["check_updates"])
    code = qt.exec()
    del engine
    return code
