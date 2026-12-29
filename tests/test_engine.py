import io
import json
import os
import threading
import time
import zipfile
from pathlib import Path

import pytest
from PIL import Image

from mediafetch.core import convert, deps, downloader, extractor, filemeta, handbrake, images, jobs, logs, paths, ytdlp
from mediafetch.core.audio import tags
from mediafetch.core.config import DEFAULTS, Config
from mediafetch.core.util import UserError, parse_rate, parse_time


@pytest.fixture
def queue(tmp_path, monkeypatch):
    monkeypatch.setattr(jobs.paths, "DATA", tmp_path / "data")
    config = Config()
    config.data.update(video_dir=str(tmp_path / "video"), audio_dir=str(tmp_path / "audio"))
    q = jobs.Queue(config)
    q.runners.update(media=downloader.media_job, audio=downloader.audio_job, encode=handbrake.job, convert=convert.job)
    yield q
    q.close()


def wait(q, job, states=jobs.FINISHED, timeout=60):
    end = time.time() + timeout
    while time.time() < end:
        if job.state in states and (job.state not in jobs.FINISHED or job.id not in q.active):
            return job
        time.sleep(0.02)
    raise AssertionError(f"timeout in {job.state}: {job.status}")


# ---- queue

def test_queue_limits_order_and_retry(queue):
    running, peak, gate = [], [], threading.Event()

    def work(spec, ctx):
        running.append(1)
        peak.append(len(running))
        gate.wait(5)
        running.pop()
        if spec["fail"] and not spec.setdefault("tried"):
            spec["tried"] = True
            raise UserError("nope")
    queue.runners["media"] = work
    all_jobs = [queue.add("media", str(n), {"fail": n == 0}) for n in range(5)]
    time.sleep(0.2)
    assert sum(j.state in jobs.ACTIVE for j in all_jobs) == 2
    gate.set()
    for j in all_jobs:
        wait(queue, j)
    assert max(peak) == 2 and all_jobs[0].state == jobs.FAILED and all_jobs[0].error == "nope"
    queue.retry(all_jobs[0].id)
    assert wait(queue, all_jobs[0]).state == jobs.COMPLETED


def test_unfinished_jobs_return_as_paused(queue):
    queue.runners["media"] = lambda spec, ctx: ctx.event.wait(10) and ctx.check()
    j = queue.add("media", "x", {"url": "u"})
    wait(queue, j, jobs.ACTIVE)
    queue.close()
    again = jobs.Queue(queue.config)
    assert [x.state for x in again.jobs] == [jobs.PAUSED] and not again.active


def test_cancel_kills_child_process(queue):
    j = queue.add("convert", "x", {"files": [], "target": "mp3"})
    wait(queue, j)

    def work(spec, ctx):
        from mediafetch.core import proc
        proc.run(["ffmpeg", "-re", "-f", "lavfi", "-i", "sine=d=60", "-f", "null", "-"])
    queue.runners["convert"] = work
    j = queue.add("convert", "x", {})
    time.sleep(0.5)
    started = time.time()
    queue.cancel(j.id)
    assert wait(queue, j, timeout=5).state == jobs.CANCELLED and time.time() - started < 3


# ---- downloads through the real yt-dlp

def test_media_download_with_metadata_chosen_before(queue, server, tmp_path):
    Image.new("RGB", (400, 300), "blue").save(tmp_path / "c.png")
    j = queue.add("media", "x", {"url": f"{server}/clip.mp4", "mode": "video", "overrides": {"*": {"title": "Můj název", "artist": "Já", "album": "Test"}},
                                 "custom_cover": str(tmp_path / "c.png")})
    assert wait(queue, j).state == jobs.COMPLETED, j.error
    out = Path(j.outputs[0])
    assert out.name.startswith("Můj název [clip]") and out.parent.name == "individually"
    t = tags.read_tags(out)
    assert (t["title"], t["artist"], t["album"]) == ("Můj název", "Já", "Test") and tags.embedded_cover(out)
    again = queue.add("media", "x", {"url": f"{server}/clip.mp4", "mode": "video"})
    assert "already existed: 1" in wait(queue, again).result.lower()


def test_media_trim_audio_and_rename(queue, server):
    j = queue.add("media", "x", {"url": f"{server}/clip.mp4", "mode": "audio", "afmt": "mp3", "abr": "192", "rename": "100% moje"})
    assert wait(queue, j).state == jobs.COMPLETED, j.error
    assert Path(j.outputs[0]).name == "100% moje.mp3"
    j = queue.add("media", "x", {"url": f"{server}/clip.mp4", "mode": "video", "start": "1", "end": "0:03"})
    assert wait(queue, j).state == jobs.COMPLETED, j.error
    assert 1.5 < convert.seconds(convert.probe(j.outputs[0])) < 2.6


def test_audio_library_download_smart(queue, server, tmp_path):
    j = queue.add("audio", "x", {"url": f"{server}/song.mp3", "smart": True, "singles_albums": True, "lookup": False,
                                 "overrides": {"*": {"artist": "Kapela", "album": "Deska", "track": "4"}}})
    assert wait(queue, j).state == jobs.COMPLETED, j.error
    out = Path(j.outputs[0])
    assert out.parent == tmp_path / "audio" / "downloaded" / "albums-playlists" / "Deska"
    t = tags.read_tags(out)
    assert (t["artist"], t["album"], t["track"]) == ("Kapela", "Deska", "4")
    assert (tmp_path / "audio" / "downloaded" / ".library.json").is_file()


def test_other_mode_needs_a_choice_and_saves_json(queue, server):
    j = queue.add("media", "x", {"url": f"{server}/clip.mp4", "mode": "other"})
    assert wait(queue, j).state == jobs.FAILED and "at least one" in j.error
    j = queue.add("media", "x", {"url": f"{server}/clip.mp4", "mode": "other", "infojson": True})
    assert wait(queue, j).state == jobs.COMPLETED, j.error
    folder = Path(j.dest) / "extras"
    assert json.loads(next(folder.rglob("*.info.json")).read_text("utf-8"))["id"] == "clip"
    assert not list(folder.rglob("*.mp4"))


def test_failed_download_is_reported(queue, server):
    j = queue.add("media", "x", {"url": f"{server}/missing.mp4"})
    assert wait(queue, j).state == jobs.FAILED and "404" in j.error


def test_analyze(server):
    info = extractor.analyze(f"{server}/clip.mp4", False, {"login": "none"})
    assert info["kind"] == "single" and info["title"] == "clip" and info["formats"]


def test_formats_and_options():
    c = {**DEFAULTS["media"], "height": "1080"}
    assert downloader.video_format(c) == "bv*[height<=1080]+ba/b[height<=1080]"
    assert downloader.video_format({**c, "audio_lang": "__all__", "audio_ids": ["140-1", "140-2"]}).startswith("bv*[height<=1080]+140-1+140-2/")
    keys = [p["key"] for p in downloader.media_opts({**c, "subs": True, "sponsorblock": True})["postprocessors"]]
    assert {"FFmpegEmbedSubtitle", "SponsorBlock", "ModifyChapters", "FFmpegMetadata", "EmbedThumbnail"} <= set(keys)
    assert downloader.custom_args("--geo-bypass-country CZ -R 7")["retries"] == 7
    for bad in ("--exec calc", "--config-locations x", "-o /x", "--plugin-dirs x", "http://a.b", "--nonsense"):
        with pytest.raises(UserError):
            downloader.custom_args(bad)


# ---- tools

@pytest.mark.parametrize("target,copy", [("mkv", True), ("webm", False), ("mp4", False), ("avi", False), ("gif", False), ("mp3", False),
                                         ("flac", False), ("png", False)])
def test_convert(tmp_path, media, ctx, target, copy):
    r = convert.job({"files": [str(media / "clip.mp4")], "target": target, "dest": str(tmp_path), "copy": copy, "quality": "small",
                     "start": "1", "end": "2"}, ctx)
    assert "1" in r and [p.name for p in tmp_path.iterdir()] == [f"clip.{target}"]


def test_convert_never_overwrites(tmp_path, media, ctx):
    for _ in range(2):
        convert.job({"files": [str(media / "song.mp3")], "target": "mp3", "dest": str(tmp_path)}, ctx)
    assert sorted(p.name for p in tmp_path.iterdir()) == ["song (2).mp3", "song.mp3"]


def png(color=(255, 0, 0, 128)):
    b = io.BytesIO()
    Image.new("RGBA", (40, 40), color).save(b, "PNG")
    return b.getvalue()


def test_images_like_stahovac(tmp_path, media, server, ctx):
    (media / "a.png").write_bytes(png())
    items = [f"{server}/a.png", str(media / "a.png"), f"{server}/none.png"]
    base = {"items": items, "dest": str(tmp_path), "zip": True}
    r = images.job({**base, "discordify": True, "nogif": True}, ctx)
    assert r == "Saved: 2 · Failed: 1"
    with zipfile.ZipFile(ctx.job.outputs[-1]) as z:
        assert z.namelist() == ["a.webp", "a_1.webp", "_errors.txt"]
        assert Image.open(io.BytesIO(z.read("a.webp"))).n_frames == 2
    images.job({**base, "zip": False, "convert": "jpg", "rename": True}, ctx)
    assert sorted(p.name for p in Path(ctx.job.outputs[-1]).iterdir()) == ["1.jpg", "2.jpg", "_errors.txt"]
    assert images.discordify(png())[1] == ".gif"
    assert images.urls_from('<img alt="x" src="https://a.b/c.png?x=1&amp;y=2">', "") == ["https://a.b/c.png?x=1&y=2"]


needs_handbrake = pytest.mark.skipif(not deps.find("HandBrakeCLI"), reason="HandBrakeCLI not installed")


def test_linux_downloads_folder_is_translated(tmp_path, monkeypatch):
    monkeypatch.setattr(paths.sys, "platform", "linux")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    assert paths._downloads() == Path.home() / "Downloads"
    (tmp_path / "user-dirs.dirs").write_text('XDG_MUSIC_DIR="$HOME/Hudba"\nXDG_DOWNLOAD_DIR="$HOME/Stažené"\n', "utf-8")
    assert paths._downloads() == Path.home() / "Stažené"


@needs_handbrake
def test_handbrake(queue, media, tmp_path):
    assert "x264" in [e["id"] for e in handbrake.encoders()] and "medium" in handbrake.speeds("x264") and "Fast 1080p30" in handbrake.presets()
    before = (media / "clip.mp4").read_bytes()
    assert handbrake.add_jobs(queue, [str(media / "clip.mp4")], "social", str(tmp_path / "out")) == 1
    j = wait(queue, queue.jobs[-1])
    assert j.state == jobs.COMPLETED, j.error
    assert Path(j.outputs[0]).name == "clip [Social media].mp4" and (media / "clip.mp4").read_bytes() == before
    handbrake.add_jobs(queue, [str(media / "clip.mp4")], "social", str(tmp_path / "out"))
    assert "Skipped" in wait(queue, queue.jobs[-1]).result
    assert len(list((tmp_path / "out").iterdir())) == 1


@needs_handbrake
@pytest.mark.parametrize("key", list(handbrake.BUILTIN))
def test_handbrake_profiles(key, media, tmp_path, ctx):
    handbrake.job({"input": str(media / "clip.mp4"), "profile": key, "dest": str(tmp_path)}, ctx)


def test_handbrake_profile_files(tmp_path):
    key = handbrake.save_profile("Můj", {**handbrake.BASE, "quality": 30})
    handbrake.export_profile(key, tmp_path / "p.json")
    assert handbrake.profile(handbrake.import_profile(tmp_path / "p.json"))["settings"]["quality"] == 30
    (tmp_path / "hb.json").write_text(json.dumps({"PresetList": [{"Folder": True, "ChildrenArray": [{"PresetName": "GUI"}]}]}), "utf-8")
    p = handbrake.profile(handbrake.import_profile(tmp_path / "hb.json"))
    assert p["settings"]["preset"] == "GUI" and Path(p["settings"]["preset_file"]).is_file()
    handbrake.delete_profile(key)


needs_exiftool = pytest.mark.skipif(not deps.find("exiftool"), reason="exiftool not installed")


@needs_exiftool
def test_filemeta_photo_and_undo(tmp_path):
    p = tmp_path / "foto.jpg"
    Image.new("RGB", (50, 50), "green").save(p)
    original = p.read_bytes()
    filemeta.save(str(p), {"title": "Čeština", "gps": "50.1, 14.4", "keywords": "a, b"}, {})
    d = filemeta.load(str(p))
    basic = {b["id"]: b["value"] for b in d["basic"]}
    assert basic["title"] == "Čeština" and basic["gps"].startswith("50.1") and basic["keywords"] == "a, b"
    filemeta.strip_gps(str(p))
    assert not filemeta.load(str(p))["gps"]
    filemeta.strip_all(str(p))
    assert not {b["id"]: b["value"] for b in filemeta.load(str(p))["basic"]}["title"]
    for _ in range(3):
        filemeta.undo(str(p))
    assert p.read_bytes() == original


def test_filemeta_audio(tmp_path, media):
    p = tmp_path / "s.mp3"
    p.write_bytes((media / "song.mp3").read_bytes())
    filemeta.save(str(p), {"title": "Nový"}, {})
    assert tags.read_tags(p)["title"] == "Nový" and tags.read_tags(p)["artist"] == "Tester"


# ---- the rest

def test_secrets_are_masked():
    text = logs.mask("Cookie: SID=abc; https://user:pw@host/x?access_token=zzz&a=1")
    assert "abc" not in text and "pw" not in text and "zzz" not in text


def test_parsers():
    assert parse_time("1:02:03") == 3723 and parse_time("") is None and parse_rate("1.5M") == 1572864 and parse_rate("x") is None
    with pytest.raises(UserError):
        parse_time("abc")
    assert ytdlp.newer("2026.12.12", "2026.8.19") and not ytdlp.newer("2026.8.19", "2026.08.19")


@pytest.mark.skipif(not os.environ.get("MEDIAFETCH_TEST_NET"), reason="set MEDIAFETCH_TEST_NET=1 to use the network")
def test_ytdlp_update_and_reset(tmp_path, monkeypatch):
    monkeypatch.setattr(ytdlp.paths, "RUNTIME", tmp_path)
    monkeypatch.setattr(ytdlp, "CURRENT", tmp_path / "current.json")
    monkeypatch.setattr(ytdlp, "_module", None)
    bundled = ytdlp.version()
    new = ytdlp.update("nightly")
    assert ytdlp.is_updated() and ytdlp.newer(new, bundled)
    ytdlp.reset()
    assert ytdlp.version() == bundled and not ytdlp.is_updated()
