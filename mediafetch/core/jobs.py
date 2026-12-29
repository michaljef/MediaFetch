"""The one queue. Downloads, encodes and file tools are all jobs; only their lane differs."""
import threading
import time
import traceback
import uuid
import weakref
from dataclasses import asdict, dataclass, field

from . import paths, proc
from .logs import log
from .text import pack, unpack
from .util import UserError, read_json, write_json

QUEUED, EXTRACTING, DOWNLOADING, PROCESSING = "queued", "extracting", "downloading", "processing"
COMPLETED, FAILED, CANCELLED, PAUSED = "completed", "failed", "cancelled", "paused"
ACTIVE = {EXTRACTING, DOWNLOADING, PROCESSING}
FINISHED = {COMPLETED, FAILED, CANCELLED}
TEXTS = ("title", "status", "platform", "error", "result")  # can hold a translatable message

# kind -> lane. The audio library has one shared index, so its jobs run one after another.
LANES = {"media": "download", "audio": "audio", "encode": "encode"}


def packed(data: dict) -> dict:
    return {k: pack(v) if k in TEXTS else v for k, v in data.items()}


def unpacked(data: dict) -> dict:
    return {k: unpack(v) if k in TEXTS else v for k, v in data.items()}


class Stopped(BaseException):
    """Raised inside a worker when the user cancels or pauses. BaseException, so no handler swallows it."""


@dataclass
class Job:
    kind: str
    title: str
    spec: dict
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    state: str = QUEUED
    progress: float = 0.0
    done: int = 0
    total: int = 0
    speed: float = 0.0
    eta: int = -1
    rate: str = ""       # free text speed (encoder fps)
    status: str = ""     # current item
    platform: str = ""
    dest: str = ""
    error: str = ""
    thumb: str = ""
    result: str = ""
    outputs: list = field(default_factory=list)
    created: float = field(default_factory=time.time)
    finished: float = 0.0
    frozen: bool = False  # process suspended in place

    @property
    def lane(self):
        return LANES.get(self.kind, "tools")


class Context:
    """What a runner sees of its job."""
    def __init__(self, queue, job):
        self.queue, self.job, self.stopping = queue, job, ""
        self.processes = weakref.WeakSet()
        self.event = threading.Event()

    def check(self):
        if self.stopping:
            raise Stopped(self.stopping)

    def update(self, **values):
        for k, v in values.items():
            setattr(self.job, k, v)
        self.queue.touch(self.job)

    def log(self, text, category="downloader", level="info"):
        log(text, category, level)

    def output(self, path):
        path = str(path)
        if path not in self.job.outputs:
            self.job.outputs.append(path)
            self.queue.touch(self.job)

    def stop(self, why):
        self.stopping = why
        self.event.set()
        for p in list(self.processes):
            proc.kill(p)


class Queue:
    def __init__(self, config, on_change=lambda: None):
        self.config, self.on_change = config, on_change
        self.runners, self.jobs, self.active = {}, [], {}
        self.lock = threading.RLock()
        self.dirty, self.structure = set(), 0
        self.closing = False
        self.path, self.history_path = paths.DATA / "queue.json", paths.DATA / "history.json"
        self.history = [unpacked(h) for h in read_json(self.history_path, [])]
        for data in read_json(self.path, []):
            try:
                job = Job(**unpacked(data))
            except TypeError:
                continue
            if job.state not in FINISHED:  # never start anything by itself after a restart
                job.state, job.frozen, job.speed, job.status = PAUSED, False, 0, ""
            self.jobs.append(job)

    def limit(self, lane):
        return {"download": self.config["max_downloads"], "encode": self.config["max_encodes"], "audio": 1}.get(lane, 2)

    # ---- changes
    def add(self, kind, title, spec, **values) -> Job:
        job = Job(kind, title, spec, **values)
        with self.lock:
            self.jobs.append(job)
        log(f"Queued [{kind}] {title}", "queue")
        self.changed()
        return job

    def get(self, job_id) -> Job | None:
        return next((j for j in self.jobs if j.id == job_id), None)

    def touch(self, job):
        with self.lock:
            self.dirty.add(job.id)
        self.on_change()

    def changed(self):
        with self.lock:
            self.structure += 1
            if not self.closing:
                self.save()
                self._fill()
        self.on_change()

    def _fill(self):
        running = [ctx.job.lane for ctx in self.active.values()]
        for job in self.jobs:
            if job.state == QUEUED and job.id not in self.active and running.count(job.lane) < self.limit(job.lane):
                running.append(job.lane)
                ctx = self.active[job.id] = Context(self, job)
                job.state, job.error, job.result = EXTRACTING if job.lane in ("download", "audio") else PROCESSING, "", ""
                threading.Thread(target=self._work, args=(ctx,), daemon=True, name=f"job-{job.id}").start()

    def _work(self, ctx):
        job = ctx.job
        proc.bind(ctx)
        state, error = COMPLETED, ""
        try:
            job.result = self.runners[job.kind](job.spec, ctx) or ""
            ctx.check()
        except Stopped:
            state = ctx.stopping
        except Exception as e:
            if ctx.stopping:
                state = ctx.stopping
            else:
                state, error = FAILED, str(e) or type(e).__name__
                if not isinstance(e, UserError):
                    log(traceback.format_exc(), "queue", "error")
        finally:
            proc.bind(None)
            for p in list(ctx.processes):
                proc.kill(p)
        with self.lock:
            job.state, job.error, job.speed, job.eta, job.rate, job.frozen = state, error, 0, -1, "", False
            if state == COMPLETED:
                job.progress = 100
            if state in FINISHED:
                job.finished, job.status = time.time(), ""
                self._remember(job)
            self.active.pop(job.id, None)
        log(f"{state}: {job.title}" + (f" – {error}" if error else ""), "queue", "error" if error else "info")
        self.changed()

    def _remember(self, job):
        self.history.insert(0, {"title": job.title, "kind": job.kind, "state": job.state, "platform": job.platform,
                                "url": job.spec.get("url", ""), "outputs": job.outputs[:200], "dest": job.dest,
                                "error": job.error, "time": job.finished})
        del self.history[500:]
        write_json(self.history_path, [packed(h) for h in self.history])

    # ---- commands
    def cancel(self, job_id):
        self._stop(job_id, CANCELLED)

    def _stop(self, job_id, state):
        with self.lock:
            job, ctx = self.get(job_id), self.active.get(job_id)
            if ctx:
                ctx.stop(state)
            elif job and job.state in (QUEUED, PAUSED):
                job.state = state
        self.changed()

    def pause(self, job_id):
        """Encoders are suspended in place, downloads stop and continue from the partial file."""
        with self.lock:
            job, ctx = self.get(job_id), self.active.get(job_id)
            if ctx and job.lane in ("encode", "tools"):
                live = [p for p in list(ctx.processes) if p.poll() is None]
                if live and all(proc.suspend(p) for p in live):
                    job.frozen, job.state = True, PAUSED
                self.touch(job)
                return
        self._stop(job_id, PAUSED)

    def resume(self, job_id):
        with self.lock:
            job, ctx = self.get(job_id), self.active.get(job_id)
            if ctx and job.frozen:
                for p in list(ctx.processes):
                    proc.resume(p)
                job.frozen, job.state = False, PROCESSING
            elif job and not ctx and job.state == PAUSED:
                job.state = QUEUED
        self.changed()

    def retry(self, job_id):
        with self.lock:
            job = self.get(job_id)
            if job and job.state in (FAILED, CANCELLED) and job_id not in self.active:
                job.state, job.error, job.progress, job.finished, job.outputs = QUEUED, "", 0, 0, []
        self.changed()

    def remove(self, job_id):
        with self.lock:
            if job_id in self.active:
                return
            self.jobs = [j for j in self.jobs if j.id != job_id]
        self.changed()

    def move(self, job_id, step):
        with self.lock:
            i = next((i for i, j in enumerate(self.jobs) if j.id == job_id), -1)
            j = i + step
            if i >= 0 and 0 <= j < len(self.jobs):
                self.jobs[i], self.jobs[j] = self.jobs[j], self.jobs[i]
        self.changed()

    def clear_finished(self):
        with self.lock:
            self.jobs = [j for j in self.jobs if j.state not in FINISHED]
        self.changed()

    def each(self, action, states):
        for job in [j for j in self.jobs if j.state in states]:
            action(job.id)

    def clear_history(self):
        self.history = []
        write_json(self.history_path, [])

    def summary(self) -> dict:
        with self.lock:
            jobs = list(self.jobs)
        open_jobs = [j for j in jobs if j.state not in FINISHED]
        batch = [j for j in jobs if j.state != CANCELLED]
        return {"active": sum(j.state in ACTIVE for j in jobs), "waiting": sum(j.state == QUEUED for j in jobs),
                "paused": sum(j.state == PAUSED for j in jobs), "failed": sum(j.state == FAILED for j in jobs),
                "done": sum(j.state == COMPLETED for j in jobs), "open": len(open_jobs),
                "speed": sum(j.speed for j in jobs if j.state == DOWNLOADING),
                "progress": sum(100 if j.state in FINISHED else j.progress for j in batch) / len(batch) if batch else 0}

    def save(self):
        write_json(self.path, [packed(asdict(j)) for j in self.jobs])

    def close(self, timeout=8):
        """Stop everything. Unfinished jobs are stored as paused; nothing stays in the background."""
        with self.lock:
            self.closing = True
            for ctx in list(self.active.values()):
                ctx.stop(PAUSED)
        end = time.time() + timeout
        while self.active and time.time() < end:
            time.sleep(0.05)
        with self.lock:
            for j in self.jobs:
                if j.state not in FINISHED:
                    j.state, j.frozen = PAUSED, False
            self.save()
