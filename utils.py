import os
import shutil
import math

# ---------------------------------------------------------------------------
# UTILITIES MODULE
# ---------------------------------------------------------------------------


def check_ffmpeg():
    return shutil.which("ffmpeg") is not None


def format_size(bytes_size):
    if bytes_size is None or bytes_size == 0:
        return "0 B"
    units = ["B", "KB", "MB", "GB", "TB"]
    i = 0
    size = float(bytes_size)
    while size >= 1024 and i < len(units) - 1:
        size /= 1024
        i += 1
    return f"{size:.2f} {units[i]}"


def sanitize_filename(name):
    invalid_chars = '<>:"/\\|?*'
    for ch in invalid_chars:
        name = name.replace(ch, '_')
    return name.strip()


def is_safe_path(base, path):
    abs_base = os.path.abspath(base)
    abs_path = os.path.abspath(os.path.join(base, path))
    return abs_path.startswith(abs_base + os.sep) or abs_path == abs_base
