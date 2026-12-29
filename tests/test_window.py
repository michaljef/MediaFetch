"""Drives the real window: every page has to load silently, typing and the main buttons have to end in a file."""
import os
import shutil
import time

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from mutagen import File  # noqa: E402
from PySide6.QtCore import Q_ARG, QCoreApplication, QEvent, QEventLoop, QMetaObject, Qt, QTimer, qInstallMessageHandler  # noqa: E402
from PySide6.QtGui import QKeyEvent  # noqa: E402

from mediafetch.ui import app as ui  # noqa: E402

PAGES = ["home", "queue", "music", "library", "tools", "convert", "encode", "tags", "meta", "images", "cd", "inspect", "log", "settings"]


class Window:
    def __init__(self):
        self.messages = []
        qInstallMessageHandler(self.message)
        self.qt, self.engine, self.app = ui.build(["test"])
        self.root = self.engine.rootObjects()[0]

    def message(self, kind, where, text):
        if not text.startswith("QFontDatabase"):  # the platform without a screen has no fonts
            self.messages.append(f"{where.file}:{where.line} {text}")

    def wait(self, ms=200):
        loop = QEventLoop()
        QTimer.singleShot(ms, loop.quit)
        loop.exec()

    def until(self, ready, seconds=30):
        end = time.time() + seconds
        while not ready() and time.time() < end:
            self.wait(50)
        assert ready(), "timed out"

    def go(self, page, payload=None):
        QMetaObject.invokeMethod(self.root, "go", Q_ARG("QVariant", page), Q_ARG("QVariant", payload))
        self.wait(400)

    def items(self, parent=None):
        for x in (parent or self.root.contentItem()).childItems():
            if x.isVisible():
                yield x
                yield from self.items(x)

    def press(self, text):
        button = next(x for x in self.items() if x.property("text") == text and x.metaObject().indexOfSignal("clicked()") >= 0)
        assert button.isEnabled(), f"{text} is disabled"
        QMetaObject.invokeMethod(button, "clicked")
        self.wait()

    def type(self, hint, text):
        field = next(x for x in self.items() if x.property("placeholderText") == hint)
        field.forceActiveFocus()
        for c in text:
            QCoreApplication.sendEvent(self.root, QKeyEvent(QEvent.Type.KeyPress, 0, Qt.KeyboardModifier.NoModifier, c))
        self.wait(50)

    def job(self, press):
        before = len(self.app.queue.jobs)
        self.press(press)
        self.until(lambda: len(self.app.queue.jobs) > before and self.app.queue.jobs[-1].state in ("completed", "failed", "warnings"))
        job = self.app.queue.jobs[-1]
        assert job.state == "completed", job.error
        return job


@pytest.fixture(scope="module")
def window(qt, tmp_path_factory):
    w = Window()
    out = tmp_path_factory.mktemp("out")
    for name in ("video", "audio", "tools"):
        w.app.set(f"{name}_dir", str(out / name))
    w.app.set("clipboard", False)
    w.app.set("language", "cs")
    yield w
    w.app.shutdown()
    qInstallMessageHandler(None)


def test_pages_load_without_messages(window):
    for language in ("cs", "de", "en"):  # German is not translated yet and has to work anyway
        window.app.set("language", language)
        for page in PAGES:
            window.go(page)
    window.app.set("language", "cs")
    assert not window.messages


def test_tags_are_typed_and_saved(window, media, tmp_path):
    song = tmp_path / "song.mp3"
    shutil.copy(media / "song.mp3", song)
    window.go("tags", [str(song)])
    window.until(lambda: any(x.property("placeholderText") == "Demo" for x in window.items()))
    window.type("Demo", "Zcela nové album ")
    job = window.job("Uložit")
    assert str(File(job.outputs[0], easy=True)["album"][0]) == "Zcela nové album"
    assert str(File(song, easy=True)["album"][0]) == "Demo"
    assert not window.messages


def test_convert_from_the_page(window, media):
    window.go("convert", [str(media / "clip.mp4")])
    window.until(lambda: any(x.property("text") == "MP3" for x in window.items()))
    window.press("MP3")
    assert window.job("Převést na MP3").outputs[0].endswith(".mp3")
    assert not window.messages
