"""Engine of MediaFetch. Nothing in here knows about Qt."""
import os
import sys

if sys.platform in ("win32", "darwin"):  # added to the system store, which may lack roots it has not fetched yet
    try:
        import certifi
        os.environ.setdefault("SSL_CERT_FILE", certifi.where())
    except ImportError:
        pass
