from PySide6.QtCore import Property, QAbstractListModel, QModelIndex, QObject, Qt, QTimer, Signal, Slot

from ..core import jobs
from ..core.audio import AUDIO, VIDEO
from ..core.convert import IMAGE_IN
from ..core.text import translate
from ..core.util import clock
from .base import Controller
from .i18n import date, size, tr

STATES = {"queued": translate("Queue", "Waiting"), "extracting": translate("Queue", "Loading"), "downloading": translate("Queue", "Downloading"), "processing": translate("Queue", "Processing"),
          "completed": translate("Common", "Done"), "failed": translate("Queue", "Failed"), "cancelled": translate("Queue", "Cancelled"), "paused": translate("Queue", "Paused")}
KINDS = {"media": translate("Common", "Downloads"), "audio": translate("Common", "Music"), "encode": translate("Queue", "Encoding"), "convert": translate("Queue", "Conversion"), "images": translate("Common", "Images"),
         "tags": translate("Queue", "Tags"), "lookup": translate("Queue", "Tag completion"), "cd": translate("Common", "CD export"), "install": translate("Queue", "Installation")}
FILTERS = {"all": None, "open": {jobs.QUEUED, jobs.PAUSED, *jobs.ACTIVE}, "done": {jobs.COMPLETED},
           "failed": {jobs.FAILED, jobs.CANCELLED}}


def preview(job):
    path = next((p for p in job.outputs if p.lower().endswith(tuple(AUDIO | VIDEO | IMAGE_IN))), "")
    return path and not job.thumb and f"image://cover/{path}" or job.thumb


def view(j) -> dict:
    parts = []
    if j.state == jobs.DOWNLOADING:
        parts = [f"{size(j.done)} / {size(j.total)}" if j.total else size(j.done) if j.done else "",
                 f"{size(j.speed)}/s" if j.speed else ""]
    elif j.state == jobs.PROCESSING:
        parts = [j.rate]
    if j.state in jobs.ACTIVE and j.eta >= 0:
        parts.append(tr(translate("Queue", "{time} left").put(time=clock(j.eta))))
    return {"id": j.id, "title": tr(j.title), "kind": tr(KINDS.get(j.kind, j.kind)), "state": j.state,
            "label": tr(STATES[j.state]), "progress": j.progress, "line": " · ".join(filter(None, parts)),
            "status": tr(j.status), "error": tr(j.error), "result": tr(j.result), "platform": tr(j.platform), "thumb": preview(j),
            "active": j.state in jobs.ACTIVE, "files": len(j.outputs), "file": j.outputs[0] if len(j.outputs) == 1 else "",
            "dest": j.dest or (j.outputs[0] if j.outputs else ""), "pausable": j.kind != "install"}


class Rows(QAbstractListModel):
    ROLE = Qt.ItemDataRole.UserRole + 1

    def __init__(self, parent):
        super().__init__(parent)
        self.ids, self.data_ = [], {}

    def roleNames(self):
        return {self.ROLE: b"job"}

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.ids)

    def data(self, index, role=0):
        if index.isValid() and index.row() < len(self.ids) and role == self.ROLE:
            return self.data_[self.ids[index.row()]]

    def sync(self, views):
        """Smallest possible change, so the list keeps its scroll position."""
        new = [v["id"] for v in views]
        table = {v["id"]: v for v in views}
        for row in range(len(self.ids) - 1, -1, -1):
            if self.ids[row] not in table:
                self.beginRemoveRows(QModelIndex(), row, row)
                del self.ids[row]
                self.endRemoveRows()
        old, self.data_ = self.data_, table
        known = set(self.ids)
        if self.ids != [i for i in new if i in known]:
            self.beginResetModel()
            self.ids = new
            self.endResetModel()
            return
        for row, i in enumerate(new):
            if i not in known:
                self.beginInsertRows(QModelIndex(), row, row)
                self.ids.insert(row, i)
                self.endInsertRows()
        for row, i in enumerate(new):
            if old.get(i) != table[i]:
                self.dataChanged.emit(self.index(row), self.index(row), [self.ROLE])


class QueueController(Controller):
    changed = Signal()
    historyChanged = Signal()
    finished = Signal(str, bool)
    _poke = Signal()

    def __init__(self, app, queue):
        super().__init__(app)
        self.queue, self._rows, self._filter, self._summary = queue, Rows(self), "all", queue.summary()
        self._ended = {j.id for j in queue.jobs if j.state in jobs.FINISHED}
        self._history = 0
        self.timer = QTimer(self, singleShot=True, interval=140)
        self.timer.timeout.connect(self.refresh)
        self._poke.connect(lambda: self.timer.isActive() or self.timer.start())
        queue.on_change = self._poke.emit  # called from worker threads
        self.refresh()

    @Slot()
    def refresh(self):
        with self.queue.lock:
            all_jobs = list(self.queue.jobs)
            self.queue.dirty.clear()
        wanted = FILTERS[self._filter]
        self._rows.sync([view(j) for j in all_jobs if wanted is None or j.state in wanted])
        for j in all_jobs:
            if j.state in jobs.FINISHED and j.id not in self._ended:
                self._ended.add(j.id)
                if j.state != jobs.CANCELLED:
                    self.finished.emit(tr(j.title), j.state == jobs.COMPLETED)
            elif j.state not in jobs.FINISHED:
                self._ended.discard(j.id)
        self._summary = self.queue.summary()
        self.changed.emit()
        if len(self.queue.history) != self._history or self.queue.history:
            self._history = len(self.queue.history)
            self.historyChanged.emit()

    rows = Property(QObject, lambda self: self._rows, constant=True)

    def _view_summary(self):
        s = self._summary
        return {**s, "speedText": f"{size(s['speed'])}/s" if s["speed"] else ""}
    summary = Property("QVariantMap", _view_summary, notify=changed)

    def _set_filter(self, value):
        self._filter = value
        self.refresh()
    filter = Property(str, lambda self: self._filter, _set_filter, notify=changed)

    def _history_view(self):
        return [{**h, "title": tr(h["title"]), "platform": tr(h["platform"]), "kind": tr(KINDS.get(h["kind"], h["kind"])), "label": tr(STATES[h["state"]]), "error": tr(h["error"]),
                 "when": date(h["time"]), "file": (h["outputs"] or [""])[0]}
                for h in self.queue.history[:200]]
    history = Property("QVariantList", _history_view, notify=historyChanged)

    @Slot(str, str)
    def act(self, action, job_id):
        {"cancel": self.queue.cancel, "pause": self.queue.pause, "resume": self.queue.resume, "retry": self.queue.retry,
         "remove": self.queue.remove}[action](job_id)

    @Slot(str, int)
    def move(self, job_id, step):
        self.queue.move(job_id, step)

    @Slot(str)
    def bulk(self, action):
        q = self.queue
        if action == "pause":
            q.each(q.pause, {jobs.QUEUED, *jobs.ACTIVE})
        elif action == "resume":
            q.each(q.resume, {jobs.PAUSED})
        elif action == "retry":
            q.each(q.retry, {jobs.FAILED, jobs.CANCELLED})
        elif action == "cancel":
            q.each(q.cancel, {jobs.QUEUED, jobs.PAUSED, *jobs.ACTIVE})
        elif action == "clear":
            q.clear_finished()
        elif action == "history":
            q.clear_history()
            self.historyChanged.emit()

    @Slot(str, result="QVariantList")
    def outputs(self, job_id):
        job = self.queue.get(job_id)
        return list(job.outputs) if job else []
