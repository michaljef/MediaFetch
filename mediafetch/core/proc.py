"""Child processes: no console window, no shell, tied to the job that started them."""
import ctypes
import os
import signal
import subprocess
import threading

NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
_owner = threading.local()


def bind(ctx):
    """Processes started by this thread belong to ctx (None = nobody)."""
    _owner.ctx = ctx


def adopt(process):
    ctx = getattr(_owner, "ctx", None)
    if ctx is not None:
        ctx.processes.add(process)
        if ctx.stopping:
            kill(process)


def popen(cmd, **kw):
    kw.setdefault("stdin", subprocess.DEVNULL)
    p = subprocess.Popen([str(c) for c in cmd], creationflags=NOWIN, **kw)
    adopt(p)
    return p


def run(cmd, timeout=None, text=True, env=None):
    """Like subprocess.run(capture_output=True) but cancellable through the owning job."""
    kw = {"encoding": "utf-8", "errors": "replace"} if text else {}
    p = popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, **kw)
    try:
        out, err = p.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        kill(p)
        p.communicate()
        raise
    ctx = getattr(_owner, "ctx", None)
    if ctx is not None:
        ctx.check()
    return subprocess.CompletedProcess(cmd, p.returncode, out, err)


def kill(process):
    try:
        if process.poll() is None:
            resume(process)
            process.kill()
    except OSError:
        pass


def suspend(process) -> bool:
    return _signal(process, "NtSuspendProcess", "SIGSTOP")


def resume(process) -> bool:
    return _signal(process, "NtResumeProcess", "SIGCONT")


def _signal(process, nt_name, posix_name) -> bool:
    if process.poll() is not None:
        return False
    if os.name == "nt":
        return getattr(ctypes.windll.ntdll, nt_name)(ctypes.c_void_p(int(process._handle))) == 0
    os.kill(process.pid, getattr(signal, posix_name))
    return True
