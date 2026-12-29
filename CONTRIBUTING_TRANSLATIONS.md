# Translating MediaFetch

You do not need to know programming. You need a GitHub account and the free program Qt Linguist.

| Language | File |
|---|---|
| Czech | [MediaFetch_cs.ts](localization/MediaFetch_cs.ts), complete |
| Slovak | [MediaFetch_sk.ts](localization/MediaFetch_sk.ts), not started |
| German | [MediaFetch_de.ts](localization/MediaFetch_de.ts), not started |
| Polish | [MediaFetch_pl.ts](localization/MediaFetch_pl.ts), not started |

The desktop and the Android application both read these files. A text that is not translated is shown in English, so a half-finished
translation is welcome too.

## 1. Get the file

Open the file above on GitHub and press **Download raw file**. Your language is missing? [Open an issue](https://github.com/michaljef/MediaFetch/issues)
and we will add an empty file for it.

## 2. Get Qt Linguist

- **Windows, macOS, Linux with Python:** `pip install PySide6_Essentials`, then run `pyside6-linguist`.
- **Linux:** the package is usually called `qt6-tools-dev-tools`, `qt6-linguist` or `qt6-tools`.

## 3. Translate

1. Open the `.ts` file in Qt Linguist.
2. On the left are the places where texts are used, for example `HomePage` or `Queue`. `Common` holds texts used on more pages, `Android` those only the phone has.
3. Choose a text, write the translation and press **Ctrl+Enter**. It gets a green tick and the next text opens.
   Only ticked texts are used. Leave the tick out when you are not sure.
4. Save.

What to watch for:

- **Placeholders stay as they are:** `%1`, `%n`, `{name}`. They are replaced by a number or a name. You may move them within the sentence.
- **File filters stay too:** `(*.jpg *.png)`.
- **Plural forms:** a text with `%n` has a field for every form your language uses. Czech has three: *1 soubor, 2 soubory, 5 souborů*.
- **Comments:** some short texts have a note, for example *Light (colour theme)* and *Light (denoise strength)*. They can need different words.
- **Terms:** use the words from the [glossary](localization/GLOSSARY.md). Fill in the column of your language if it is empty.
- **Length:** the layout adapts, but short is better on buttons.
- Write the way you would say it. Please do not send raw machine translation; nobody could tell which texts were really checked.

## 4. Check it (optional)

GitHub checks every pull request for you. To do it yourself, or to see the translation in the application, get the project and run:

```
python -m pip install -r requirements.txt
python localization/translations.py check
```

`ERROR` means broken text, for example a lost `%1`. `WARNING` is only information. The application started from the source code
(`launch.bat` or `./launch.sh`) uses your edited file after a restart: choose the language in **Settings → General**.

## 5. Send it

1. Open the [localization](https://github.com/michaljef/MediaFetch/tree/main/localization) folder on GitHub, press **Add file → Upload files** and drop your `.ts` file there.
2. Add your name to [TRANSLATORS.md](localization/TRANSLATORS.md) if you want to be credited.
3. Press **Propose changes** and then **Create pull request**. GitHub makes your own copy of the project by itself.

## What happens next

A maintainer looks at the automatic check, at the terms from the glossary, and at the texts in the application. If possible, another speaker of
the language reads it. Questions come as comments on the pull request. After it is merged, the translation is part of the next release.

---

## For maintainers

English in the source code is the original. The `.ts` files are the only place with translations; `localization/compiled` is generated.

| Command | What it does |
|---|---|
| `python localization/translations.py update` | takes new and changed texts from Python, QML and Kotlin. Existing translations stay |
| `python localization/translations.py check` | finds missing, broken and obsolete texts, wrong placeholders and invalid files |
| `python localization/translations.py compile` | makes the `.qm` files. The source version and `packaging/build.py` do it by themselves |
| `python localization/translations.py add fr` | starts a new language. Nothing else has to be changed, it appears in Settings |
| `python localization/translations.py clean` | removes texts that are no longer used |

How to write texts:

- QML: `qsTr("Save as profile")`, or `qsTranslate("Common", "Cancel")` for a text used on more pages.
- Python: `translate("Queue", "Waiting")` from `mediafetch/core/text.py`. Values: `translate("Converter", "FFmpeg ended with code {code}").put(code=1)`.
- Kotlin: `t("Share")`, values: `t("Download (%1)").arg(count)`.
- Counts: `qsTr("%n file(s)", "", count)`, `translate("Common", "%n file(s)", "", count)`. English forms are in `MediaFetch_en.ts`.
- An ambiguous word gets a comment: `qsTr("Light", "colour theme")`.
- Never build a sentence from translated pieces.

A broken or unfinished translation never stops a build: the affected texts are left out and shown in English. The files are ordinary Qt `.ts` with
one file per language, so Weblate can be connected to this folder later without any change (file mask `localization/MediaFetch_*.ts`).
