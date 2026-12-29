import os
import subprocess
import sys
import tempfile
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

os.environ["MEDIAFETCH_HOME"] = tempfile.mkdtemp(prefix="mediafetch-test-")  # never touch real data
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import pytest  # noqa: E402

from mediafetch.core import deps, logs  # noqa: E402
from mediafetch.core.jobs import Context, Job  # noqa: E402

logs.start()
deps.configure([d for d in os.environ.get("MEDIAFETCH_TEST_TOOLS", "").split(os.pathsep) if d])


@pytest.fixture(scope="session")
def qt():
    """The only Qt application of the whole run, there cannot be two."""
    from PySide6.QtGui import QGuiApplication
    return QGuiApplication(["test"])


@pytest.fixture(scope="session")
def media(tmp_path_factory):
    """Synthetic clips; no copyrighted or downloaded material."""
    root = tmp_path_factory.mktemp("media")

    def ff(*args):
        subprocess.run(["ffmpeg", "-v", "error", "-y", *args], check=True, cwd=root)
    ff("-f", "lavfi", "-i", "testsrc2=s=320x180:r=25:d=4", "-f", "lavfi", "-i", "sine=440:d=4", "-c:v", "libx264", "-c:a", "aac", "-movflags", "+faststart", "clip.mp4")
    ff("-f", "lavfi", "-i", "sine=330:d=5", "-metadata", "title=Song", "-metadata", "artist=Tester", "-metadata", "album=Demo", "-b:a", "128k", "song.mp3")
    return root


@pytest.fixture(scope="session")
def server(media):
    class Quiet(SimpleHTTPRequestHandler):
        def __init__(self, *a, **k):
            super().__init__(*a, directory=str(media), **k)

        def log_message(self, *a):
            pass
    s = ThreadingHTTPServer(("127.0.0.1", 0), Quiet)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{s.server_port}"
    s.shutdown()


class FakeQueue:
    def __init__(self, config=None):
        self.config, self.added = config, []

    def touch(self, job):
        pass

    def add(self, kind, title, spec, **values):
        self.added.append((kind, title, spec))


@pytest.fixture
def ctx():
    return Context(FakeQueue(), Job("test", "test", {}))
