"""A list of local files with details read in the background; every tool page has its own."""
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PySide6.QtCore import Property, QUrl, Signal, Slot

from ..core.text import translate
from ..core.util import expand
from .base import Controller, plain
from .i18n import localized


def local(value) -> str:
    text = str(value.toString() if isinstance(value, QUrl) else value)
    return os.path.normpath(QUrl(text).toLocalFile()) if text.startswith("file:") else text


def paths_of(values) -> list[str]:
    values = plain(values)
    return [local(v) for v in (values if isinstance(values, (list, tuple)) else [values]) if v]


class FileList(Controller):
    changed = Signal()

    def __init__(self, app, extensions, details):
        super().__init__(app)
        self.extensions, self.details, self._items, self._loading = extensions, details, [], 0

    items = Property("QVariantList", lambda self: localized(self._items), notify=changed)
    count = Property(int, lambda self: len(self._items), notify=changed)
    loading = Property(bool, lambda self: self._loading > 0, notify=changed)

    @property
    def paths(self):
        return [i["path"] for i in self._items]

    @Slot("QVariant")
    def add(self, values):
        values = paths_of(values)
        known = set(self.paths)
        self._loading += 1
        self.changed.emit()

        def work():
            files = [str(p) for p in expand(values, self.extensions) if str(p) not in known]

            def read(path):
                item = {"path": path, "name": Path(path).name, "dir": str(Path(path).parent), "info": "", "tags": {}}
                try:
                    return {**item, **self.details(path)}
                except Exception as e:
                    return {**item, "info": str(e)}
            with ThreadPoolExecutor(6) as pool:
                return list(pool.map(read, files))

        def done(items):
            self._loading -= 1
            known = set(self.paths)
            fresh = [i for i in items if i["path"] not in known]
            self._items = self._items + fresh
            self.changed.emit()
            if not items and not all(v in known for v in values):
                self.error(translate("Common", "There are no supported files here."))
        self.background(work, done)

    @Slot("QVariant")
    def replace(self, values):
        self._items = []
        self.add(values)

    @Slot(str)
    def remove(self, path):
        self._items = [i for i in self._items if i["path"] != path]
        self.changed.emit()

    @Slot(int, int)
    def move(self, row, step):
        to = row + step
        if 0 <= row < len(self._items) and 0 <= to < len(self._items):
            items = list(self._items)
            items[row], items[to] = items[to], items[row]
            self._items = items
            self.changed.emit()

    @Slot()
    def clear(self):
        self._items = []
        self.changed.emit()

    @Slot()
    def reload(self):
        self.replace(self.paths)
