"""Shared base of the controllers QML talks to."""
import threading

from PySide6.QtCore import QObject, Signal

from ..core.extractor import explain
from ..core.logs import log
from ..core.util import UserError
from .i18n import tr


def plain(value):
    """QJSValue or QVariant wrapper -> ordinary Python data."""
    return value.toVariant() if hasattr(value, "toVariant") else value


class Controller(QObject):
    _result = Signal(object, object)

    def __init__(self, app=None):
        super().__init__(app)
        self.app = app or self
        self._result.connect(lambda callback, value: callback(value))
        if app and hasattr(self, "changed"):  # texts are translated when they are read, so a new language only needs a new reading
            app.languageChanged.connect(self.changed)

    def background(self, work, done, failed=None):
        """Run work() outside the interface thread; done(value) or failed(text) runs back in it."""
        def body():
            try:
                value, callback = work(), done
            except Exception as e:
                log(f"{type(e).__name__}: {e}", "app", "error")
                value, callback = str(e) if isinstance(e, UserError) else explain(e), failed or self.error
            try:
                self._result.emit(callback, value)
            except RuntimeError:
                pass  # the window has been closed meanwhile
        threading.Thread(target=body, daemon=True).start()

    def info(self, text):
        self.app.toast.emit(tr(text), "ok")

    def error(self, text):
        self.app.toast.emit(tr(str(text)), "error")
