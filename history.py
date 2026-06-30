import json
import os
from datetime import datetime
from pathlib import Path

# ---------------------------------------------------------------------------
# HISTORY MODULE
# ---------------------------------------------------------------------------
# Automatically stores the last 10 downloads as a JSON file.
# Each entry: title, filename, date, size (bytes), folder.
# ---------------------------------------------------------------------------

HISTORY_FILE = Path(__file__).parent / "history.json"
MAX_ENTRIES = 10


def load_history():
    """Return the list of history entries."""
    if HISTORY_FILE.exists():
        try:
            with open(HISTORY_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return []


def save_history(history):
    """Persist the history list to disk."""
    with open(HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(history, f, indent=2, ensure_ascii=False)


def add_entry(title, filename, file_size, folder):
    """Insert a new entry at the top and trim to MAX_ENTRIES."""
    history = load_history()
    entry = {
        "title": title or "Sin titulo",
        "filename": filename or "",
        "date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "size": file_size if file_size else 0,
        "folder": folder or ""
    }
    history.insert(0, entry)
    if len(history) > MAX_ENTRIES:
        history = history[:MAX_ENTRIES]
    save_history(history)


def get_history():
    """Return the current history list."""
    return load_history()
