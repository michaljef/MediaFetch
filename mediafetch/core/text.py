"""Translatable messages of the engine, without Qt.

translate() has the same arguments as QCoreApplication.translate(), so lupdate finds the texts by itself. It returns the
English text together with its origin, so the interface can show it in any language later, even after a restart.

    translate("Converter", "The file cannot be read: {name}").put(name=path.name)
    translate("Common", "%n file(s)", "", len(files))
"""


class Text(str):
    """An English message that remembers where it came from. mediafetch.ui.i18n.tr() turns it into the chosen language."""
    def __new__(cls, context="", source="", comment="", n=-1, values=None, parts=None, separator=""):
        values = values or {}
        self = super().__new__(cls, fill(source, n, values) if parts is None else separator.join(map(str, parts)))
        self.context, self.source, self.comment, self.n = context, source, comment, n
        self.values, self.parts, self.separator = values, parts, separator
        return self

    def __str__(self):  # str(UserError(text)) must not lose the origin
        return self

    def __deepcopy__(self, memo):
        return self

    def put(self, **values):
        """Fill in the {placeholders}."""
        return Text(self.context, self.source, self.comment, self.n, {**self.values, **values})


class Size(int):
    """A number of bytes; the interface writes it in the format of the chosen language."""
    def __str__(self):
        n = float(self)
        for unit in ("B", "KB", "MB", "GB"):
            if n < 1024 or unit == "GB":
                return f"{n:.0f} {unit}" if unit in ("B", "KB") else f"{n:.1f} {unit}"
            n /= 1024


def fill(text: str, n: int, values: dict) -> str:
    if n >= 0:
        text = text.replace("%n", str(n))
    for name, value in values.items():
        text = text.replace("{" + name + "}", str(value))
    return text


def translate(context: str, source: str, comment: str = "", n: int = -1) -> Text:
    """comment explains an ambiguous text to translators, n is the count that decides the plural form of '%n'."""
    return Text(context, source, comment, n)


def join(separator: str, parts) -> str:
    """Independent messages next to each other. Never build one sentence from pieces with it."""
    parts = [p for p in parts if p or isinstance(p, Size)]
    return parts[0] if len(parts) == 1 and isinstance(parts[0], str) else Text(parts=parts, separator=separator)


def pack(text):
    """-> something JSON can hold"""
    if isinstance(text, Size):
        return {"size": int(text)}
    if not isinstance(text, Text):
        return text if isinstance(text, (str, int, float)) or text is None else str(text)
    if text.parts is not None:
        return {"join": text.separator, "parts": [pack(p) for p in text.parts]}
    return {"context": text.context, "source": text.source, "comment": text.comment, "n": text.n,
            "values": {k: pack(v) for k, v in text.values.items()}}


def unpack(data):
    if not isinstance(data, dict):
        return data
    try:
        if "size" in data:
            return Size(data["size"])
        if "parts" in data:
            return Text(parts=[unpack(p) for p in data["parts"]], separator=data["join"])
        return Text(data["context"], data["source"], data["comment"], int(data["n"]), {k: unpack(v) for k, v in data["values"].items()})
    except (KeyError, TypeError, ValueError, AttributeError):
        return ""


def shown(text) -> str:
    """The text as the user reads it; the interface replaces this with its translator. For files the engine writes itself."""
    return renderer(text)


renderer = str
