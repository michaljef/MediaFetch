"""Drives the real window and saves a picture of every page: python tests/shots.py <folder> [page ...] [--light] [--language=<code>] [--long]

--long makes every text 40 % longer and marks it, so a tight layout or a text without qsTr() is easy to see."""
import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("MEDIAFETCH_HOME", tempfile.mkdtemp(prefix="mediafetch-shots-"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PySide6.QtCore import QEventLoop, QMetaObject, QTimer, QTranslator, Q_ARG, qInstallMessageHandler  # noqa: E402

from mediafetch.ui import app as ui  # noqa: E402

problems = []


def handler(_kind, context, message):
    problems.append(f"{context.file or ''}:{context.line} {message}")


class Longer(QTranslator):
    def translate(self, _context, source, _comment=None, n=-1):
        text = source.replace("%n", str(n)) if n >= 0 else source
        return f"[{text}{'~' * max(3, len(text) * 2 // 5)}]"

    def isEmpty(self):
        return False


def wait(ms):
    loop = QEventLoop()
    QTimer.singleShot(ms, loop.quit)
    loop.exec()


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    out, pages = Path(args[0]), args[1:]
    out.mkdir(parents=True, exist_ok=True)
    qInstallMessageHandler(handler)
    try:
        qt, engine, app = ui.build(sys.argv[:1])
    finally:
        print(*problems, sep="\n")
        problems.clear()
    app.config.set("clipboard", False)
    if "--light" in sys.argv:
        app.set("theme", "light")
    app.set("language", next((a.split("=")[1] for a in sys.argv if a.startswith("--language=")), "en"))
    if "--long" in sys.argv:
        longer = Longer(qt)
        qt.installTranslator(longer)
        engine.retranslate()
        app.languageChanged.emit()
    window = engine.rootObjects()[0]
    app.scan()
    app.checkYtdlp(False)
    for page in pages or ["home", "queue", "music", "library", "tools", "log", "settings", "convert", "encode", "tags", "meta", "images", "inspect", "cd"]:
        QMetaObject.invokeMethod(window, "go", Q_ARG("QVariant", page), Q_ARG("QVariant", None))
        wait(900)
        window.grabWindow().save(str(out / f"{page}.png"))
    print("\n".join(dict.fromkeys(problems)) or "no QML messages", flush=True)
    app.shutdown()
    os._exit(1 if problems else 0)


main()
