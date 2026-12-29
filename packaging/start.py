import os
import sys

if sys.platform.startswith("linux") and getattr(sys, "frozen", False):
    # PyInstaller points this to our own libraries. FFmpeg and other system programs must not get them.
    original = os.environ.pop("LD_LIBRARY_PATH_ORIG", None)
    os.environ.pop("LD_LIBRARY_PATH", None)
    if original:
        os.environ["LD_LIBRARY_PATH"] = original
    import ssl
    if not os.environ.get("SSL_CERT_FILE") and not ssl.create_default_context().cert_store_stats()["x509_ca"]:
        # OpenSSL inside the package looks where Ubuntu has its certificates, other systems keep them elsewhere
        import certifi
        os.environ["SSL_CERT_FILE"] = next((f for f in ("/etc/ssl/certs/ca-certificates.crt", "/etc/pki/tls/certs/ca-bundle.crt") if os.path.isfile(f)), certifi.where())

from mediafetch.ui.app import main  # noqa: E402

sys.exit(main())
