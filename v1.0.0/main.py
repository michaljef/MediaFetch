#!/usr/bin/env python3
"""YT Downloader + editor tagů.
pip install -U "yt-dlp[default]" mutagen ; v PATH: ffmpeg, ffprobe, deno (nebo node).
Dále: pip install -U pillow"""
import base64, json, os, queue, re, shutil, subprocess, sys, tempfile, threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

try:
    import yt_dlp
    from yt_dlp.postprocessor.metadataparser import MetadataParserPP
    from yt_dlp.utils import DownloadCancelled
    from mutagen.oggopus import OggOpus
    from mutagen.oggvorbis import OggVorbis
    from mutagen.flac import Picture
    from PIL import Image, ImageOps
except ImportError as e:
    sys.exit(f'Chybí knihovna ({e}). Spusť: pip install -U "yt-dlp[default]" mutagen pillow')

TEST_URL = "https://youtu.be/dQw4w9WgXcQ"
NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
AUDIO_EXT = {".mp3", ".m4a", ".flac", ".opus", ".ogg"}
FIELDS = [("title", "Název"), ("artist", "Umělec"), ("album_artist", "Umělec alba"),
          ("album", "Album"), ("date", "Rok"), ("genre", "Žánr"), ("track", "Číslo stopy")]


class Cfg(dict):
    """Slovník tkinter proměnných."""
    def var(self, key, value):
        self[key] = (tk.BooleanVar if isinstance(value, bool) else tk.StringVar)(value=value)
        return self[key]

    def values_now(self):
        return {k: v.get() for k, v in self.items()}


def build_opts(c, log, hook):
    audio = c["mode"] == "Audio"
    pps, opts = [], {}
    actions = [(MetadataParserPP.Actions.INTERPRET, src, rx) for src, rx in [
        ("%(track_number,playlist_index|)s", r"(?P<track_number>\d+)"),
        ("%(release_year|)s", r"(?P<meta_date>\d{4})"),
        ("%(artists.0|)s", r"(?P<meta_album_artist>.+)")]]
    if c["album_pl"]:
        actions.append((MetadataParserPP.Actions.INTERPRET,
                        "%(album,playlist_title|)s", r"(?P<album>.+)"))
    if c["meta"]:
        pps.append({"key": "MetadataParser", "when": "pre_process", "actions": actions})
    if c["cover"]:
        opts["writethumbnail"] = True
        pps.append({"key": "FFmpegThumbnailsConvertor", "format": "png", "when": "before_dl"})
        if audio and c["square"]:
            opts["postprocessor_args"] = {"thumbnailsconvertor+ffmpeg_o":
                                          ["-vf", "crop='min(iw,ih)':'min(iw,ih)'"]}
    if audio:
        opts["format"] = "bestaudio/best"
        pp = {"key": "FFmpegExtractAudio", "preferredcodec": c["afmt"]}
        if c["abr"] != "auto":
            pp["preferredquality"] = c["abr"]
        pps.append(pp)
    else:
        h = "" if c["res"] == "nejlepší" else f"[height<={c['res']}]"
        opts["format"] = f"bv*{h}+ba/b{h}"
        opts["merge_output_format"] = c["vfmt"]
        if c["vfmt"] == "mp4":  # H.264 + AAC přehraje i Discord
            opts["format_sort"] = ["res", "fps", "vcodec:h264", "acodec:aac"]
    if c["meta"]:
        pps.append({"key": "FFmpegMetadata", "add_metadata": True, "add_chapters": True})
    if c["cover"]:
        pps.append({"key": "EmbedThumbnail"})

    opts.update({
        "paths": {"home": c["out"]},
        "outtmpl": "%(playlist_title|Jednotlivé)s/%(playlist_index&{} - |)s%(title).150s [%(id)s].%(ext)s",
        "noplaylist": not c["playlist"], "ignoreerrors": "only_download",
        "windowsfilenames": True, "postprocessors": pps, "logger": log,
        "progress_hooks": [hook], "noprogress": True,
        "js_runtimes": {"deno": {}, "node": {}},
    })
    if c["items"].strip():
        opts["playlist_items"] = c["items"].strip()
    if c["login"] == "cookies.txt":
        opts["cookiefile"] = c["cookiefile"]
    elif c["login"] != "žádné":
        opts["cookiesfrombrowser"] = (c["login"],)
    return opts


def read_tags(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format_tags:stream_tags",
                        "-of", "json", str(path)], capture_output=True, text=True,
                       encoding="utf-8", creationflags=NOWIN)
    data = json.loads(r.stdout or "{}")
    tags = {}
    for part in data.get("streams", [])[:1] + [data.get("format", {})]:
        tags.update({k.lower(): v for k, v in part.get("tags", {}).items()})
    return tags


def prepare_cover(src, mode, dest=None, size=1000):
    """Libovolný obrázek -> čtvercový RGB baseline JPEG."""
    with Image.open(src) as im:
        im = ImageOps.exif_transpose(im).convert("RGBA")
    flat = Image.new("RGB", im.size, "white")
    flat.paste(im, mask=im.getchannel("A"))
    side = min(size, min(flat.size) if mode == "oříznout" else max(flat.size))
    fit = ImageOps.fit if mode == "oříznout" else ImageOps.pad
    out = fit(flat, (side, side), Image.LANCZOS)
    if dest is None:
        fd, dest = tempfile.mkstemp(suffix=".jpg")
        os.close(fd)
    out.save(dest, "JPEG", quality=90, progressive=False)
    return dest


def target_path(src, out_dir, album):
    """Kam uložit soubor. album=None znamená bez podsložky."""
    folder = Path(out_dir) if out_dir else src.parent
    if album is not None:
        name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", album).strip(" .")[:120] or "Neznámé album"
        if out_dir or folder.name != name:
            folder = folder / name
    folder.mkdir(parents=True, exist_ok=True)
    dest, n = folder / src.name, 2
    while dest != src and dest.exists():  # cizí soubor nepřepisovat
        dest, n = folder / f"{src.stem} ({n}){src.suffix}", n + 1
    return dest


def write_tags(path, tags, cover, dest):
    path = Path(path)
    ext = path.suffix.lower()
    ogg = {".opus": OggOpus, ".ogg": OggVorbis}.get(ext)
    pictures = list(ogg(path).get("metadata_block_picture", [])) if ogg else []
    fd, tmp = tempfile.mkstemp(suffix=ext, dir=dest.parent)
    os.close(fd)
    cmd = ["ffmpeg", "-y", "-v", "error", "-i", str(path)]
    if cover and not ogg:
        cmd += ["-i", cover, "-map", "0:a", "-map", "1:v:0", "-c", "copy"]
    else:
        cmd += ["-map", "0:a"] + ([] if ogg else ["-map", "0:v?"]) + ["-c", "copy"]
    if not ogg:
        cmd += ["-disposition:v", "attached_pic", "-metadata:s:v", "comment=Cover (front)"]
    cmd += ["-map_metadata", "0"]
    flag = "-metadata:s:a:0" if ogg else "-metadata"
    for k, v in tags.items():
        cmd += [flag, f"{k}={v}"]
    if ext == ".mp3":
        cmd += ["-id3v2_version", "3"]
    try:
        r = subprocess.run(cmd + [tmp], capture_output=True, text=True, encoding="utf-8",
                           errors="replace", creationflags=NOWIN)
        if r.returncode:
            raise RuntimeError(r.stderr.strip()[-400:])
        if ogg:  # ffmpeg neumí zapsat obal do Ogg, udělá to mutagen
            if cover:
                jpg = Path(cover).read_bytes()
                pic = Picture()
                pic.data, pic.type, pic.mime = jpg, 3, "image/jpeg"
                pictures = [base64.b64encode(pic.write()).decode()]
            if pictures:
                f = ogg(tmp)
                f["metadata_block_picture"] = pictures
                f.save()
        os.replace(tmp, dest)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


class App:
    def __init__(self, root):
        self.root, self.q, self.cancel = root, queue.Queue(), threading.Event()
        self.busy, self.files = False, []
        root.title("YT Downloader & Tag Editor")
        root.geometry("940x860")
        nb = ttk.Notebook(root)
        nb.pack(fill="both", expand=True, padx=8, pady=8)
        dl, ed = ttk.Frame(nb, padding=8), ttk.Frame(nb, padding=8)
        nb.add(dl, text="Stahování")
        nb.add(ed, text="Metadata a obaly")
        self.build_download(dl)
        self.build_editor(ed)
        self.bar = ttk.Progressbar(root, maximum=100)
        self.bar.pack(fill="x", padx=8)
        self.status = tk.StringVar(value="Připraveno.")
        ttk.Label(root, textvariable=self.status).pack(anchor="w", padx=8)
        self.logbox = tk.Text(root, height=8, state="disabled")
        self.logbox.pack(fill="x", padx=8, pady=(0, 8))
        self.poll()

    def build_download(self, f):
        self.c = c = Cfg()
        f.columnconfigure((1, 3), weight=1)
        ttk.Label(f, text="Odkazy (video, playlist, album, YT Music), jeden na řádek:").grid(
            row=0, column=0, columnspan=4, sticky="w")
        self.urls = tk.Text(f, height=5)
        self.urls.grid(row=1, column=0, columnspan=4, sticky="nsew", pady=4)

        def combo(row, col, label, key, values, default):
            ttk.Label(f, text=label).grid(row=row, column=col, sticky="w", padx=4, pady=3)
            ttk.Combobox(f, textvariable=c.var(key, default), values=values,
                         state="readonly").grid(row=row, column=col + 1, sticky="ew")

        combo(2, 0, "Typ", "mode", ["Audio", "Video"], "Audio")
        combo(2, 2, "Přihlášení", "login", ["žádné", "firefox", "chrome", "edge", "brave",
                                             "opera", "vivaldi", "cookies.txt"], "žádné")
        combo(3, 0, "Formát audia", "afmt", ["best", "m4a", "mp3", "opus", "flac"], "best")
        combo(3, 2, "Bitrate (při překódování)", "abr", ["auto", "320", "256", "192", "128"], "auto")
        combo(4, 0, "Rozlišení videa", "res",
              ["nejlepší", "2160", "1440", "1080", "720", "480", "360"], "1080")
        combo(4, 2, "Kontejner videa", "vfmt", ["mp4", "mkv"], "mp4")
        for row, label, key, default, pick in [
                (5, "Výstupní složka", "out", str(Path.home() / "Downloads" / "YT"),
                 filedialog.askdirectory),
                (6, "Soubor cookies.txt", "cookiefile", "", filedialog.askopenfilename)]:
            ttk.Label(f, text=label).grid(row=row, column=0, sticky="w", padx=4, pady=3)
            var = c.var(key, default)
            ttk.Entry(f, textvariable=var).grid(row=row, column=1, columnspan=2, sticky="ew")
            ttk.Button(f, text="Vybrat...",
                       command=lambda v=var, p=pick: v.set(p() or v.get())).grid(row=row, column=3, sticky="w")
        ttk.Label(f, text="Položky playlistu (např. 1-5,8)").grid(row=7, column=0, sticky="w", padx=4)
        ttk.Entry(f, textvariable=c.var("items", "")).grid(row=7, column=1, sticky="ew")
        for i, (key, text, default) in enumerate([
                ("playlist", "Stáhnout celý playlist", True), ("meta", "Vložit metadata", True),
                ("cover", "Vložit obal", True), ("square", "Oříznout obal na čtverec", True),
                ("album_pl", "Chybějící album = název playlistu", True)]):
            ttk.Checkbutton(f, text=text, variable=c.var(key, default)).grid(
                row=8 + i // 2, column=(i % 2) * 2, columnspan=2, sticky="w")
        ttk.Button(f, text="Stáhnout", command=self.start_download).grid(row=11, column=2, sticky="e", pady=8)
        ttk.Button(f, text="Zrušit", command=self.cancel.set).grid(row=11, column=3, sticky="w")
        ttk.Button(f, text="Ověřit cookies", command=self.check_cookies).grid(row=11, column=0, sticky="w")

    def build_editor(self, f):
        f.columnconfigure(0, weight=1)
        f.rowconfigure(1, weight=1)
        top = ttk.Frame(f)
        top.grid(row=0, column=0, columnspan=2, sticky="w")
        for text, cmd in [("Přidat soubory...", self.add_files), ("Přidat složku...", self.add_folder),
                          ("Nahoru", lambda: self.move(-1)), ("Dolů", lambda: self.move(1)),
                          ("Odebrat", self.remove), ("Vyčistit", self.clear)]:
            ttk.Button(top, text=text, command=cmd).pack(side="left", padx=2)
        self.lb = tk.Listbox(f, selectmode="extended", exportselection=False)
        self.lb.grid(row=1, column=0, sticky="nsew", pady=6)
        self.lb.bind("<<ListboxSelect>>", self.load_selected)
        form = ttk.Frame(f, padding=(8, 6))
        form.grid(row=1, column=1, sticky="n")
        self.t = Cfg()
        for i, (key, label) in enumerate(FIELDS):
            ttk.Label(form, text=label).grid(row=i, column=0, sticky="w")
            ttk.Entry(form, textvariable=self.t.var(key, ""), width=30).grid(row=i, column=1, pady=2)
        self.cover, self.number = tk.StringVar(), tk.BooleanVar()
        self.from_name = tk.BooleanVar()
        ttk.Button(form, text="Vybrat obal...", command=lambda: self.cover.set(
            filedialog.askopenfilename(filetypes=[("Obrázky", "*.jpg *.jpeg *.png *.webp")]))
        ).grid(row=7, column=0, pady=4)
        ttk.Label(form, textvariable=self.cover, wraplength=220).grid(row=7, column=1, sticky="w")
        ttk.Checkbutton(form, text="Číslovat stopy podle pořadí", variable=self.number).grid(
            row=8, column=0, columnspan=2, sticky="w")
        ttk.Checkbutton(form, text="Název z názvu souboru", variable=self.from_name).grid(
            row=9, column=0, columnspan=2, sticky="w")
        self.fit, self.out_dir = tk.StringVar(value="oříznout"), tk.StringVar()
        self.album_dir = tk.BooleanVar()
        ttk.Label(form, text="Nečtvercový obal").grid(row=10, column=0, sticky="w")
        ttk.Combobox(form, textvariable=self.fit, values=["oříznout", "doplnit okraje"],
                     state="readonly").grid(row=10, column=1, sticky="ew")
        ttk.Button(form, text="Uložit převedený obal jako JPG...", command=self.export_cover).grid(
            row=11, column=0, columnspan=2, pady=4)
        ttk.Label(form, text="Výstupní složka").grid(row=12, column=0, sticky="w")
        ttk.Entry(form, textvariable=self.out_dir, width=30).grid(row=12, column=1)
        ttk.Button(form, text="Vybrat složku...", command=lambda: self.out_dir.set(
            filedialog.askdirectory() or self.out_dir.get())).grid(row=13, column=1, sticky="w")
        ttk.Checkbutton(form, text="Uložit do složky s názvem alba", variable=self.album_dir).grid(
            row=14, column=0, columnspan=2, sticky="w")
        ttk.Button(form, text="Uložit (vybrané, jinak vše)", command=self.save).grid(
            row=15, column=0, columnspan=2, pady=8)
        ttk.Label(form, text="Prázdné pole tagu = beze změny.\nBez složky a podsložky se přepíšou originály.").grid(
            row=16, column=0, columnspan=2)

    def export_cover(self):
        if not self.cover.get():
            return messagebox.showinfo("Obal", "Nejdřív vyber obrázek.")
        dest = filedialog.asksaveasfilename(defaultextension=".jpg", initialfile="cover.jpg",
                                            filetypes=[("JPEG", "*.jpg")])
        if dest:
            try:
                prepare_cover(self.cover.get(), self.fit.get(), dest)
                self.log(f"Obal uložen: {dest}")
            except Exception as e:
                self.log(f"CHYBA obalu: {e}")

    def refresh(self):
        self.lb.delete(0, "end")
        for p in self.files:
            self.lb.insert("end", p.name)

    def add(self, paths):
        for p in map(Path, paths):
            if p.suffix.lower() in AUDIO_EXT and p not in self.files:
                self.files.append(p)
        self.refresh()

    def add_files(self):
        self.add(filedialog.askopenfilenames(filetypes=[("Audio", "*.mp3 *.m4a *.flac *.opus *.ogg")]))

    def add_folder(self):
        d = filedialog.askdirectory()
        if d:
            natural = lambda p: [(len(s), s) for s in p.stem.lower().split()]
            self.add(sorted(Path(d).iterdir(), key=natural))

    def move(self, step):
        sel = list(self.lb.curselection())
        for i in (sel if step < 0 else sel[::-1]):
            j = i + step
            if 0 <= j < len(self.files) and j not in sel:
                self.files[i], self.files[j] = self.files[j], self.files[i]
                sel[sel.index(i)] = j
        self.refresh()
        for i in sel:
            self.lb.selection_set(i)

    def remove(self):
        if self.busy:
            return
        for i in self.lb.curselection()[::-1]:
            del self.files[i]
        self.refresh()

    def clear(self):
        self.files.clear()
        self.cover.set("")
        for v in self.t.values():
            v.set("")
        self.refresh()

    def load_selected(self, _=None):
        sel = self.lb.curselection()
        if len(sel) == 1:
            try:
                tags = read_tags(self.files[sel[0]])
            except Exception as e:
                return self.log(f"Nelze přečíst tagy: {e}")
            for k, v in self.t.items():
                v.set(tags.get(k, ""))

    def save(self):
        sel = self.lb.curselection() or range(len(self.files))
        files = [self.files[i] for i in sel]
        if not files:
            return
        base = {k: v.strip() for k, v in self.t.values_now().items() if v.strip()}
        if len(files) > 1:
            base.pop("title", None)
            base.pop("track", None)
        cover, number, from_name = self.cover.get(), self.number.get(), self.from_name.get()
        out_dir, by_album = self.out_dir.get().strip(), self.album_dir.get()
        fit = self.fit.get()
        where = "do zvoleného umístění (originály zůstanou)" if out_dir or by_album else "přepsáním originálů"
        if not messagebox.askyesno("Uložit", f"Uložit {len(files)} souborů {where}?"):
            return

        def job():
            jpg = prepare_cover(cover, fit) if cover else ""
            for n, p in enumerate(files, 1):
                if self.cancel.is_set():
                    break
                tags = dict(base)
                if number:
                    tags["track"] = f"{n}/{len(files)}"
                if from_name:
                    tags["title"] = p.stem
                try:
                    album = None
                    if by_album:
                        album = tags.get("album") or read_tags(p).get("album", "")
                    dest = target_path(p, out_dir, album)
                    write_tags(p, tags, jpg, dest)
                    self.log(f"Uloženo: {dest}")
                except Exception as e:
                    self.log(f"CHYBA {p.name}: {e}")
                self.q.put(("progress", n / len(files) * 100))
            if jpg:
                os.remove(jpg)
        self.run(job)

    def check_cookies(self):
        login, cookiefile = self.c["login"].get(), self.c["cookiefile"].get()
        if login == "žádné":
            return messagebox.showinfo("Cookies", "Vyber prohlížeč nebo cookies.txt v poli Přihlášení.")
        if login == "cookies.txt":
            if not Path(cookiefile).is_file():
                return messagebox.showinfo("Cookies", "Vyber existující soubor cookies.txt.")
            auth = ["--cookies", cookiefile]
        else:
            auth = ["--cookies-from-browser", login]
        cmd = [sys.executable, "-m", "yt_dlp", *auth, "--simulate", "--skip-download",
               "--verbose", "--no-playlist", "--js-runtimes", "node", TEST_URL]

        def job():
            self.q.put(("status", "Ověřuji cookies..."))
            r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                               errors="replace", timeout=180, creationflags=NOWIN,
                               env={**os.environ, "PYTHONIOENCODING": "utf-8"})
            out = r.stdout + r.stderr
            self.log(out)
            if "cookies are no longer valid" in out:
                res = "Cookies už NEPLATÍ, exportuj je znovu."
            elif r.returncode:
                res = "Test selhal, podrobnosti jsou v logu."
            elif "Found YouTube account cookies" not in out:
                res = "Video jde načíst, ale v cookies NENÍ přihlášený účet."
            elif "Detected YouTube Premium" in out:
                res = "Přihlášení OK, Premium rozpoznáno."
            else:
                res = "Přihlášení OK, Premium nerozpoznáno."
            self.log("VÝSLEDEK: " + res)
            self.q.put(("result", res))
        self.run(job)

    def start_download(self):
        urls = self.urls.get("1.0", "end").split()
        cfg = self.c.values_now()
        if not urls:
            return messagebox.showinfo("Odkazy", "Vlož aspoň jeden odkaz.")

        def hook(d):
            if self.cancel.is_set():
                raise DownloadCancelled()
            total = d.get("total_bytes") or d.get("total_bytes_estimate")
            if total:
                self.q.put(("progress", d.get("downloaded_bytes", 0) / total * 100))
            self.q.put(("status", Path(d.get("filename", "")).name))

        def job():
            with yt_dlp.YoutubeDL(build_opts(cfg, self, hook)) as ydl:
                ydl.download(urls)
        self.run(job)

    def run(self, job):
        if self.busy:
            return messagebox.showinfo("Počkej", "Už něco běží.")
        self.busy, self.result = True, None
        self.cancel.clear()

        def wrapper():
            try:
                self.q.put(("status", "Pracuji..."))
                job()
                self.q.put(("finished", None))
            except DownloadCancelled:
                self.q.put(("status", "Zrušeno."))
            except Exception as e:
                self.log(f"CHYBA: {e}")
                self.q.put(("status", "Selhalo."))
            finally:
                self.q.put(("done", None))
        threading.Thread(target=wrapper, daemon=True).start()

    # logger pro yt-dlp
    def log(self, msg):
        self.q.put(("log", str(msg)))

    def debug(self, msg):
        if not msg.startswith("[debug]"):
            self.log(msg)

    info = warning = error = log

    def poll(self):
        while not self.q.empty():
            kind, val = self.q.get()
            if kind == "log":
                self.logbox.config(state="normal")
                self.logbox.insert("end", val + "\n")
                self.logbox.see("end")
                self.logbox.config(state="disabled")
            elif kind == "status":
                self.status.set(val)
            elif kind == "progress":
                self.bar["value"] = val
            elif kind == "result":
                self.result = val
            elif kind == "finished":
                self.status.set(self.result or "Hotovo (případné chyby jsou v logu).")
            else:
                self.busy = False
        self.root.after(100, self.poll)


if __name__ == "__main__":
    root = tk.Tk()
    missing = [t for t in ("ffmpeg", "ffprobe") if not shutil.which(t)]
    if missing:
        messagebox.showwarning("Chybí nástroje", "V PATH chybí: " + ", ".join(missing))
    App(root)
    root.mainloop()