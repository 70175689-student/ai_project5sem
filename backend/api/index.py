import sys
from pathlib import Path

BACKEND_DIR = str(Path(__file__).resolve().parent.parent)
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

try:
    from main import app  # noqa: F401
except Exception as exc:  # pragma: no cover
    from fastapi import FastAPI

    _err = f"{type(exc).__name__}: {exc}"
    app = FastAPI(title="Classmate AI (Diagnostic)")

    @app.get("/health")
    def _diag_health():
        return {"status": "error", "error": _err}

    @app.get("/docs")
    def _diag_docs():
        return {"status": "error", "error": _err}
