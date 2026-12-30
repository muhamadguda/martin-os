import os as _os
import sys as _sys

if _sys.platform == "win32" and "SSL_CERT_FILE" not in _os.environ:
    # Windows fetches many root certificates only when one of its own programs needs them; Python then can't check api.telegram.org.
    try:
        import certifi as _certifi
        _os.environ["SSL_CERT_FILE"] = _certifi.where()
    except ImportError:
        pass
