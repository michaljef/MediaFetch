"""Behaviour of the original application that must not change."""
import json
import shutil

import pytest

from mediafetch.core import config as config_module
from mediafetch.core.audio import cdexport, metadata, playlists, tags
from mediafetch.core.audio.organizer import Session, load_index
from mediafetch.core.library import duplicates
from mediafetch.core.util import safe

CFG = {"layout": "library", "mode": "Audio", "afmt": "best", "abr": "auto", "res": "best", "vfmt": "best", "cover": True, "items": ""}


class Ydl:
    def __init__(self, base):
        self.base = base

    def prepare_filename(self, info):
        return str(self.base / info["mt_group"] / info["mt_folder"] / f"{info['mt_prefix']}{info['title']}{info['mt_suffix']} [{info['id']}].mp3")


def session(base, ctx, **cfg):
    s = Session(base, {**CFG, **cfg}, ctx)
    s.ydl = Ydl(base)
    return s


def item(n=1, vid="abcdefghijk", pid="PLxyz", **more):
    return {"id": vid, "title": "Song", "duration": 5, "playlist_id": pid, "playlist_index": n, "playlist_title": "Mix",
            "playlist_count": 2, **more}


def test_standard_layout(tmp_path, ctx):
    f = session(tmp_path, ctx).fields(item(3, album="Real"))
    assert (f["mt_group"], f["mt_folder"], f["mt_prefix"]) == ("albums-playlists", "Mix", "3 - ")
    f = session(tmp_path, ctx).fields({"id": "x", "title": "Song"})
    assert (f["mt_group"], f["mt_folder"], f["mt_prefix"]) == ("individually", "", "")


def test_smart_layout(tmp_path, ctx):
    s = session(tmp_path, ctx, smart=True)
    assert s.fields(item(3, album="Real"))["mt_folder"] == "Real"
    assert s.fields(item(3))["mt_folder"] == "Mix"
    assert s.fields(item(3))["mt_prefix"] == ""
    assert s.fields(item(3, pid="OLAK5uy_1", album="Real"))["mt_prefix"] == "3 - "


def test_playlist_position_is_never_a_track_number(tmp_path, ctx):
    assert not {"track_number", "disc_number", "meta_track"} & set(session(tmp_path, ctx).fields(item(7)))


def put(base, media, name):
    path = base / name
    path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(media / "song.mp3", path)
    return path


def test_existing_file_is_recognised_and_indexed(tmp_path, media, ctx):
    path = put(tmp_path, media, "albums-playlists/Mix/1 - Song [abcdefghijk].mp3")
    s = session(tmp_path, ctx)
    assert "Already downloaded" in s.skip_existing(item())
    index = json.loads((tmp_path / ".library.json").read_text("utf-8"))
    assert index["files"]["abcdefghijk"][0] == {"path": "albums-playlists/Mix/1 - Song [abcdefghijk].mp3", "size": path.stat().st_size}
    assert session(tmp_path, ctx, force=True).skip_existing(item()) is None
    assert session(tmp_path, ctx, afmt="flac").skip_existing(item()) is None  # wrong format


def test_standard_checks_folder_smart_checks_library(tmp_path, media, ctx):
    put(tmp_path, media, "albums-playlists/Other/Song [abcdefghijk].mp3")
    assert session(tmp_path, ctx).skip_existing(item()) is None
    assert session(tmp_path, ctx, smart=True).skip_existing(item())


def test_damaged_file_is_renamed_not_deleted(tmp_path, media, ctx):
    path = put(tmp_path, media, "albums-playlists/Mix/1 - Song [abcdefghijk].mp3")
    path.write_bytes(path.read_bytes()[:9000])
    assert session(tmp_path, ctx).skip_existing(item()) is None
    assert not path.exists() and path.with_name(path.name + ".broken").exists()


def test_unsuitable_file_is_kept_and_new_one_gets_suffix(tmp_path, media, ctx):
    put(tmp_path, media, "albums-playlists/Mix/1 - Song [abcdefghijk].mp3")
    info = item()
    session(tmp_path, ctx, afmt="flac").prepare(info)
    assert info["mt_suffix"] == " (flac-auto)"


def test_m3u8_partial_run_keeps_older_entries(tmp_path, media, ctx):
    for n, vid in enumerate(("aaaaaaaaaaa", "bbbbbbbbbbb"), 1):
        put(tmp_path, media, f"albums-playlists/Mix/Song{n} [{vid}].mp3")
    s = session(tmp_path, ctx, smart=True)
    assert all(s.skip_existing(item(n, v)) for n, v in ((1, "aaaaaaaaaaa"), (2, "bbbbbbbbbbb")))
    s.write()
    target = next((tmp_path / "albums-playlists" / "_Playlists").glob("*.m3u8"))
    assert len(playlists.read_m3u8(target)) == 2
    s = session(tmp_path, ctx, smart=True)
    s.skip_existing(item(1, "aaaaaaaaaaa"))
    s.write()
    assert len(playlists.read_m3u8(target)) == 2
    assert "../Mix/Song1" in target.read_text("utf-8")


def test_damaged_index_is_backed_up(tmp_path):
    (tmp_path / ".library.json").write_text("{broken", "utf-8")
    load_index(tmp_path)
    assert next(tmp_path.glob(".library.broken-*.json")).read_text("utf-8") == "{broken"


def test_album_needs_permission():
    assert metadata.album_of({"playlist_title": "Mix"}, False) == ("", "")
    assert metadata.album_of({"playlist_title": "Mix"}, True) == ("Mix", "playlist")


def test_compare_playlist():
    local = {"1": {"id": "a", "label": "A"}, "2": {"id": "b", "label": "B"}}
    r = playlists.compare(local, [{"id": "a", "title": "A", "index": 1}, {"id": "c", "title": "C", "index": 2}, {"id": "c", "title": "C", "index": 3}])
    assert [x["id"] for x in r["new"]] == ["c", "c"] and r["removed"][0]["id"] == "b" and r["duplicates"][0]["id"] == "c"


def editor(files, base, **kw):
    return {"files": [str(f) for f in files], "tags": {}, "overrides": {}, "cover": "", "fit": "crop", "number": False,
            "from_name": False, "by_album": True, "overwrite": False, "to": "keep", "base": str(base), **kw}


@pytest.mark.parametrize("fmt", ["mp3", "m4a", "flac", "opus", "ogg", "wav"])
def test_editor_all_formats(tmp_path, media, ctx, fmt):
    from PIL import Image
    Image.new("RGB", (300, 200), "red").save(tmp_path / "c.png")
    src = tmp_path / "s.mp3"
    shutil.copy(media / "song.mp3", src)
    before = src.read_bytes()
    tags.save_job(editor([src], tmp_path, tags={"genre": "Žánr", "artist": ""}, to=fmt, cover=str(tmp_path / "c.png")), ctx)
    out = tmp_path / "edited" / "Demo" / f"s.{fmt}"
    got = tags.read_tags(out)
    assert got["title"] == "Song" and got["artist"] == "Tester" and got["genre"] == "Žánr"  # empty field changed nothing
    assert src.read_bytes() == before
    if fmt != "wav":
        assert tags.embedded_cover(out)[:4] == b"\x89PNG"


def test_editor_overrides_and_overwrite(tmp_path, media, ctx):
    files = [shutil.copy(media / "song.mp3", tmp_path / f"{n}.mp3") for n in "ab"]
    tags.save_job(editor(files, tmp_path, tags={"title": "shared", "album": "X"}, number=True, overwrite=True,
                         overrides={str(files[1]): {"title": "Mine"}}), ctx)
    a, b = map(tags.read_tags, files)
    assert (a["title"], a["track"], a["album"]) == ("Song", "1", "X") and (b["title"], b["track"]) == ("Mine", "2")


def test_cd_export(tmp_path, media, ctx):
    items = [{"path": str(media / "song.mp3"), "tags": tags.read_tags(media / "song.mp3")}] * 1
    for fmt in ("wav", "flac"):
        cdexport.job({"items": items, "format": fmt, "base": str(tmp_path)}, ctx)
        from mediafetch.core.convert import probe
        s = probe(tmp_path / "cd-export" / "Demo" / f"01 - Song.{fmt}")["streams"][0]
        assert (s["sample_rate"], s["channels"], s["sample_fmt"]) == ("44100", 2, "s16")


def test_cd_checks():
    t = {"a": {"title": "a", "artist": "x", "album": "y", "track": "1", "_seconds": 3000}, "b": {"track": "1", "album": "y", "_seconds": 3000}}
    assert [c["key"] for c in cdexport.check(["a", "b"], t)] == ["missing", "duplicates", "length"]
    assert cdexport.split_discs(["a", "b"], t) == [["a"], ["b"]]


def test_legacy_settings_are_imported(tmp_path, monkeypatch):
    old = {"audio_dir": "D:/Music", "login": "firefox", "download": {"smart": True, "afmt": "mp3", "abr": "320", "res": "720", "vfmt": "mkv"}}
    (tmp_path / "settings.json").write_text(json.dumps(old), "utf-8")
    monkeypatch.setattr(config_module.paths, "DATA", tmp_path)
    c = config_module.Config()
    assert c["audio_dir"] == "D:/Music" and c["audio"]["smart"] and c["audio"]["profile"] == "custom" and c["media"]["height"] == "720"
    assert json.loads((tmp_path / "settings.json").read_text("utf-8")) == old


def test_duplicates(tmp_path):
    for n in "ab":
        (tmp_path / f"{n} [abcdefghijk].mp3").write_bytes(b"x")
    assert len(duplicates(tmp_path)[0]["files"]) == 2


def test_safe_names():
    assert safe('a<b>:"c?. ') == "a_b___c_" and safe("CON") == "_CON"
