import json, os, re, subprocess, sys, webbrowser, tkinter as tk
from pathlib import Path
from tkinter import filedialog, ttk

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / ".cache"
NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
AUDIO_EXT = {".mp3", ".m4a", ".flac", ".opus", ".ogg", ".wav"}
CD_SECONDS = 80 * 60


def load_settings():
    try:
        return json.loads((CACHE / "settings.json").read_text("utf-8"))
    except (OSError, ValueError):
        return {}


def save_settings(data):
    CACHE.mkdir(exist_ok=True)
    (CACHE / ".gitignore").write_text("*\n")
    (CACHE / "settings.json").write_text(json.dumps(data, indent=2), "utf-8")


def safe(name):
    return re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name).strip(" .")[:120]


def probe(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                        "format=duration:format_tags:stream_tags", "-of", "json", str(path)],
                       capture_output=True, text=True, encoding="utf-8", creationflags=NOWIN)
    return json.loads(r.stdout or "{}")


def read_tags(path):
    data, tags = probe(path), {}
    for part in data.get("streams", [])[:1] + [data.get("format", {})]:
        tags.update({k.lower(): v for k, v in part.get("tags", {}).items()})
    tags["_seconds"] = float(data.get("format", {}).get("duration", 0))
    return tags


def number(value):
    m = re.match(r"\d+", str(value or ""))
    return int(m.group()) if m else 0


def sort_tracks(paths, tags):
    """Album/disc/track order when every file has a track number, else keep import order."""
    if not all(number(tags[p].get("track")) for p in paths):
        return list(paths)
    return sorted(paths, key=lambda p: (tags[p].get("album", "").lower(),
                                        number(tags[p].get("disc")), number(tags[p]["track"])))


def folder_files(folder):
    natural = lambda p: [(len(s), s) for s in str(p).lower().split()]
    return sorted((p for p in Path(folder).rglob("*") if p.suffix.lower() in AUDIO_EXT), key=natural)


def ask(app, key, text, choices):
    """Warning dialog with 'Don't warn again'. Returns the chosen value or None."""
    if key in app.settings.get("warnings", {}):
        return app.settings["warnings"][key]
    win, result, mute = tk.Toplevel(app.root), [None], tk.BooleanVar()
    win.title("Warning")
    win.transient(app.root)
    ttk.Label(win, text=text, wraplength=420, padding=12).pack()

    def pick(value):
        result[0] = value
        if mute.get() and value != "edit":
            app.settings.setdefault("warnings", {})[key] = value
            save_settings(app.settings)
        win.destroy()
    for label, value in choices:
        ttk.Button(win, text=label, command=lambda v=value: pick(v)).pack(fill="x", padx=12, pady=2)
    ttk.Checkbutton(win, text="Don't warn again", variable=mute).pack(pady=8)
    win.grab_set()
    app.root.wait_window(win)
    return result[0]


def split_discs(files, tags):
    discs, used = [[]], 0
    for p in files:
        length = tags[p]["_seconds"] + 2  # 2 s gap between tracks
        if discs[-1] and used + length > CD_SECONDS:
            discs.append([])
            used = 0
        discs[-1].append(p)
        used += length
    return discs


def cd_convert(src, dest, fmt, tags):
    cmd = ["ffmpeg", "-y", "-v", "error", "-i", str(src), "-map", "0:a:0", "-map_metadata", "-1",
           "-ar", "44100", "-ac", "2"]
    if fmt == "flac":
        cmd += ["-map", "0:v?", "-c:v", "copy", "-disposition:v", "attached_pic",
                "-c:a", "flac", "-sample_fmt", "s16"]
    else:
        cmd += ["-c:a", "pcm_s16le"]
    for k, v in tags.items():
        if not k.startswith("_"):
            cmd += ["-metadata", f"{k}={v}"]
    r = subprocess.run(cmd + [str(dest)], capture_output=True, text=True, encoding="utf-8",
                       errors="replace", creationflags=NOWIN)
    if r.returncode:
        raise RuntimeError(r.stderr[-300:])


def show_folder(path):
    """Open a folder in the system file manager."""
    path = Path(path)
    path.mkdir(parents=True, exist_ok=True)
    if os.name == "nt":
        os.startfile(path)
    else:
        subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", str(path)])


class CDTab(ttk.Frame):
    def __init__(self, master, app):
        super().__init__(master, padding=8)
        self.app, self.files, self.tags, self.folders = app, [], {}, []
        self.columnconfigure(1, weight=1)
        self.rowconfigure(1, weight=1)
        ttk.Label(self, text="Library (★ = this session)\nDouble-click to add").grid(row=0, column=0, sticky="w")
        self.lib = tk.Listbox(self, width=32, exportselection=False)
        self.lib.grid(row=1, column=0, sticky="nsew", padx=(0, 6))
        self.lib.bind("<Double-1>", lambda e: [self.add_source(self.folders[i])
                                               for i in self.lib.curselection()])
        bar = ttk.Frame(self)
        bar.grid(row=0, column=1, sticky="w")
        for text, cmd in [
                ("Add files...", lambda: self.add(filedialog.askopenfilenames())),
                ("Add folder...", self.add_folder), ("Up", lambda: self.move(-1)),
                ("Down", lambda: self.move(1)), ("Remove", self.remove),
                ("Clear", self.clear),
                ("Reset warnings", self.reset)]:
            ttk.Button(bar, text=text, command=cmd).pack(side="left", padx=1)
        self.lb = tk.Listbox(self, selectmode="extended", exportselection=False)
        self.lb.grid(row=1, column=1, sticky="nsew")
        self.total = ttk.Label(self)
        self.total.grid(row=2, column=1, sticky="w")
        self.fmt = tk.StringVar(value="flac")
        ttk.Combobox(self, textvariable=self.fmt, values=["flac", "wav"], state="readonly",
                     width=8).grid(row=2, column=0, sticky="w")
        ttk.Label(self, text="44.1 kHz / 16-bit stereo. FLAC keeps tags and cover; WAV has no cover.").grid(
            row=3, column=0, columnspan=2, sticky="w")
        buttons = ttk.Frame(self)
        buttons.grid(row=4, column=1, sticky="e")
        ttk.Button(buttons, text="Export for CD", command=self.export, style="Big.TButton").pack(side="left", padx=4)
        ttk.Button(buttons, text="Cancel", command=app.cancel_job, style="Big.TButton").pack(side="left")
        ttk.Button(self, text="Show CD folder", command=lambda: show_folder(
            self.app.base() / "cd-export")).grid(row=4, column=0, sticky="w")
        self.bind("<Map>", lambda e: self.scan())

    def scan(self):
        base = self.app.base()
        found = {p.parent for n in ("downloaded", "edited") for p in folder_files(base / n)}
        self.folders = sorted(found | self.app.session, key=lambda f: (f not in self.app.session, str(f)))
        self.folders += sorted((base / "downloaded" / "albums-playlists" / "_Playlists").glob("*.m3u8"))
        self.lib.delete(0, "end")
        for f in self.folders:
            star = "★ " if f in self.app.session else ""
            self.lib.insert("end", f"{star}{f.parent.name}/{f.name}")

    def add_source(self, source):
        if source.suffix == ".m3u8":
            from playlists import read_m3u8
            self.add(read_m3u8(source), keep_order=True)
        else:
            self.add(folder_files(source))

    def add_folder(self):
        folder = filedialog.askdirectory()
        if folder:
            self.add(folder_files(folder))

    def add(self, paths, keep_order=False):
        new = [p for p in map(Path, paths) if p.suffix.lower() in AUDIO_EXT and p not in self.files]
        def done(loaded):
            loaded = [p for p in loaded if p not in self.files]
            self.files += loaded if keep_order else sort_tracks(loaded, self.tags)
            self.refresh()
        self.app.load_files(new, self.tags, done)

    def clear(self):
        self.app.load_token += 1
        self.files.clear()
        self.refresh()

    def refresh(self):
        self.lb.delete(0, "end")
        for p in self.files:
            t = self.tags[p]
            self.lb.insert("end", f"{t.get('track', '--')}  {t.get('artist', '?')} - {t.get('title', p.stem)}")
        sec = int(sum(self.tags[p]["_seconds"] for p in self.files))
        self.total.config(text=f"Total: {sec // 60}:{sec % 60:02d} / 80:00")

    def replace(self, old, new):
        if old in self.files:
            self.tags[new] = read_tags(new)
            self.files[self.files.index(old)] = new
            self.refresh()

    def move(self, step):
        sel = list(self.lb.curselection())
        for i in sel if step < 0 else sel[::-1]:
            j = i + step
            if 0 <= j < len(self.files) and j not in sel:
                self.files[i], self.files[j] = self.files[j], self.files[i]
                sel[sel.index(i)] = j
        self.refresh()
        for i in sel:
            self.lb.selection_set(i)

    def remove(self):
        for i in self.lb.curselection()[::-1]:
            del self.files[i]
        self.refresh()

    def reset(self):
        self.app.settings.pop("warnings", None)
        save_settings(self.app.settings)

    def export(self):
        if not self.files or self.app.busy:
            return
        files, tags = list(self.files), {p: dict(self.tags[p]) for p in self.files}
        bad = [p for p in files if not all(tags[p].get(k) for k in ("title", "artist", "album"))]
        if bad:
            choice = ask(self.app, "missing", f"{len(bad)} file(s) are missing title, artist or album. "
                         "In the editor you can set shared album data and double-click a track to override it.",
                         [("Edit in editor", "edit"), ("Export anyway", "go")])
            if choice == "edit":
                return self.app.edit_files(files)
            if not choice:
                return
        keys = [(tags[p].get("album"), number(tags[p].get("disc")), number(tags[p].get("track")))
                for p in files]
        if len({k for k in keys if k[2]}) < len([k for k in keys if k[2]]):
            choice = ask(self.app, "duplicates", "Several files share the same track number.",
                         [("Renumber by list order", "renumber"), ("Keep numbers", "keep")])
            if not choice:
                return
            if choice == "renumber":
                for n, p in enumerate(files, 1):
                    tags[p]["track"] = str(n)
        discs = [files]
        if sum(tags[p]["_seconds"] + 2 for p in files) > CD_SECONDS:
            choice = ask(self.app, "length", "This is longer than one 80-minute CD.",
                         [("Split into discs", "split"), ("Keep as one", "keep")])
            if not choice:
                return
            if choice == "split":
                discs = split_discs(files, tags)
        albums = {tags[p].get("album", "") for p in files}
        name = safe(albums.pop() if len(albums) == 1 else "mix") or "mix"
        out, fmt = self.app.base() / "cd-export" / name, self.fmt.get()

        def job():
            done = 0
            for d, disc in enumerate(discs, 1):
                folder = out / f"disc-{d}" if len(discs) > 1 else out
                folder.mkdir(parents=True, exist_ok=True)
                for n, p in enumerate(disc, 1):
                    if self.app.cancel.is_set():
                        return
                    title = safe(tags[p].get("title", p.stem)) or "track"
                    self.app.q.put(("status", counter(done + 1, len(files), title)))
                    cd_convert(p, folder / f"{n:02d} - {title}.{fmt}", fmt, tags[p])
                    done += 1
                    self.app.q.put(("progress", done / len(files) * 100))
            self.app.log(f"CD export saved to {out}")
            self.app.q.put(("result", f"Exported {done} of {len(files)} file(s)."))
        self.app.run(job)


def clock(seconds):
    return f"{int(seconds) // 60}:{int(seconds) % 60:02d}"


def embedded_cover(path, size=None):
    """PNG bytes of the embedded cover, or b'' when there is none."""
    cmd = ["ffmpeg", "-v", "error", "-i", str(path), "-an", "-frames:v", "1"]
    if size:
        cmd += ["-vf", f"scale={size}:{size}:force_original_aspect_ratio=decrease"]
    return subprocess.run(cmd + ["-f", "image2pipe", "-c:v", "png", "-"], capture_output=True,
                          creationflags=NOWIN).stdout


CODECS = {".mp3": ["libmp3lame", "-q:a", "0"], ".m4a": ["aac", "-b:a", "256k"],
          ".flac": ["flac"], ".wav": ["pcm_s16le"], ".opus": ["libopus", "-b:a", "160k"],
          ".ogg": ["libvorbis", "-q:a", "6"]}


def transcode(src, dest):
    r = subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(src), "-map", "0:a:0",
                        "-map_metadata", "-1", "-c:a", *CODECS[dest.suffix], str(dest)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace",
                       creationflags=NOWIN)
    if r.returncode:
        raise RuntimeError(r.stderr[-300:])


COOKIE_HELP = """1. Install an extension:
   - Firefox: "Get cookies.txt LOCALLY"
   - Chrome / Edge / Brave: "Get cookies.txt LOCALLY" (link on its GitHub page)
2. Open a private window (allow the extension there) and log in to YouTube.
3. In the same tab open youtube.com/robots.txt.
4. Export the youtube.com cookies in Netscape format, then close the private window.
5. Pick the file here with Browse.

The file gives access to your account. Never share it."""


def help_mark(parent, hint, title, guide, links):
    """[?] label: short tooltip on hover, full guide on click."""
    mark = ttk.Label(parent, text="[?]", foreground="#1a5fb4", cursor="hand2")
    tip = []

    def hide(_=None):
        while tip:
            tip.pop().destroy()

    def show(event):
        hide()
        win = tk.Toplevel(mark)
        win.wm_overrideredirect(True)
        win.geometry(f"+{event.x_root + 12}+{event.y_root + 12}")
        tk.Label(win, text=f"{hint} (click)", bg="#ffffe0", relief="solid",
                 borderwidth=1, padx=6, pady=3).pack()
        tip.append(win)

    def open_guide(_):
        hide()
        win = tk.Toplevel(mark)
        win.title(title)
        ttk.Label(win, text=guide, padding=12, justify="left").pack()
        for text, url in links:
            ttk.Button(win, text=text, command=lambda u=url: webbrowser.open(u)).pack(pady=3)
    mark.bind("<Enter>", show)
    mark.bind("<Leave>", hide)
    mark.bind("<Button-1>", open_guide)
    return mark


def cookie_help(parent):
    return help_mark(parent, "How to get cookies.txt", "How to get cookies.txt", COOKIE_HELP, [
        ("Firefox add-on", "https://addons.mozilla.org/firefox/addon/get-cookies-txt-locally"),
        ("GitHub (Chrome / Edge)", "https://github.com/kairi003/Get-cookies.txt-LOCALLY")])


def counter(n, total, name=""):
    """'[12/76] done 11, left 64 · name' for the item that is being processed."""
    total = total or "?"
    left = total - n if isinstance(total, int) else "?"
    return f"[{n}/{total}] done {n - 1}, left {left}" + (f" · {name}" if name else "")
