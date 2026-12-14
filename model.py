"""Local scanner data and quantity operations."""
import json
import os
import sys
from pathlib import Path
from time import time
from uuid import uuid4

ROOT = Path(__file__).resolve().parent
CATALOG = {str(row["id"]): row for row in json.loads(
    (ROOT / "assets/catalog.json").read_text(encoding="utf-8")
)}
DATA_DIR = (
    Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local") / "ArchiScanner"
    if getattr(sys, "frozen", False)
    else ROOT / "data"
)
STATE_FILE = DATA_DIR / "state.json"


def merge(previous, scanned, mode):
    result = previous.copy()
    for monster, quantity in scanned.items():
        result[monster] = quantity + (previous.get(monster, 0) if mode == "add" else 0)
    return result


def new_id():
    return uuid4().hex


class Store:
    def __init__(self, path=STATE_FILE):
        self.path = path
        self.state = {
            "version": 2, "language": "Français", "areas": {}, "sessions": {},
            "links": {}, "pending": None, "scan_speed": 1.0,
            "fast_farm_history": [], "fast_farm_hotkey": "", "fast_farm_target": None,
            "browser_pages": [], "browser_pairing_code": "",
        }
        if path.exists():
            stored = json.loads(path.read_text(encoding="utf-8"))
            if stored.get("version") != 2:
                raise ValueError("The prototype state must be set aside before launching.")
            self.state.update(stored)
        self.state.pop("characters", None)
        for session in self.state["sessions"].values():
            session.pop("character", None)

    def save(self):
        self.path.parent.mkdir(exist_ok=True)
        temporary = self.path.with_suffix(".tmp")
        with temporary.open("w", encoding="utf-8") as output:
            json.dump(self.state, output, ensure_ascii=False, indent=2)
            output.flush()
            os.fsync(output.fileno())
        temporary.replace(self.path)


def queue_for(kinds, steps):
    return [key for key, row in CATALOG.items()
            if row["kind"] in kinds and row["step"] in steps]


def set_selection(session, queue, mode):
    session.update(queue=queue, cursor=0, mode=mode)
    if mode == "discard":
        session["counts"] = {}


def record(session, quantity):
    key = session["queue"][session["cursor"]]
    session["counts"] = merge(session["counts"], {key: quantity}, session["mode"])
    session["cursor"] += 1
    session["last_scanned_at"] = time()
