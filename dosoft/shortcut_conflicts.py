"""Avoid key combinations already assigned to ArchiScanner actions."""
import json
import os
import sys
from pathlib import Path


def archiscanner_shortcuts():
    if getattr(sys, "frozen", False):
        root = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local") / "ArchiScanner"
        state_file = root / "state.json"
    else:
        state_file = Path(__file__).resolve().parent.parent / "data" / "state.json"
    try:
        state = json.loads(state_file.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return set()
    values = [state.get("fast_farm_hotkey", "")]
    values.extend(row.get("shortcut", "") for row in state.get("browser_pages", []))
    return {str(value).replace(" ", "").casefold() for value in values if value}


def conflicts_with_archiscanner(shortcut):
    normalized = str(shortcut or "").replace(" ", "").casefold()
    return bool(normalized and normalized in archiscanner_shortcuts())
