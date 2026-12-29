"""Languages of the interface. English is the source, every other language is a compiled Qt translation (localization/).

qsTr() in QML is served by the installed translators. Python texts are translate() messages (core/text.py) that tr() shows.
"""
import json
import sys

from PySide6.QtCore import QCoreApplication, QDateTime, QLocale, QTranslator

from ..core import paths, proc, text
from ..core.logs import log

FOLDER = paths.ROOT / "localization"
COMPILED = FOLDER / "compiled"
_installed: list[QTranslator] = []
_languages: dict[str, dict] = {}
_state = {"code": "en", "automatic": True}


def languages() -> dict[str, dict]:
    """code -> {name, done, total}. Every compiled translation is offered, nothing else has to be registered."""
    if not _languages:
        if not paths.FROZEN:
            _compile_changed()
        try:
            found = json.loads((COMPILED / "languages.json").read_text("utf-8"))
        except (OSError, ValueError):
            found = {}
        _languages.update({"en": {"name": "English", "done": 1, "total": 1}, **found})
    return _languages


def _compile_changed():
    """Running from the source code: a translator sees an edited .ts file after a restart."""
    sources = [*FOLDER.glob("*.ts"), FOLDER / "translations.py"]
    index = COMPILED / "languages.json"
    if index.exists() and all(s.stat().st_mtime < index.stat().st_mtime for s in sources if s.exists()):
        return
    try:
        done = proc.run([sys.executable, FOLDER / "translations.py", "compile"], timeout=60)
        log(done.stdout + done.stderr)
    except Exception as e:  # the application works in English without them
        log(f"Translations were not compiled: {e}", level="error")


def detect() -> str:
    """The first language of the operating system we have, otherwise English."""
    for name in QLocale.system().uiLanguages():
        code = name.replace("_", "-").split("-")[0].lower()
        if code in languages():
            return code
    return "en"


def use(choice: str):
    """'auto' follows the system, anything else was chosen by the user."""
    automatic = choice not in languages()
    code = detect() if automatic else choice
    app = QCoreApplication.instance()
    for t in _installed:
        app.removeTranslator(t)
    _installed.clear()
    for c in dict.fromkeys(("en", code)):  # the last one is asked first, English supplies what is missing (and its plurals)
        translator = QTranslator(app)
        if translator.load(str(COMPILED / f"MediaFetch_{c}.qm")):
            app.installTranslator(translator)
            _installed.append(translator)
    system = QLocale.system()  # also holds the user's own date and number formats
    same = system.name().split("_")[0] == code
    QLocale.setDefault(system if automatic or same else QLocale(code))
    _state.update(code=code, automatic=automatic)
    text.renderer = tr


def percent(code: str) -> int:
    info = languages()[code]
    return info["done"] * 100 // max(info["total"], 1)


def choices() -> list[dict]:
    """For the setting: automatic first, unfinished languages show how far they are."""
    auto = tr(text.translate("Settings", "Automatic: {language}", "language setting").put(language=languages()[detect()]["name"]))
    named = sorted(languages(), key=lambda c: (c != "en", languages()[c]["name"]))
    return [{"id": "auto", "label": auto}] + [
        {"id": c, "label": languages()[c]["name"] + ("" if percent(c) == 100 else f" ({percent(c)} %)")} for c in named]


def current() -> dict:
    return {**_state, "name": languages()[_state["code"]]["name"], "percent": percent(_state["code"])}


# ---- texts
def tr(message) -> str:
    """A translate() message in the chosen language; other strings (names, output of programs) stay as they are."""
    if isinstance(message, text.Size):
        return size(message)
    if not isinstance(message, text.Text):
        return message if isinstance(message, str) else str(message)
    if message.parts is not None:
        return message.separator.join(tr(p) for p in message.parts)
    found = QCoreApplication.translate(message.context, message.source, message.comment or None, message.n)
    return text.fill(found, message.n, {k: tr(v) for k, v in message.values.items()})


def localized(data):
    """The same data with every message in it translated."""
    if isinstance(data, dict):
        return {k: localized(v) for k, v in data.items()}
    if isinstance(data, (list, tuple)):
        return [localized(v) for v in data]
    return tr(data) if isinstance(data, (text.Text, text.Size)) else data


# ---- formats
def size(n) -> str:
    return QLocale().formattedDataSize(int(n), 0 if n < 1 << 20 else 1, QLocale.DataSizeFormat.DataSizeTraditionalFormat)


def date(timestamp: float) -> str:
    return QLocale().toString(QDateTime.fromSecsSinceEpoch(int(timestamp)), QLocale.FormatType.ShortFormat)
