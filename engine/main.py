#!/usr/bin/env python3
"""YT Downloader, tag editor and CD exporter. Start with launch.bat or launch.sh."""
import base64, os, queue, shutil, subprocess, sys, tempfile, threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

try:
    import yt_dlp
    from yt_dlp.postprocessor.metadataparser import MetadataParserPP
    from yt_dlp.utils import DownloadCancelled
    from mutagen.oggopus import OggOpus
    from mutagen.oggvorbis import OggVorbis
    from mutagen.flac import FLAC, Picture
    from mutagen.id3 import APIC, ID3
    from mutagen.mp4 import MP4, MP4Cover
    from PIL import Image, ImageOps
except ImportError as e:
    sys.exit(f"Missing library ({e}). Run launch.bat or launch.sh.")

from extras import (clock, cookie_help, embedded_cover, transcode,
                    AUDIO_EXT, CACHE, NOWIN, ROOT, CDTab, folder_files, load_settings,
                    read_tags, safe, save_settings, sort_tracks)

TEST_URL = "https://youtu.be/dQw4w9WgXcQ"
FIELDS = [("title", "Title"), ("artist", "Artist"), ("album_artist", "Album artist"),
          ("album", "Album"), ("date", "Year"), ("genre", "Genre"), ("track", "Track number")]


class Cfg(dict):
    """Dictionary of tkinter variables."""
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
        h = "" if c["res"] == "best" else f"[height<={c['res']}]"
        opts["format"] = f"bv*{h}+ba/b{h}"
        opts["merge_output_format"] = c["vfmt"]
        if c["vfmt"] == "mp4":  # H.264 + AAC also plays in Discord
            opts["format_sort"] = ["res", "fps", "vcodec:h264", "acodec:aac"]
    if c["meta"]:
        pps.append({"key": "FFmpegMetadata", "add_metadata": True, "add_chapters": True})
    if c["cover"]:
        pps.append({"key": "EmbedThumbnail"})

    opts.update({
        "paths": {"home": c["out"]},
        "outtmpl": "%(playlist_title|individually)s/%(playlist_index&{} - |)s%(title).150s [%(id)s].%(ext)s",
        "noplaylist": not c["playlist"], "ignoreerrors": "only_download",
        "windowsfilenames": True, "postprocessors": pps, "logger": log,
        "progress_hooks": [hook], "noprogress": True,
        "js_runtimes": {"deno": {}, "node": {}},
    })
    if c["items"].strip():
        opts["playlist_items"] = c["items"].strip()
    if c["login"] == "cookies.txt":
        opts["cookiefile"] = c["cookiefile"]
    elif c["login"] != "none":
        opts["cookiesfrombrowser"] = (c["login"],)
    return opts


def prepare_cover(src, mode, dest=None, size=1000):
    """Any image -> square RGB baseline JPEG."""
    with Image.open(src) as im:
        im = ImageOps.exif_transpose(im).convert("RGBA")
    flat = Image.new("RGB", im.size, "white")
    flat.paste(im, mask=im.getchannel("A"))
    side = min(size, min(flat.size) if mode == "crop" else max(flat.size))
    fit = ImageOps.fit if mode == "crop" else ImageOps.pad
    out = fit(flat, (side, side), Image.LANCZOS)
    if dest is None:
        fd, dest = tempfile.mkstemp(suffix=".jpg")
        os.close(fd)
    out.save(dest, "JPEG", quality=90, progressive=False)
    return dest


def target_path(src, base, album, used):
    folder = base / "edited" / (safe(album or "") or "individually")
    folder.mkdir(parents=True, exist_ok=True)
    dest, n = folder / src.name, 2
    while dest in used:  # two sources with the same name in one run
        dest, n = folder / f"{src.stem} ({n}){src.suffix}", n + 1
    used.add(dest)
    return dest


def set_cover(path, jpg):
    """Embed the JPEG with mutagen in the standard place for each format."""
    data, ext = Path(jpg).read_bytes(), path.suffix.lower()
    pic = Picture()
    pic.data, pic.type, pic.mime = data, 3, "image/jpeg"
    if ext == ".mp3":
        f = ID3(path)
        f.delall("APIC")
        f.add(APIC(encoding=0, mime="image/jpeg", type=3, desc="", data=data))
        return f.save(v2_version=3)
    if ext == ".m4a":
        f = MP4(path)
        f["covr"] = [MP4Cover(data, imageformat=MP4Cover.FORMAT_JPEG)]
    elif ext == ".flac":
        f = FLAC(path)
        f.clear_pictures()
        f.add_picture(pic)
    elif ext in (".opus", ".ogg"):
        f = (OggOpus if ext == ".opus" else OggVorbis)(path)
        f["metadata_block_picture"] = [base64.b64encode(pic.write()).decode()]
    else:
        return
    f.save()


def convert_and_tag(src, tags, jpg, dest):
    keep = {k for k, _ in FIELDS} | {"disc", "comment"}
    merged = {k: v for k, v in read_tags(src).items() if k in keep}
    merged.update(tags)
    with tempfile.TemporaryDirectory() as tmp:
        audio = Path(tmp) / f"audio{dest.suffix}"
        transcode(src, audio)
        old = embedded_cover(src)
        if not jpg and old:
            (Path(tmp) / "old.png").write_bytes(old)
            jpg = prepare_cover(Path(tmp) / "old.png", "pad", Path(tmp) / "old.jpg")
        write_tags(audio, merged, jpg, dest)


def refresh_explorer(path):
    """Tell Windows Explorer to drop its cached thumbnail."""
    if os.name == "nt":
        import ctypes
        ctypes.windll.shell32.SHChangeNotify(0x2000, 0x0005, ctypes.c_wchar_p(str(path)), None)


def write_tags(path, tags, cover, dest):
    path = Path(path)
    ext = path.suffix.lower()
    ogg = {".opus": OggOpus, ".ogg": OggVorbis}.get(ext)
    pictures = list(ogg(path).get("metadata_block_picture", [])) if ogg else []
    fd, tmp = tempfile.mkstemp(suffix=ext, dir=dest.parent)
    os.close(fd)
    cmd = ["ffmpeg", "-y", "-v", "error", "-i", str(path), "-map", "0:a", "-c", "copy"]
    if not ogg and ext != ".wav":
        cmd += ["-map", "0:v?", "-disposition:v", "attached_pic"]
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
        if ogg and pictures:
            f = ogg(tmp)
            f["metadata_block_picture"] = pictures
            f.save()
        if cover:
            set_cover(Path(tmp), cover)
        os.replace(tmp, dest)
        refresh_explorer(dest)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


class App:
    def __init__(self, root):
        self.root, self.q, self.cancel = root, queue.Queue(), threading.Event()
        self.busy, self.files = False, []
        self.settings, self.session, self.overrides = load_settings(), set(), {}
        self.tag_cache = {}
        root.title("YT Downloader, Tag Editor & CD Export")
        top = ttk.Frame(root, padding=(8, 8, 8, 0))
        top.pack(fill="x")
        self.out = tk.StringVar(value=self.settings.get("output", str(ROOT / "output")))
        ttk.Label(top, text="Output folder").pack(side="left")
        ttk.Entry(top, textvariable=self.out).pack(side="left", fill="x", expand=True, padx=6)
        ttk.Button(top, text="Change...", command=self.pick_output).pack(side="left")
        root.geometry("1040x860")
        root.protocol("WM_DELETE_WINDOW", self.close)
        ttk.Style().configure("Big.TButton", padding=(22, 7), font=("", 11, "bold"))
        nb = ttk.Notebook(root)
        nb.pack(fill="both", expand=True, padx=8, pady=8)
        dl, ed = ttk.Frame(nb, padding=8), ttk.Frame(nb, padding=8)
        nb.add(dl, text="Download")
        nb.add(ed, text="Metadata & covers")
        self.build_download(dl)
        self.build_editor(ed)
        self.nb, self.editor_tab = nb, ed
        self.cd = CDTab(nb, self)
        nb.add(self.cd, text="CD export")
        self.bar = ttk.Progressbar(root, maximum=100)
        self.bar.pack(fill="x", padx=8)
        self.status = tk.StringVar(value="Ready.")
        ttk.Label(root, textvariable=self.status).pack(anchor="w", padx=8)
        self.logbox = tk.Text(root, height=6, state="disabled")
        self.logbox.pack(fill="x", padx=8, pady=(0, 8))
        self.poll()

    def build_download(self, f):
        self.c = c = Cfg()
        buttons = ttk.Frame(f)
        buttons.pack(side="bottom", anchor="e", pady=(8, 0))
        for text, cmd in [("Download", self.start_download), ("Cancel", self.cancel.set)]:
            ttk.Button(buttons, text=text, command=cmd, style="Big.TButton").pack(side="left", padx=4)
        ttk.Label(f, text="Links (video, playlist, album, YT Music), one per line:").pack(anchor="w")
        self.urls = tk.Text(f, height=5)
        self.urls.pack(fill="both", expand=True, pady=4)

        def section(parent, title, column=None):
            box = ttk.LabelFrame(parent, text=title, padding=6)
            if column is None:
                box.pack(fill="x", pady=3)
            else:
                box.grid(row=0, column=column, sticky="nsew", padx=(0, 6) if column == 0 else 0)
            box.columnconfigure(1, weight=1)
            return box

        def combo(box, row, label, key, values, default):
            ttk.Label(box, text=label).grid(row=row, column=0, sticky="w", padx=4, pady=2)
            ttk.Combobox(box, textvariable=c.var(key, default), values=values,
                         state="readonly").grid(row=row, column=1, sticky="ew")

        kind = ttk.Frame(f)
        kind.pack(anchor="w")
        ttk.Label(kind, text="Download as:").pack(side="left")
        mode = c.var("mode", "Audio")
        for value in ("Audio", "Video"):
            ttk.Radiobutton(kind, text=value, value=value, variable=mode).pack(side="left", padx=8)
        pair = ttk.Frame(f)
        pair.pack(fill="x", pady=3)
        pair.columnconfigure((0, 1), weight=1, uniform="half")
        audio, video = section(pair, "Audio", 0), section(pair, "Video", 1)
        combo(audio, 0, "Format", "afmt", ["best", "m4a", "mp3", "opus", "flac"], "best")
        combo(audio, 1, "Bitrate (re-encoding)", "abr", ["auto", "320", "256", "192", "128"], "auto")
        combo(video, 0, "Resolution", "res", ["best", "2160", "1440", "1080", "720", "480", "360"], "1080")
        combo(video, 1, "Container", "vfmt", ["mp4", "mkv"], "mp4")

        opts = section(f, "Options")
        opts.columnconfigure((0, 1), weight=1)
        for i, (key, text) in enumerate([
                ("playlist", "Download whole playlist"), ("meta", "Embed metadata"),
                ("cover", "Embed cover"), ("square", "Crop cover to square"),
                ("album_pl", "Missing album = playlist name")]):
            ttk.Checkbutton(opts, text=text, variable=c.var(key, True)).grid(row=i // 2, column=i % 2, sticky="w")
        items = ttk.Frame(opts)
        items.grid(row=2, column=1, sticky="w")
        ttk.Label(items, text="Playlist items (e.g. 1-5,8) ").pack(side="left")
        ttk.Entry(items, textvariable=c.var("items", ""), width=14).pack(side="left")

        cookies = section(f, "Login and cookies")
        combo(cookies, 0, "Login", "login", ["none", "firefox", "chrome", "edge", "brave",
                                              "opera", "vivaldi", "cookies.txt"], "none")
        cached = CACHE / "cookies.txt"
        var = c.var("cookiefile", "")
        ttk.Label(cookies, text="cookies.txt file").grid(row=1, column=0, sticky="w", padx=4)
        ttk.Entry(cookies, textvariable=var).grid(row=1, column=1, sticky="ew")
        ttk.Button(cookies, text="Browse...", command=lambda: var.set(
            filedialog.askopenfilename() or var.get())).grid(row=1, column=2, padx=4)
        cookie_help(cookies).grid(row=1, column=3)
        self.remember = tk.BooleanVar(value=cached.is_file())
        ttk.Checkbutton(cookies, text="Remember cookies in .cache (sensitive file!)", variable=self.remember,
                        command=self.cache_cookies).grid(row=2, column=1, sticky="w")
        ttk.Button(cookies, text="Verify cookies", command=self.check_cookies).grid(row=2, column=2, pady=3)

        if self.settings.get("login"):
            c["login"].set(self.settings["login"])
        for key, value in self.settings.get("download", {}).items():
            if key in c:
                c[key].set(value)
        if cached.is_file():
            var.set(str(cached))

    def remember_settings(self):
        self.settings["download"] = self.c.values_now()
        self.settings["login"] = self.c["login"].get()
        save_settings(self.settings)

    def close(self):
        self.remember_settings()
        self.root.destroy()

    def show_preview(self):
        sel = self.lb.curselection()
        chosen, data, text = self.cover.get(), b"", "No track selected"
        try:
            if sel:
                path = self.files[sel[0]]
                info = self.tag_cache.get(path, {})
                total = sum(self.tag_cache.get(self.files[i], {}).get("_seconds", 0) for i in sel)
                text = f"{path.name}\nDuration: {clock(info.get('_seconds', 0))}"
                if len(sel) > 1:
                    text += f"\n{len(sel)} selected, total {clock(total)}"
            source = chosen or (self.files[sel[0]] if sel else "")
            if source:
                data = embedded_cover(source, 150)
            if chosen:
                text += "\nNEW cover (not saved yet)"
            elif sel and not data:
                text += "\nNo cover"
            self.picture = tk.PhotoImage(data=base64.b64encode(data)) if data else ""
        except Exception as e:
            self.picture, text = "", f"Preview failed: {e}"
        self.thumb.config(image=self.picture)
        self.info.config(text=text)

    def build_editor(self, f):
        f.columnconfigure(0, weight=1)
        f.rowconfigure(1, weight=1)
        top = ttk.Frame(f)
        top.grid(row=0, column=0, columnspan=2, sticky="w")
        for text, cmd in [("Add files...", self.add_files), ("Add folder...", self.add_folder),
                          ("Up", lambda: self.move(-1)), ("Down", lambda: self.move(1)),
                          ("Remove", self.remove), ("Clear", self.clear)]:
            ttk.Button(top, text=text, command=cmd).pack(side="left", padx=2)
        self.lb = tk.Listbox(f, selectmode="extended", exportselection=False)
        self.lb.grid(row=1, column=0, sticky="nsew", pady=6)
        preview = ttk.LabelFrame(f, text="Preview", padding=6)
        preview.grid(row=2, column=0, sticky="ew")
        box = tk.Frame(preview, width=156, height=156, bg="#ddd")
        box.pack_propagate(False)
        box.pack(side="left")
        self.thumb = tk.Label(box, bg="#ddd")
        self.thumb.pack(expand=True)
        self.info = ttk.Label(preview, text="No track selected", wraplength=330, padding=8)
        self.info.pack(side="left", anchor="n")
        self.lb.bind("<<ListboxSelect>>", self.load_selected)
        self.lb.bind("<Double-1>", self.edit_track)
        form = ttk.Frame(f, padding=(8, 6))
        form.grid(row=1, column=1, rowspan=2, sticky="n")
        self.t = Cfg()
        for i, (key, label) in enumerate(FIELDS):
            ttk.Label(form, text=label).grid(row=i, column=0, sticky="w")
            ttk.Entry(form, textvariable=self.t.var(key, ""), width=30).grid(row=i, column=1, pady=2)
        self.cover, self.number = tk.StringVar(), tk.BooleanVar()
        self.cover.trace_add("write", lambda *_: self.show_preview())
        self.from_name = tk.BooleanVar()
        ttk.Button(form, text="Choose cover...", command=lambda: self.cover.set(
            filedialog.askopenfilename(filetypes=[("Images", "*.jpg *.jpeg *.png *.webp")]))
        ).grid(row=7, column=0, pady=4)
        ttk.Label(form, textvariable=self.cover, wraplength=220).grid(row=7, column=1, sticky="w")
        ttk.Checkbutton(form, text="Number tracks by list order", variable=self.number).grid(
            row=8, column=0, columnspan=2, sticky="w")
        ttk.Checkbutton(form, text="Title from file name", variable=self.from_name).grid(
            row=9, column=0, columnspan=2, sticky="w")
        self.fit = tk.StringVar(value="crop")
        self.album_dir, self.album_mode = tk.BooleanVar(value=True), tk.BooleanVar()
        ttk.Label(form, text="Non-square cover").grid(row=10, column=0, sticky="w")
        ttk.Combobox(form, textvariable=self.fit, values=["crop", "pad"],
                     state="readonly").grid(row=10, column=1, sticky="ew")
        ttk.Button(form, text="Export converted cover as JPG...", command=self.export_cover).grid(
            row=11, column=0, columnspan=2, pady=4)
        ttk.Checkbutton(form, text="Album mode (keep shared fields on click)",
                        variable=self.album_mode).grid(row=12, column=0, columnspan=2, sticky="w")
        ttk.Label(form, text="Double-click a track to override it (*).").grid(
            row=13, column=0, columnspan=2, sticky="w")
        ttk.Checkbutton(form, text="Sort into album folders", variable=self.album_dir).grid(
            row=14, column=0, columnspan=2, sticky="w")
        self.to = tk.StringVar(value="keep")
        ttk.Label(form, text="Convert all to").grid(row=15, column=0, sticky="w")
        ttk.Combobox(form, textvariable=self.to, state="readonly",
                     values=["keep", "mp3", "m4a", "flac", "wav", "opus", "ogg"]).grid(row=15, column=1, sticky="ew")
        ttk.Button(form, text="Save (selected, else all)", command=self.save, style="Big.TButton").grid(
            row=16, column=0, columnspan=2, pady=8)
    def export_cover(self):
        if not self.cover.get():
            return messagebox.showinfo("Cover", "Choose an image first.")
        dest = filedialog.asksaveasfilename(defaultextension=".jpg", initialfile="cover.jpg",
                                            filetypes=[("JPEG", "*.jpg")])
        if dest:
            try:
                prepare_cover(self.cover.get(), self.fit.get(), dest)
                self.log(f"Cover saved: {dest}")
            except Exception as e:
                self.log(f"Cover ERROR: {e}")

    def base(self):
        return Path(self.out.get().strip() or ROOT / "output")

    def pick_output(self):
        folder = filedialog.askdirectory()
        if folder:
            self.out.set(folder)
            self.settings["output"] = folder
            save_settings(self.settings)

    def cache_cookies(self):
        cached, var = CACHE / "cookies.txt", self.c["cookiefile"]
        if not self.remember.get():
            cached.unlink(missing_ok=True)
            return var.set("")
        if not Path(var.get()).is_file() or not messagebox.askyesno(
                "Sensitive file", "Cookies give access to your account. Store an unencrypted copy "
                "in .cache? Never share or commit that folder."):
            return self.remember.set(False)
        save_settings(self.settings)
        if Path(var.get()) != cached:
            shutil.copyfile(var.get(), cached)
        os.chmod(cached, 0o600)
        var.set(str(cached))

    def edit_track(self, _=None):
        sel = self.lb.curselection()
        if not sel:
            return
        path = self.files[sel[0]]
        old = {**read_tags(path), **self.overrides.get(path, {})}
        win, values = tk.Toplevel(self.root), Cfg()
        win.title(path.name)
        for i, (key, label) in enumerate(FIELDS):
            ttk.Label(win, text=label).grid(row=i, column=0, sticky="w", padx=6)
            ttk.Entry(win, textvariable=values.var(key, old.get(key, "")), width=40).grid(row=i, column=1)

        def keep():
            changed = {k: v for k, v in values.values_now().items() if v and v != old.get(k, "")}
            self.overrides.setdefault(path, {}).update(changed)
            win.destroy()
            self.refresh()
        ttk.Button(win, text="Keep override (written on Save)", command=keep).grid(row=7, column=1, pady=6)

    def edit_files(self, files):
        self.clear()
        self.add(files)
        self.album_mode.set(True)
        self.nb.select(self.editor_tab)

    def refresh(self):
        self.lb.delete(0, "end")
        for p in self.files:
            length = clock(self.tag_cache.get(p, {}).get("_seconds", 0))
            self.lb.insert("end", f"{'* ' if self.overrides.get(p) else ''}{p.name}   [{length}]")

    def add(self, paths):
        new = [p for p in map(Path, paths) if p.suffix.lower() in AUDIO_EXT and p not in self.files]
        self.tag_cache.update({p: read_tags(p) for p in new})
        self.files += sort_tracks(new, self.tag_cache)
        self.refresh()

    def add_files(self):
        self.add(filedialog.askopenfilenames())

    def add_folder(self):
        d = filedialog.askdirectory()
        if d:
            self.add(folder_files(d))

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
        self.overrides.clear()
        self.cover.set("")
        for v in self.t.values():
            v.set("")
        self.refresh()

    def load_selected(self, _=None):
        self.show_preview()
        sel = self.lb.curselection()
        if len(sel) == 1 and not self.album_mode.get():
            try:
                tags = read_tags(self.files[sel[0]])
            except Exception as e:
                return self.log(f"Cannot read tags: {e}")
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
        by_album, fit, root_out = self.album_dir.get(), self.fit.get(), self.base()
        overrides = {p: dict(self.overrides.get(p, {})) for p in files}
        to = self.to.get()
        if not messagebox.askyesno("Save", f"Save {len(files)} file(s) to {root_out / 'edited'}?"):
            return
        def job():
            jpg, used = prepare_cover(cover, fit) if cover else "", set()
            for n, p in enumerate(files, 1):
                if self.cancel.is_set():
                    break
                tags = dict(base)
                if number:
                    tags["track"] = f"{n}/{len(files)}"
                if from_name:
                    tags["title"] = p.stem
                try:
                    tags.update(overrides[p])
                    album = (tags.get("album") or read_tags(p).get("album")) if by_album else ""
                    ext = p.suffix.lower() if to == "keep" else f".{to}"
                    dest = target_path(p.with_suffix(ext), root_out, album, used)
                    if ext == p.suffix.lower():
                        write_tags(p, tags, jpg, dest)
                    else:
                        convert_and_tag(p, tags, jpg, dest)
                    self.q.put(("saved", (p, dest)))
                    self.log(f"Saved: {dest}")
                except Exception as e:
                    self.log(f"ERROR {p.name}: {e}")
                self.q.put(("progress", n / len(files) * 100))
            if jpg:
                os.remove(jpg)
        self.run(job)

    def check_cookies(self):
        login, cookiefile = self.c["login"].get(), self.c["cookiefile"].get()
        if login == "none":
            return messagebox.showinfo("Cookies", "Select a browser or cookies.txt under Login.")
        if login == "cookies.txt":
            if not Path(cookiefile).is_file():
                return messagebox.showinfo("Cookies", "Choose an existing cookies.txt file.")
            auth = ["--cookies", cookiefile]
        else:
            auth = ["--cookies-from-browser", login]
        cmd = [sys.executable, "-m", "yt_dlp", *auth, "--simulate", "--skip-download",
               "--verbose", "--no-playlist", "--js-runtimes", "node", TEST_URL]

        def job():
            self.q.put(("status", "Verifying cookies..."))
            r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                               errors="replace", timeout=180, creationflags=NOWIN,
                               env={**os.environ, "PYTHONIOENCODING": "utf-8"})
            out = r.stdout + r.stderr
            self.log(out)
            if "cookies are no longer valid" in out:
                res = "Cookies are NO LONGER VALID, export them again."
            elif r.returncode:
                res = "Test failed, see the log."
            elif "Found YouTube account cookies" not in out:
                res = "Video loads, but the cookies contain NO logged-in account."
            elif "Detected YouTube Premium" in out:
                res = "Login OK, Premium detected."
            else:
                res = "Login OK, Premium not detected."
            self.log("RESULT: " + res)
            self.q.put(("result", res))
        self.run(job)

    def start_download(self):
        urls = self.urls.get("1.0", "end").split()
        cfg = self.c.values_now()
        cfg["out"] = str(self.base() / "downloaded")
        self.remember_settings()
        if not urls:
            return messagebox.showinfo("Links", "Paste at least one link.")

        def hook(d):
            if self.cancel.is_set():
                raise DownloadCancelled()
            total = d.get("total_bytes") or d.get("total_bytes_estimate")
            if total:
                self.q.put(("progress", d.get("downloaded_bytes", 0) / total * 100))
            self.q.put(("status", Path(d.get("filename", "")).name))

        def job():
            opts = build_opts(cfg, self, hook)
            opts["post_hooks"] = [lambda f: self.q.put(("downloaded", Path(f)))]
            with yt_dlp.YoutubeDL(opts) as ydl:
                ydl.download(urls)
        self.run(job)

    def run(self, job):
        if self.busy:
            return messagebox.showinfo("Wait", "Another task is running.")
        self.busy, self.result = True, None
        self.cancel.clear()

        def wrapper():
            try:
                self.q.put(("status", "Working..."))
                job()
                self.q.put(("finished", None))
            except DownloadCancelled:
                self.q.put(("status", "Cancelled."))
            except Exception as e:
                self.log(f"ERROR: {e}")
                self.q.put(("status", "Failed."))
            finally:
                self.q.put(("done", None))
        threading.Thread(target=wrapper, daemon=True).start()

    # logger for yt-dlp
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
            elif kind == "saved":
                self.session.add(val[1].parent)
                self.cd.replace(*val)
            elif kind == "downloaded":
                self.session.add(val.parent)
            elif kind == "result":
                self.result = val
            elif kind == "finished":
                self.status.set(self.result or "Done (check the log for errors).")
            else:
                self.busy = False
        self.root.after(100, self.poll)


if __name__ == "__main__":
    root = tk.Tk()
    missing = [t for t in ("ffmpeg", "ffprobe") if not shutil.which(t)]
    if missing:
        messagebox.showwarning("Missing tools", "Not found in PATH: " + ", ".join(missing))
    App(root)
    root.mainloop()
