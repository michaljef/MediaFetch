"""Everything around the translation files, built on lupdate and lrelease from Qt.

python localization/translations.py check            what is missing or wrong (nothing is changed)
python localization/translations.py update           take new texts from the source code into every .ts file
python localization/translations.py compile          .ts -> compiled/*.qm, used by the application
python localization/translations.py add <language>   start a new language, for example: add fr
python localization/translations.py clean            drop texts the application no longer uses

Finished and unfinished translations are never overwritten. English is the source language: MediaFetch_en.ts holds only plural forms.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
COMPILED = HERE / "compiled"
ANDROID = ROOT / "android" / "app" / "src" / "main" / "java"
PLACEHOLDER = re.compile(r"%L?\d+|\{\w+\}|\(\*[^)]*\)")  # %1, {name} and file filters; %n may be left out in a plural form
KOTLIN = re.compile(r'\bt\(\s*"((?:[^"\\]|\\.)*)"(?:\s*,\s*"((?:[^"\\]|\\.)*)")?\s*\)')
NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
QT_ERRORS = (OSError, subprocess.SubprocessError, RuntimeError)


def qt(tool, *args):
    """lupdate / lrelease that came with PySide6."""
    import PySide6
    folder, exe = Path(PySide6.__file__).parent, tool + (".exe" if os.name == "nt" else "")
    program = next((str(p) for p in (folder / exe, folder / "Qt" / "libexec" / exe) if p.is_file()), "") or shutil.which(f"pyside6-{tool}")
    if not program:
        raise RuntimeError(f"{tool} was not found. Install PySide6_Essentials (pip install -r requirements.txt).")
    done = subprocess.run([program, *map(str, args)], capture_output=True, text=True, encoding="utf-8", errors="replace",
                          stdin=subprocess.DEVNULL, creationflags=NOWIN)
    if done.returncode:
        raise RuntimeError(f"{tool}: {(done.stderr or done.stdout).strip()}")
    return done.stdout + done.stderr


def files():
    return sorted(HERE.glob("MediaFetch_*.ts"))


def code(path):
    return path.stem.removeprefix("MediaFetch_")


def name(language):
    from PySide6.QtCore import QLocale
    native = "English" if language == "en" else QLocale(language).nativeLanguageName() or language
    return native[:1].upper() + native[1:]


# ---- reading .ts
def messages(tree):
    """(context, source, comment, <message>)"""
    for context in tree.getroot().iter("context"):
        for m in context.iter("message"):
            yield context.findtext("name") or "", m.findtext("source") or "", m.findtext("comment") or "", m


def forms(message):
    t = message.find("translation")
    if t is None:
        return []
    return [f.text or "" for f in t.iter("numerusform")] if message.get("numerus") == "yes" else [t.text or ""]


def state(message):
    """finished, unfinished, or obsolete"""
    t = message.find("translation")
    kind = t.get("type", "") if t is not None else "unfinished"
    return "obsolete" if kind in ("obsolete", "vanished") else "unfinished" if kind == "unfinished" else "finished"


def mistakes(message):
    """Why a translation would show broken text."""
    source, out = message.findtext("source") or "", []
    for text in forms(message):
        if not text.strip():
            out.append("a translation or plural form is empty")
        elif Counter(PLACEHOLDER.findall(text)) != Counter(PLACEHOLDER.findall(source)):
            out.append(f"placeholders differ: {text!r}")
        elif "%n" in text and "%n" not in source:
            out.append(f"%n does not belong here: {text!r}")
    return out


# ---- lupdate
def kotlin():
    """t("text") and t("text", "comment") in the Android application."""
    def plain(s):
        return json.loads(f'"{s}"'.replace("\\$", "$")) if s else ""
    return {(plain(m[1]), plain(m[2])) for p in ANDROID.rglob("*.kt") for m in KOTLIN.finditer(p.read_text("utf-8"))}


def lupdate(targets, *options):
    """lupdate cannot read Kotlin. Android texts the desktop does not have go through a generated file into the context Android."""
    with tempfile.TemporaryDirectory() as tmp:
        sources = [str(p) for p in sorted((ROOT / "mediafetch").rglob("*")) if p.suffix in (".py", ".qml")]
        listing = Path(tmp) / "sources.lst"
        listing.write_text("\n".join(sources), "utf-8")
        probe = Path(tmp) / "MediaFetch_cs.ts"
        qt("lupdate", f"@{listing}", "-locations", "none", "-ts", probe)
        desktop = {(s, c) for _, s, c, _ in messages(ET.parse(probe))}
        extra = Path(tmp) / "Android.py"
        extra.write_text("\n".join(f"translate('Android', {json.dumps(s, ensure_ascii=False)}, {json.dumps(c, ensure_ascii=False)})"
                                   for s, c in sorted(kotlin() - desktop)), "utf-8")
        listing.write_text("\n".join([*sources, str(extra)]), "utf-8")
        for t in targets:
            plural = ["-pluralonly"] if code(t) == "en" else []
            qt("lupdate", f"@{listing}", "-locations", "none", "-source-language", "en", *plural, *options, "-ts", t)


def update(*options):
    lupdate(files(), *options)
    for p in files():
        summary(p)


def add(language):
    target = HERE / f"MediaFetch_{language}.ts"
    if not re.fullmatch(r"[a-z]{2,3}(_[A-Z]{2})?", language):
        sys.exit("Use a language code such as fr or pt_BR.")
    if target.exists():
        sys.exit(f"{target.name} already exists.")
    lupdate([target])
    summary(target)


def summary(path):
    states = Counter(state(m[3]) for m in messages(ET.parse(path)))
    print(f"{path.name}: {states['finished']} finished, {states['unfinished']} unfinished, {states['obsolete']} obsolete")


# ---- validation
def check():
    """Warnings never stop a release. Errors mean a file or a finished translation is broken."""
    errors = 0
    with tempfile.TemporaryDirectory() as tmp:
        for p in files():
            try:
                tree = ET.parse(p)
            except ET.ParseError as e:
                print(f"ERROR   {p.name}: not a valid .ts file ({e})")
                errors += 1
                continue
            copy = Path(tmp) / p.name
            shutil.copyfile(p, copy)
            try:
                lupdate([copy], "-no-obsolete")
                known = {m[:3] for m in messages(tree) if state(m[3]) != "obsolete"}
                fresh = {m[:3] for m in messages(ET.parse(copy))}
                if known != fresh:
                    print(f"WARNING {p.name}: the source code has changed (+{len(fresh - known)} -{len(known - fresh)}). Run: translations.py update")
                qt("lrelease", copy, "-qm", copy.with_suffix(".qm"))
            except QT_ERRORS as e:
                print(f"ERROR   {p.name}: {e}")
                errors += 1
            for context, source, _, m in messages(tree):
                if state(m) == "finished":
                    for why in mistakes(m):
                        print(f"ERROR   {p.name}: {context}: {source!r}: {why}")
                        errors += 1
            states = Counter(state(m[3]) for m in messages(tree))
            if states["unfinished"]:
                print(f"WARNING {p.name}: {states['unfinished']} of {states['unfinished'] + states['finished']} texts are unfinished, they are shown in English")
            if states["obsolete"]:
                print(f"WARNING {p.name}: {states['obsolete']} texts are no longer used. Run: translations.py clean")
    print("Translations are broken, see the errors above." if errors else "No errors.")
    return errors


# ---- lrelease
def compile_all():
    """A broken file or text is reported and left out, so English is shown instead and the build goes on."""
    COMPILED.mkdir(exist_ok=True)
    index = {}
    with tempfile.TemporaryDirectory() as tmp:
        for p in files():
            language, copy = code(p), Path(tmp) / p.name
            target = COMPILED / f"{p.stem}.qm"
            try:
                tree, done, total = ET.parse(p), 0, 0
                for context, source, _, m in messages(tree):
                    if state(m) == "obsolete":
                        continue
                    total += 1
                    wrong = state(m) == "finished" and mistakes(m)
                    if wrong:
                        print(f"WARNING {p.name}: left out {context}: {source!r}: {wrong[0]}")
                        m.find("translation").set("type", "unfinished")
                    done += state(m) == "finished"
                tree.write(copy, "utf-8", xml_declaration=True)
                qt("lrelease", "-silent", "-nounfinished", copy, "-qm", target)
                index[language] = {"name": name(language), "done": done, "total": total}
            except (ET.ParseError, *QT_ERRORS) as e:
                print(f"WARNING {p.name}: skipped, {e}")
                target.unlink(missing_ok=True)
    (COMPILED / "languages.json").write_text(json.dumps(index, ensure_ascii=False, indent=1), "utf-8")
    print("Compiled: " + ", ".join(f"{c} {i['done']}/{i['total']}" for c, i in index.items()))


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    command, *rest = sys.argv[1:] or [""]
    if command == "check":
        return 1 if check() else 0
    if command == "update":
        return update()
    if command == "clean":
        return update("-no-obsolete")
    if command == "compile":
        return compile_all()
    if command == "add" and len(rest) == 1:
        return add(rest[0])
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
