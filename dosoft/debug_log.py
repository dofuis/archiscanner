"""Small, private-by-default diagnostic log for Dosoft tab switching."""
import json
import logging
from logging.handlers import RotatingFileHandler
import os
from pathlib import Path
import sys
import tempfile


LOGGER = logging.getLogger("dosoft.diagnostics")
LOG_PATH = None


def initialize():
    """Start a per-process log so stale Dosoft instances are distinguishable."""
    global LOG_PATH
    root = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
    folder = root / "ArchiScanner" / "Dosoft" / "logs"
    try:
        folder.mkdir(parents=True, exist_ok=True)
    except OSError:
        folder = Path(tempfile.gettempdir()) / "ArchiScanner-Dosoft-logs"
        folder.mkdir(parents=True, exist_ok=True)
    LOG_PATH = folder / f"dosoft-debug-{os.getpid()}.log"
    try:
        handler = RotatingFileHandler(LOG_PATH, maxBytes=2_000_000,
                                      backupCount=3, encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        LOGGER.handlers.clear()
        LOGGER.addHandler(handler)
        LOGGER.setLevel(logging.INFO)
        LOGGER.propagate = False
        record("startup", pid=os.getpid(), ppid=os.getppid(), executable=sys.executable,
               argv=sys.argv, source=__file__, cwd=os.getcwd())
        return str(LOG_PATH)
    except OSError:
        LOG_PATH = None
        return ""


def record(event, **fields):
    if not LOGGER.handlers:
        return
    try:
        LOGGER.info("%s %s", event, json.dumps(fields, ensure_ascii=False, default=str))
    except Exception:
        pass


def log_path():
    return str(LOG_PATH) if LOG_PATH else ""
