import json
import os
from pathlib import Path

# ---------------------------------------------------------------------------
# CONFIGURATION MODULE
# ---------------------------------------------------------------------------
# Handles persistent user settings: download folder, etc.
# ---------------------------------------------------------------------------

CONFIG_FILE = Path(__file__).parent / "config.json"

DEFAULT_CONFIG = {
    "download_folder": str(Path.home() / "Downloads")
}


def load_config():
    """Load configuration from disk. Returns a dict."""
    if CONFIG_FILE.exists():
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return DEFAULT_CONFIG.copy()


def save_config(cfg):
    """Persist configuration dict to disk."""
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2, ensure_ascii=False)


def get_download_folder():
    """Return the configured download folder, ensuring it exists."""
    cfg = load_config()
    folder = cfg.get("download_folder", DEFAULT_CONFIG["download_folder"])
    Path(folder).mkdir(parents=True, exist_ok=True)
    return folder


def set_download_folder(folder):
    """Update and save the download folder."""
    cfg = load_config()
    cfg["download_folder"] = folder
    save_config(cfg)