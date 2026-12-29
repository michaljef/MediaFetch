"""Image downloader and converter. The conversion part comes from stahovac.py unchanged."""
import io
import os
import re
import urllib.parse
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

from PIL import Image

from .text import join, shown, translate
from .util import UserError, unique

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/130.0 Safari/537.36")

MIME_EXT = {
    "image/jpeg": ".jpg", "image/png": ".png", "image/gif": ".gif",
    "image/webp": ".webp", "image/avif": ".avif", "image/svg+xml": ".svg",
    "image/bmp": ".bmp", "image/tiff": ".tiff", "image/apng": ".apng",
    "image/x-icon": ".ico", "image/vnd.microsoft.icon": ".ico",
}
FMT_EXT = {"JPEG": ".jpg", "MPO": ".jpg", "PNG": ".png", "GIF": ".gif", "WEBP": ".webp",
           "BMP": ".bmp", "TIFF": ".tiff", "ICO": ".ico", "AVIF": ".avif"}
TARGETS = {"png": "PNG", "jpg": "JPEG", "webp": "WEBP", "gif": "GIF", "bmp": "BMP", "tiff": "TIFF"}
ANIM_TARGETS = {"GIF", "WEBP"}          # formáty, které umí animaci
NO_ALPHA = {"JPEG", "BMP"}              # formáty bez průhlednosti -> bílé pozadí
LOSSY_SRC = {"JPEG", "MPO", "WEBP"}     # zdroje, u kterých nemá smysl ukládat bezeztrátově


# ---------- stahování ----------
def download(url):
    p = urllib.parse.urlparse(url)
    headers = {"User-Agent": UA, "Accept": "image/avif,image/webp,image/apng,image/*,*/*;q=0.8"}
    if p.scheme in ("http", "https"):
        headers["Referer"] = f"{p.scheme}://{p.netloc}/"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read(), r.headers.get_content_type()


# ---------- převody ----------
def is_animated(im):
    return getattr(im, "is_animated", False) and getattr(im, "n_frames", 1) > 1

def load_frames(im, all_frames):
    frames, durs = [], []
    count = getattr(im, "n_frames", 1) if all_frames else 1
    for i in range(count):
        im.seek(i)
        frames.append(im.convert("RGBA"))
        durs.append(max(int(im.info.get("duration") or 100), 20))
    return frames, durs

def flatten(rgba):
    bg = Image.new("RGB", rgba.size, (255, 255, 255))
    bg.paste(rgba, mask=rgba.getchannel("A"))
    return bg

def gif_frame(rgba):
    """RGBA -> paletový snímek, index 255 vyhrazený pro průhlednost."""
    alpha = rgba.getchannel("A")
    p = rgba.convert("RGB").quantize(colors=255, method=Image.Quantize.MEDIANCUT,
                                     dither=Image.Dither.FLOYDSTEINBERG)
    pal = p.getpalette()[:765]
    p.putpalette(pal + [0] * (768 - len(pal)))
    transparent = alpha.getextrema()[0] < 128
    if transparent:
        p.paste(255, mask=alpha.point(lambda a: 255 if a < 128 else 0))
    return p, transparent

def save_gif(frames, durs, buf):
    conv = [gif_frame(f) for f in frames]
    imgs = [c[0] for c in conv]
    kw = {"transparency": 255} if any(c[1] for c in conv) else {}
    if len(imgs) > 1:
        imgs[0].save(buf, "GIF", save_all=True, append_images=imgs[1:], duration=durs,
                     loop=0, disposal=2, optimize=False, **kw)
    else:
        imgs[0].save(buf, "GIF", optimize=False, **kw)

def convert(data, target, webp_kw=None):
    im = Image.open(io.BytesIO(data))
    fmt = im.format
    tfmt = TARGETS[target]
    animated = is_animated(im)

    # už je ve správném formátu -> nechat originál (bez ztráty kvality)
    if fmt in ("JPEG", "MPO") and tfmt == "JPEG":
        return data, ".jpg"
    if fmt == tfmt and (not animated or tfmt in ANIM_TARGETS):
        return data, FMT_EXT[fmt]

    frames, durs = load_frames(im, all_frames=animated and tfmt in ANIM_TARGETS)
    buf = io.BytesIO()
    if tfmt == "GIF":
        save_gif(frames, durs, buf)
    elif tfmt == "WEBP":
        kw = webp_kw or {"quality": 90}
        if len(frames) > 1:
            frames[0].save(buf, "WEBP", save_all=True, append_images=frames[1:],
                           duration=durs, loop=0, method=4, **kw)
        else:
            frames[0].save(buf, "WEBP", method=4, **kw)
    elif tfmt in NO_ALPHA:
        img = flatten(frames[0])
        if tfmt == "JPEG":
            img.save(buf, "JPEG", quality=92, optimize=True)
        else:
            img.save(buf, "BMP")
    else:  # PNG, TIFF – umí průhlednost
        frames[0].save(buf, tfmt)
    return buf.getvalue(), "." + target

def fake_animated_webp(im):
    """Statický obrázek -> animovaný WEBP se 2 snímky (Discord ho pak bere jako animovaný).

    Druhý snímek se liší v rohu 2x2 px změnou průhlednosti (alfa kanál WEBP ukládá
    bezeztrátově, takže rozdíl přežije i ztrátové kódování a Discordí překódování/zmenšení).
    Dřív se měnil 1 pixel o 1 odstín – ztrátový enkodér takový rozdíl považoval za šum,
    snímky sloučil a z JPG/WEBP vznikl obyčejný statický obrázek.
    """
    im.seek(0)
    f1 = im.convert("RGBA")
    f2 = f1.copy()
    w, h = f1.size
    px = f2.load()
    for x in range(max(0, w - 2), w):
        for y in range(max(0, h - 2), h):
            r, g, b, a = px[x, y]
            px[x, y] = (r, g, b, a - 40 if a >= 128 else a + 40)
    kw = {"quality": 95, "alpha_quality": 100} if im.format in LOSSY_SRC else {"lossless": True}
    buf = io.BytesIO()
    # kmax=1: každý snímek je celý klíčový snímek, enkodér ho nemůže zredukovat/sloučit
    f1.save(buf, "WEBP", save_all=True, append_images=[f2], duration=[500, 500],
            loop=0, method=4, kmax=1, allow_mixed=False, minimize_size=False, **kw)
    out = buf.getvalue()
    if getattr(Image.open(io.BytesIO(out)), "n_frames", 1) < 2:
        raise ValueError(translate("ImageDownloader", "the animated WEBP could not be created (frames were merged)"))
    return out, ".webp"


def discordify(data, nogif=False):
    """
    Bez NOGIF: GIF a animovaný WEBP nechá, animovaný APNG -> animovaný WEBP, statické -> GIF.
    S NOGIF:   GIF a animovaný WEBP nechá, animovaný APNG -> bezeztrátový animovaný WEBP,
               statické -> animovaný WEBP se 2 snímky.
    """
    im = Image.open(io.BytesIO(data))
    if im.format == "GIF":
        return data, ".gif"
    if is_animated(im):
        if im.format == "WEBP":
            return data, ".webp"
        if nogif:
            return convert(data, "webp", webp_kw={"lossless": True})
        return convert(data, "webp")   # APNG (a jiné animované formáty) -> animovaný WEBP
    if nogif:
        return fake_animated_webp(im)
    return convert(data, "gif")


# ---------- zpracování jedné položky ----------
def clean(name):
    name = "".join(c for c in name if c not in '<>:"/\\|?*' and ord(c) > 31).strip()[:80]
    return name or "obrazek"


def base_name(item):
    if not is_url(item):
        n, e = os.path.splitext(os.path.basename(item))
        return n, e.lower()
    p = urllib.parse.urlparse(item)
    if p.scheme == "data":
        return "obrazek", ""
    n, e = os.path.splitext(os.path.basename(urllib.parse.unquote(p.path)))
    return n, e.lower()


def is_url(item):
    return bool(re.match(r"https?:|data:image/", item))


def process(item, opts):
    label = item[:300]
    try:
        if is_url(item):
            data, ctype = download(item)
            if ctype.startswith("text/"):
                raise ValueError(translate("ImageDownloader", "not an image (the server returned {type})").put(type=ctype))
        else:
            data, ctype = Path(item).read_bytes(), ""
    except Exception as e:
        return {"label": label, "error": str(e)}
    base, orig_ext = base_name(item)
    res = {"label": label, "base": base, "ext": MIME_EXT.get(ctype) or orig_ext or sniff(data), "data": data}
    if opts.get("convert") or opts.get("discordify"):
        try:
            if opts.get("convert"):
                res["data"], res["ext"] = convert(data, opts["convert"])
            else:
                res["data"], res["ext"] = discordify(data, nogif=bool(opts.get("nogif")))
        except Exception as e:
            res["note"] = translate("ImageDownloader", "could not convert ({error}), saved in the original format").put(error=e)
    return res


def sniff(data):
    try:
        return FMT_EXT.get(Image.open(io.BytesIO(data)).format, ".bin")
    except Exception:
        return ".bin"


URL_RE = re.compile(r"(https?://[^\s\"'<>]+|data:image/[^\s\"'<>]+)")


def urls_from(html: str, text: str) -> list[str]:
    """What a drag from a web page contains: <img> sources first, then plain links."""
    from html import unescape
    found = [unescape(m) for m in re.findall(r"<img[^>]+?src\s*=\s*[\"']([^\"']+)", html or "", re.I)]
    return list(dict.fromkeys(u for u in found if is_url(u))) or list(dict.fromkeys(URL_RE.findall(text or "")))


def job(spec, ctx):
    """spec: items (URLs and paths), convert, discordify, nogif, rename, zip, dest."""
    items, folder = spec["items"], Path(spec["dest"])
    if not items:
        raise UserError(translate("ImageDownloader", "Add at least one image."))
    folder.mkdir(parents=True, exist_ok=True)
    stamp, used, log = datetime.now().strftime("%Y-%m-%d-%H-%M-%S"), set(), []
    ok = failed = notes = 0
    target = unique(folder / (f"images_{stamp}.zip" if spec["zip"] else f"images_{stamp}"))
    partial = target.with_name(target.name + ".partial")
    archive = zipfile.ZipFile(partial, "w", zipfile.ZIP_STORED) if spec["zip"] else None
    if not archive:
        target.mkdir()

    def write(name, data):
        if archive:
            archive.writestr(name, data)
        else:
            (target / name).write_bytes(data)
    pool = ThreadPoolExecutor(8)
    try:
        for n, r in enumerate(pool.map(lambda it: process(it, spec), items), 1):  # keeps the order
            ctx.check()
            ctx.update(progress=n / len(items) * 100, status=f"[{n}/{len(items)}]")
            if "error" in r:
                failed += 1
                log.append(translate("ImageDownloader", "ERROR: {name}\n  -> {error}").put(name=r['label'], error=r['error']))
                continue
            ok += 1
            if spec.get("rename"):
                name = f"{ok}{r['ext']}"
            else:
                stem, i = clean(r["base"]), 1
                name = stem + r["ext"]
                while name.lower() in used:
                    name, i = f"{stem}_{i}{r['ext']}", i + 1
                used.add(name.lower())
            write(name, r["data"])
            if r.get("note"):
                notes += 1
                log.append(translate("ImageDownloader", "NOTE: {name} ({file})\n  -> {note}").put(
                    name=r['label'], file=name, note=r['note']))
        if log:
            write("_errors.txt", "\n\n".join(map(shown, log)).encode("utf-8"))
            ctx.log("\n".join(log), "downloader", "warning")
        if archive:
            archive.close()
            os.replace(partial, target)
    finally:
        pool.shutdown(wait=False, cancel_futures=True)
        if archive:
            archive.close()
            partial.unlink(missing_ok=True)
    ctx.output(target)
    if not ok:
        raise UserError(join("\n", [translate("ImageDownloader", "No image could be saved."), log[0]]))
    return join(" · ", [
        translate("ImageDownloader", "Saved: {count}").put(count=ok),
        failed and translate("ImageDownloader", "Failed: {count}").put(count=failed),
        notes and translate("ImageDownloader", "Not converted: {count}").put(count=notes)])
