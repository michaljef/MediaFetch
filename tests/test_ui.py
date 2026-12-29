import json
import re
import shutil
import sys
from pathlib import Path

import pytest
from PySide6.QtCore import QCoreApplication, QLocale

from mediafetch.core import jobs, text
from mediafetch.core.text import Size, join, translate
from mediafetch.core.util import UserError
from mediafetch.ui import i18n
from mediafetch.ui.downloads import ranges, urls_in

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "localization"))
import translations  # noqa: E402


@pytest.fixture
def language():
    app = QCoreApplication([])
    yield i18n.use
    i18n.use("en")
    app.shutdown()  # test_window.py starts the real application in the same process


def test_translation_files_are_valid_and_current(capsys):
    assert translations.check() == 0
    assert "has changed" not in capsys.readouterr().out  # otherwise: python localization/translations.py update


def test_no_text_is_hardcoded():
    qml = re.compile(r'(?<![.\w])(?:text|title|subtitle|label|hint|note|placeholderText|tip)\s*:\s*"([^"]*[A-Za-z]{3}[^"]*)"')
    names = {"MediaFetch", "GitHub", "cs,en", "--retries 10", "https://…", "Nightly", "Deezer", "Firefox", "Opus", "WebM", "SponsorBlock", "FFmpeg", "HandBrake", "yt-dlp ", "MediaFetch "}
    bad = [(p.name, s) for p in (ROOT / "mediafetch" / "qml").rglob("*.qml") for s in qml.findall(p.read_text("utf-8"))
           if s not in names and re.search("[a-z]{3}", s) and not s.startswith(("%(", "https://", "{"))]
    py = re.compile(r'(?:Error|\.info|\.error)\(f?"([^"]*[A-Za-z]{3}[^"]*)"')
    bad += [(p.name, s) for p in (ROOT / "mediafetch").rglob("*.py") for s in py.findall(p.read_text("utf-8"))
            if s not in ("loaded from a wrong place", "not an object")]  # caught inside the engine, nobody sees them
    assert not bad


def test_plurals_values_and_fallback(language):
    files = [translate("Common", "%n file(s)", "", n) for n in (1, 3, 5)]
    language("cs")
    assert [i18n.tr(f) for f in files] == ["1 soubor", "3 soubory", "5 souborů"]
    error = UserError(translate("Components", "{name} is missing. Install it in Settings → Components.").put(name="ffmpeg"))
    assert i18n.tr(str(error)) == "Chybí ffmpeg. Doinstaluj ho v Nastavení → Komponenty."
    assert i18n.tr(join("\n", [translate("Downloader", "The video is private."), "Private video"])) == "Video je soukromé.\nPrivate video"
    assert i18n.localized({"size": Size(1536 * 1024), "name": "Done"}) == {"size": QLocale().formattedDataSize(1536 * 1024, 1, QLocale.DataSizeFormat.DataSizeTraditionalFormat), "name": "Done"}
    for code in ("en", "de"):  # German is not translated yet
        language(code)
        assert [i18n.tr(f) for f in files] == ["1 file", "3 files", "5 files"]
    language("de")
    assert i18n.size(1536 * 1024).startswith("1,5") and i18n.current()["code"] == "de" and not i18n.current()["automatic"]


def test_system_language_is_used_until_the_user_chooses(language, monkeypatch):
    wanted = []
    monkeypatch.setattr(i18n.QLocale, "uiLanguages", lambda self: wanted)
    for wanted, code in ((["cs-CZ"], "cs"), (["fr-FR", "sk-SK"], "sk"), (["ja-JP"], "en"), ([], "en")):
        language("auto")
        assert i18n.current()["code"] == code and i18n.current()["automatic"]
    labels = {c["id"]: c["label"] for c in i18n.choices()}
    assert labels["auto"] == "Automatic: English" and labels["cs"] == "Čeština" and "(" in labels["sk"]


def test_messages_survive_a_restart(language):
    message = join(" · ", [translate("Common", "%n file(s)", "", 2), translate("Downloader", "Failed: {count}").put(count=1), Size(2048)])
    stored = json.loads(json.dumps(jobs.packed({"title": message, "error": "plain", "spec": {"a": 1}})))
    back = jobs.unpacked(stored)
    language("cs")
    assert i18n.tr(back["title"]).startswith("2 soubory · Selhalo: 1 · 2") and back["error"] == "plain" and back["spec"] == {"a": 1}
    assert text.unpack({"nonsense": 1}) == ""


def test_broken_translation_never_stops_the_build(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(translations, "HERE", tmp_path)
    monkeypatch.setattr(translations, "COMPILED", tmp_path / "compiled")
    source = (ROOT / "localization" / "MediaFetch_cs.ts").read_text("utf-8")
    broken = source.replace("Chybí {name}. Doinstaluj", "Chybí {jmeno}. Doinstaluj")
    assert broken != source
    (tmp_path / "MediaFetch_cs.ts").write_text(broken, "utf-8")
    (tmp_path / "MediaFetch_de.ts").write_text("<TS><context>", "utf-8")
    shutil.copy(ROOT / "localization" / "MediaFetch_en.ts", tmp_path)
    assert translations.check() == 2
    translations.compile_all()
    index = json.loads((tmp_path / "compiled" / "languages.json").read_text("utf-8"))
    assert set(index) == {"cs", "en"} and index["cs"]["done"] == index["cs"]["total"] - 1
    assert "placeholders differ" in capsys.readouterr().out


def test_update_keeps_translations(tmp_path, monkeypatch):
    target = tmp_path / "MediaFetch_cs.ts"
    text_before = (ROOT / "localization" / "MediaFetch_cs.ts").read_text("utf-8")
    target.write_text(text_before.replace("<source>Queue</source>", "<source>Old name of the queue</source>"), "utf-8")
    monkeypatch.setattr(translations, "HERE", tmp_path)
    translations.update()
    after = target.read_text("utf-8")
    assert "Chybí {name}. Doinstaluj" in after and "Old name of the queue" in after


def test_links_and_ranges():
    assert urls_in("a https://x.y/1, youtu.be/abc\nhttps://x.y/1") == ["https://x.y/1", "https://youtu.be/abc"]
    assert urls_in("lofi hip hop") == [] and ranges([3, 1, 2, 7]) == "1-3,7"
