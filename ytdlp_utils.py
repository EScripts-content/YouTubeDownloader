import os
import shutil
import subprocess
import sys
import uuid
import urllib.request
from pathlib import Path

# ---------------------------------------------------------------------------
# YT-DLP UTILITIES MODULE
# ---------------------------------------------------------------------------
# Downloads use the bundled yt_dlp Python API.
# The CLI binary (engine/yt-dlp.exe) is used ONLY for self-update.
# ---------------------------------------------------------------------------

try:
    import yt_dlp
except ImportError:
    yt_dlp = None

from utils import check_ffmpeg

YT_DLP_URL = "https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp.exe"


def _get_engine_dir():
    """Return the engine/ folder path next to the .exe (or project root in dev)."""
    if getattr(sys, 'frozen', False):
        base = Path(sys.executable).parent
    else:
        base = Path(__file__).parent
    engine = base / "engine"
    engine.mkdir(exist_ok=True)
    return engine


def get_ytdlp_exe():
    """Return the path to the local yt-dlp.exe, or None if not yet downloaded."""
    engine = _get_engine_dir()
    exe = engine / "yt-dlp.exe"
    return str(exe) if exe.exists() else None


def ensure_ytdlp_binary():
    """Download yt-dlp.exe to engine/ if not present. Returns path or None."""
    exe = get_ytdlp_exe()
    if exe:
        return exe
    try:
        engine = _get_engine_dir()
        exe = engine / "yt-dlp.exe"
        urllib.request.urlretrieve(YT_DLP_URL, str(exe))
        return str(exe) if exe.exists() else None
    except Exception:
        return None


def ensure_ytdlp():
    """Return True if the yt_dlp Python module is importable."""
    return yt_dlp is not None


def update_ytdlp():
    """Update yt-dlp using the local engine/yt-dlp.exe binary."""
    CREATE_NO_WINDOW = 0x08000000

    exe = ensure_ytdlp_binary()
    if not exe:
        return False

    try:
        subprocess.run(
            [exe, "-U"],
            capture_output=True,
            text=True,
            timeout=60,
            shell=False,
            creationflags=CREATE_NO_WINDOW,
        )
        return True
    except Exception:
        return False


def get_ytdlp_version():
    """Return the installed yt-dlp version string, or empty."""
    exe = get_ytdlp_exe()
    if not exe:
        return ""
    try:
        CREATE_NO_WINDOW = 0x08000000
        result = subprocess.run(
            [exe, "--version"], capture_output=True, text=True, timeout=10,
            creationflags=CREATE_NO_WINDOW,
        )
        return result.stdout.strip()
    except Exception:
        return ""


# ---------------------------------------------------------------------------
# Video information extraction (no subprocess, no text parsing)
# ---------------------------------------------------------------------------

def get_video_info(url):
    """
    Extract metadata from a YouTube URL using YoutubeDL.extract_info().
    Returns the raw info dict.
    Raises RuntimeError with a friendly message for known error cases.
    """
    if not ensure_ytdlp():
        raise RuntimeError("yt_dlp no esta instalado. Ejecuta: pip install -r requirements.txt")

    ydl_opts = {
        "quiet": True,
        "no_warnings": True,
        "skip_download": True,
    }

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)
            return info
    except yt_dlp.utils.DownloadError as e:
        msg = str(e).lower()
        if "private" in msg:
            raise RuntimeError("Este video es privado.")
        elif "age" in msg and "restrict" in msg:
            raise RuntimeError("Este video tiene restriccion de edad.")
        elif "unavailable" in msg or "not available" in msg:
            raise RuntimeError("El video no esta disponible.")
        elif "invalid" in msg and "url" in msg:
            raise RuntimeError("URL invalida.")
        elif "no video" in msg:
            raise RuntimeError("No se encontro video en esa URL.")
        else:
            raise RuntimeError(f"Error de descarga: {str(e)}")
    except Exception as e:
        raise RuntimeError(f"No se pudo obtener informacion: {str(e)}")


# ---------------------------------------------------------------------------
# Format parsing (real formats from yt-dlp, no hardcoded lists)
# ---------------------------------------------------------------------------

def parse_formats(info):
    """
    Parse the 'formats' list from yt-dlp info into three categories:
      - video_audio: ALL available resolutions (for display purposes).
                    In mode 'video_audio', we show ALL video resolutions
                    (both combined streams and video-only streams) because
                    yt-dlp can merge the best video + best audio automatically
                    when FFmpeg is available.
      - video_only:  pure video streams that have NO audio.
      - audio_only:  pure audio streams.

    For the video_audio list, we group by height (resolution) to avoid
    duplicates like having both "137 (mp4)" and "399 (webm)" at 1080p.
    We show the user only the resolution they want, and build the format
    selector dynamically during download.

    Returns a dict with sorted, deduplicated lists.
    """
    formats = info.get("formats", [])

    # Build a set of all unique resolutions from both video_audio and video_only
    resolution_set = set()
    video_only_detail = []
    audio_only = []

    # Track distinct audio entries
    seen_ao = set()

    for f in formats:
        vcodec = f.get("vcodec", "none")
        acodec = f.get("acodec", "none")
        height = f.get("height") or 0
        width = f.get("width") or 0
        ext = f.get("ext", "unknown")
        fid = f.get("format_id", "")
        filesize = f.get("filesize") or f.get("filesize_approx")

        has_video = vcodec != "none"
        has_audio = acodec != "none"

        # Collect all unique video resolutions
        if has_video:
            # Use height as the key, fallback to width
            res_key = height if height else (width if width else 0)
            if res_key:
                resolution_set.add(res_key)

            # Store details for video_only (needed for format_id mapping)
            if has_video and not has_audio and height:
                label = f"{height}p"
                video_only_detail.append({
                    "format_id": fid,
                    "resolution": label,
                    "height": height,
                    "ext": ext,
                    "filesize": filesize,
                })

        # Collect audio-only streams
        if has_audio and not has_video:
            abr = f.get("abr") or 0
            codec = f.get("acodec", "unknown")
            key = f"{ext}-{codec}-{abr}"
            if key not in seen_ao:
                seen_ao.add(key)
                audio_only.append({
                    "format_id": fid,
                    "ext": ext,
                    "codec": codec,
                    "abr": abr,
                    "filesize": filesize,
                    "label": f"{ext.upper()} {abr}kbps ({codec})"
                })

    # Sort unique resolutions descending
    sorted_resolutions = sorted(resolution_set, reverse=True)

    # Build video_audio list (one entry per resolution)
    # These are the resolutions the user can choose from.
    # We use the resolution height as the format_id for dynamic selector building.
    video_audio = []
    for res_h in sorted_resolutions:
        label = f"{res_h}p"
        # Try to find a filesize from video_only_detail or combined formats
        best_filesize = None
        for vod in video_only_detail:
            if vod["height"] == res_h and vod["filesize"]:
                best_filesize = vod["filesize"]
                break
        if not best_filesize:
            for f in formats:
                if (f.get("height") == res_h and
                        (f.get("filesize") or f.get("filesize_approx"))):
                    best_filesize = f.get("filesize") or f.get("filesize_approx")
                    break

        video_audio.append({
            "format_id": str(res_h),  # Use height as ID for dynamic selector
            "resolution": label,
            "height": res_h,
            "ext": "mp4",  # Will be merged as mp4
            "filesize": best_filesize,
            "label": label
        })

    # Build video_only list (deduplicated by height)
    seen_vo = set()
    video_only = []
    for vod in video_only_detail:
        res_key = vod["height"]
        if res_key not in seen_vo:
            seen_vo.add(res_key)
            video_only.append({
                "format_id": vod["format_id"],
                "resolution": vod["resolution"],
                "height": vod["height"],
                "ext": vod["ext"],
                "filesize": vod["filesize"],
                "label": f"{vod['resolution']} ({vod['ext']})"
            })

    # Sort by height descending
    video_only.sort(key=lambda x: x["height"], reverse=True)
    audio_only.sort(key=lambda x: x["abr"], reverse=True)

    return {
        "video_audio": video_audio,
        "video_only": video_only,
        "audio_only": audio_only
    }


# ---------------------------------------------------------------------------
# Download engine (progress via yt-dlp progress_hooks)
# ---------------------------------------------------------------------------

def build_format_selector(mode, chosen_format_id):
    """
    Build the yt-dlp 'format' string dynamically.

    For video_audio mode:
      - chosen_format_id is the target height (e.g., "1080")
      - Builds: bestvideo[height<=1080]+bestaudio/best[height<=1080]
      - This picks the best video stream up to 1080p and merges with best audio.

    For video_only mode:
      - chosen_format_id is a specific format_id (e.g., "137").
      - Returns that format_id directly.

    For audio_only mode:
      - Returns "bestaudio/best".
    """
    if mode == "video_audio" and chosen_format_id and chosen_format_id not in ("", "best"):
        try:
            target_height = int(chosen_format_id)
            return f"bestvideo[height<={target_height}]+bestaudio/best[height<={target_height}]"
        except (ValueError, TypeError):
            pass

    if mode == "audio_only":
        return "bestaudio/best"

    if mode == "video_only" and chosen_format_id and chosen_format_id not in ("", "bestvideo", "best"):
        return chosen_format_id

    if mode == "video_only":
        return "bestvideo"

    return "best"


def download_video(url, output_folder, format_selector, mode, audio_ext, progress_hook):
    """
    Download a single video with yt_dlp API.

    Parameters
    ----------
    url : str
        Video URL.
    output_folder : str
        Destination directory.
    format_selector : str
        yt-dlp format string.
    mode : str
        One of 'video_audio', 'video_only', 'audio_only'.
    audio_ext : str
        Preferred audio extension when mode is 'audio_only' (e.g. 'mp3', 'm4a').
    progress_hook : callable
        Function receiving yt-dlp progress dicts.

    Returns
    -------
    dict
        {success: bool, title: str, filename: str, path: str, error: str}
    """
    if not ensure_ytdlp():
        return {"success": False, "error": "yt_dlp no esta instalado"}

    # Use a unique prefix so we can reliably find the resulting file afterwards.
    task_prefix = str(uuid.uuid4())[:8]
    outtmpl = os.path.join(output_folder, f"{task_prefix}_%(title)s.%(ext)s")

    ydl_opts = {
        "format": format_selector,
        "outtmpl": outtmpl,
        "noplaylist": True,
        "progress_hooks": [progress_hook],
        "quiet": True,
        "no_warnings": True,
    }

    # Audio-only handling
    if mode == "audio_only":
        if check_ffmpeg() and audio_ext:
            ydl_opts["postprocessors"] = [{
                "key": "FFmpegExtractAudio",
                "preferredcodec": audio_ext,
                "preferredquality": "192",
            }]
        else:
            # No FFmpeg: just grab the best native audio format as-is.
            ydl_opts["format"] = "bestaudio/best"

    # When mixing separate video + audio tracks, yt-dlp can auto-merge if FFmpeg exists.
    if check_ffmpeg() and mode != "audio_only":
        ydl_opts["merge_output_format"] = "mp4"

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
            title = info.get("title", "video")

            # Find the actual file(s) written by yt-dlp.
            folder = Path(output_folder)
            candidates = [
                f for f in folder.iterdir()
                if f.is_file() and f.name.startswith(task_prefix)
            ]

            if not candidates:
                return {"success": False, "error": "No se encontro el archivo descargado"}

            # Pick the largest file (the real media file, not fragments).
            downloaded_file = max(candidates, key=lambda x: x.stat().st_size)
            filename = downloaded_file.name

            # Remove the task prefix for a clean final name.
            clean_name = filename.replace(f"{task_prefix}_", "", 1)
            clean_path = folder / clean_name

            if not clean_path.exists():
                downloaded_file.rename(clean_path)
                final_path = str(clean_path)
                final_name = clean_name
            else:
                # Collision: keep the prefixed name to avoid overwriting.
                final_path = str(downloaded_file)
                final_name = filename

            return {
                "success": True,
                "title": title,
                "filename": final_name,
                "path": final_path,
                "error": None
            }

    except yt_dlp.utils.DownloadError as e:
        return {"success": False, "error": str(e)}
    except Exception as e:
        return {"success": False, "error": str(e)}