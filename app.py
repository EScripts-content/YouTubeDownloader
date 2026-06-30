from flask import Flask, render_template, request, jsonify, send_file
import json
import os
import subprocess
import sys
import threading
import uuid
import urllib.request
from pathlib import Path

# ---------------------------------------------------------------------------
# FLASK BACKEND
# ---------------------------------------------------------------------------

__version__ = "2.0.0"

if getattr(sys, 'frozen', False):
    BASE_DIR = Path(sys._MEIPASS)
else:
    BASE_DIR = Path(__file__).parent

app = Flask(__name__,
            template_folder=str(BASE_DIR / 'templates'),
            static_folder=str(BASE_DIR / 'static'))

from config import get_download_folder, set_download_folder, load_config
from history import add_entry, get_history
from utils import check_ffmpeg, format_size, is_safe_path
from ytdlp_utils import (
    ensure_ytdlp,
    ensure_ytdlp_binary,
    get_ytdlp_exe,
    get_ytdlp_version,
    update_ytdlp,
    get_video_info,
    parse_formats,
    build_format_selector,
    download_video
)

# ---------------------------------------------------------------------------
# Global state for progress tracking
# ---------------------------------------------------------------------------

download_lock = threading.Lock()
download_progress = {}

UPDATE_CHECK_URL = "https://api.github.com/repos/yt-dlp/yt-dlp/releases/latest"


def _set_task_status(task_id, **kwargs):
    with download_lock:
        if task_id in download_progress:
            download_progress[task_id].update(kwargs)


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/health")
def health():
    return jsonify({"status": "ok"})


@app.route("/api/version")
def version():
    return jsonify({"version": __version__})


@app.route("/api/config", methods=["GET", "POST"])
def config_endpoint():
    if request.method == "POST":
        data = request.json or {}

        folder = data.get("folder")
        if folder and os.path.isdir(folder):
            set_download_folder(folder)
            return jsonify({"success": True, "folder": folder})
        return jsonify({"error": "Carpeta no valida"}), 400

    folder = get_download_folder()
    return jsonify({
        "folder": folder,
        "ffmpeg_available": check_ffmpeg()
    })


@app.route("/api/info", methods=["POST"])
def info():
    data = request.json or {}
    url = data.get("url", "").strip()
    if not url:
        return jsonify({"error": "URL requerida"}), 400

    try:
        vid_info = get_video_info(url)
        formats = parse_formats(vid_info)

        thumbnails = vid_info.get("thumbnails", [])
        thumb_url = thumbnails[-1].get("url") if thumbnails else None

        upload_date_raw = vid_info.get("upload_date")
        upload_date_fmt = None
        if upload_date_raw and len(str(upload_date_raw)) == 8:
            d = str(upload_date_raw)
            upload_date_fmt = f"{d[0:4]}-{d[4:6]}-{d[6:8]}"

        return jsonify({
            "success": True,
            "title": vid_info.get("title", "Sin titulo"),
            "channel": vid_info.get("uploader", "Desconocido"),
            "duration": vid_info.get("duration"),
            "duration_string": vid_info.get("duration_string", ""),
            "view_count": vid_info.get("view_count"),
            "upload_date": upload_date_fmt,
            "thumbnail": thumb_url,
            "formats": formats,
            "original_url": vid_info.get("webpage_url", url)
        })
    except RuntimeError as e:
        return jsonify({"error": str(e)}), 400
    except Exception as e:
        return jsonify({"error": f"Error inesperado: {str(e)}"}), 500


@app.route("/api/download", methods=["POST"])
def download():
    data = request.json or {}
    urls_raw = data.get("urls", "")
    mode = data.get("mode", "video_audio")
    audio_ext = data.get("audio_ext", "mp3")
    output_folder = data.get("folder", get_download_folder())
    per_url_formats = data.get("per_url_formats", {})

    if not urls_raw:
        return jsonify({"error": "No se proporcionaron URLs"}), 400

    urls = [u.strip() for u in urls_raw.splitlines() if u.strip()]
    if not urls:
        return jsonify({"error": "No se proporcionaron URLs validas"}), 400

    Path(output_folder).mkdir(parents=True, exist_ok=True)

    task_id = str(uuid.uuid4())[:8]

    with download_lock:
        download_progress[task_id] = {
            "status": "starting",
            "current": 0,
            "total": len(urls),
            "message": "Iniciando...",
            "percent": 0.0,
            "speed": 0,
            "eta": 0,
            "done": False,
            "error": None,
            "results": []
        }

    def worker():
        try:
            for idx, url in enumerate(urls, 1):
                url_format = per_url_formats.get(url, "")
                _set_task_status(task_id, current=idx, status="downloading",
                                 message=f"Descargando {idx}/{len(urls)}...",
                                 percent=0.0, speed=0, eta=0)

                def progress_hook(d, _idx=idx):
                    if d.get("status") == "downloading":
                        total = d.get("total_bytes") or d.get("total_bytes_estimate", 0)
                        downloaded = d.get("downloaded_bytes", 0)
                        percent = (downloaded / total * 100) if total else 0.0
                        _set_task_status(task_id, status="downloading",
                                         percent=round(percent, 1),
                                         speed=d.get("speed", 0),
                                         eta=d.get("eta", 0))
                    elif d.get("status") == "finished":
                        _set_task_status(task_id, status="processing",
                                         message=f"Procesando {_idx}/{len(urls)}...",
                                         percent=100.0)
                    elif d.get("status") == "error":
                        _set_task_status(task_id, status="error",
                                         error=d.get("error", "Error desconocido"))

                result = download_video(
                    url=url, output_folder=output_folder,
                    format_selector=build_format_selector(mode, url_format),
                    mode=mode, audio_ext=audio_ext, progress_hook=progress_hook)

                if result["success"]:
                    with download_lock:
                        results = download_progress[task_id].get("results", [])
                        results.append({"title": result["title"],
                                        "filename": result["filename"],
                                        "path": result["path"]})
                        download_progress[task_id]["results"] = results

                    try:
                        fsize = os.path.getsize(result["path"])
                        add_entry(result["title"], result["filename"], fsize, output_folder)
                    except Exception:
                        pass
                else:
                    _set_task_status(task_id, status="error",
                                     error=result.get("error", "Error desconocido"), done=True)
                    return

            _set_task_status(task_id, status="completed", done=True, message="Completado")
        except Exception as e:
            _set_task_status(task_id, status="error", error=str(e), done=True)

    t = threading.Thread(target=worker, daemon=True)
    t.start()

    return jsonify({"success": True, "task_id": task_id})


@app.route("/api/progress/<task_id>")
def progress(task_id):
    with download_lock:
        p = download_progress.get(task_id, {})
        return jsonify({
            "status": p.get("status", "unknown"),
            "current": p.get("current", 0),
            "total": p.get("total", 0),
            "message": p.get("message", ""),
            "percent": p.get("percent", 0.0),
            "speed": p.get("speed", 0),
            "eta": p.get("eta", 0),
            "done": p.get("done", False),
            "error": p.get("error"),
            "results": p.get("results", [])
        })


@app.route("/api/history")
def history_endpoint():
    hist = get_history()
    for h in hist:
        h["size_readable"] = format_size(h.get("size", 0))
    return jsonify({"history": hist})


@app.route("/api/update/check")
def check_update():
    try:
        req = urllib.request.Request(
            UPDATE_CHECK_URL,
            headers={"Accept": "application/vnd.github.v3+json", "User-Agent": "YouTubeDownloader"}
        )
        resp = urllib.request.urlopen(req, timeout=10)
        data = json.loads(resp.read().decode())
        tag = data.get("tag_name", "")
        if not tag:
            return jsonify({"update_available": False})

        installed_version = get_ytdlp_version()

        asset_url = None
        for asset in data.get("assets", []):
            if asset.get("name") == "yt-dlp.exe":
                asset_url = asset.get("browser_download_url")
                break

        return jsonify({
            "update_available": bool(installed_version) and tag != installed_version,
            "latest_version": tag,
            "current_version": installed_version or "Descargando...",
            "download_url": asset_url,
            "changelog": data.get("body", "")[:500]
        })
    except Exception:
        return jsonify({"update_available": False})


@app.route("/api/update/apply", methods=["POST"])
def apply_update():
    data = request.json or {}
    download_url = data.get("download_url", "")
    if not download_url:
        return jsonify({"error": "URL requerida"}), 400

    try:
        engine = Path(sys.executable).parent / "engine" if getattr(sys, 'frozen', False) else Path(__file__).parent / "engine"
        engine.mkdir(exist_ok=True)

        new_path = engine / "yt-dlp.exe"
        tmp_path = engine / "yt-dlp_new.exe"

        urllib.request.urlretrieve(download_url, str(tmp_path))

        new_version = subprocess.run(
            [str(tmp_path), "--version"], capture_output=True, text=True, timeout=10
        ).stdout.strip()

        if new_path.exists():
            new_path.unlink()
        tmp_path.rename(new_path)

        return jsonify({
            "success": True,
            "new_version": new_version,
            "message": f"yt-dlp actualizado a {new_version}"
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/downloads/<path:filename>")
def serve_file(filename):
    folder = get_download_folder()
    if not is_safe_path(folder, filename):
        return jsonify({"error": "Ruta no permitida"}), 403
    file_path = os.path.join(folder, filename)
    if os.path.isfile(file_path):
        return send_file(file_path, as_attachment=True)
    return jsonify({"error": "Archivo no encontrado"}), 404


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

HOST = "127.0.0.1"
PORT = 5000


def _run_flask():
    app.run(host=HOST, port=PORT, debug=False, use_reloader=False)


class Api:
    def pick_folder(self):
        import webview
        window = webview.windows[0] if webview.windows else None
        if not window:
            return None
        result = window.create_file_dialog(
            dialog_type=webview.FOLDER_DIALOG,
            directory=get_download_folder(),
        )
        if result and len(result) > 0:
            folder = result[0]
            set_download_folder(folder)
            return folder
        return None


if __name__ == "__main__":
    def _bg_init():
        try:
            ensure_ytdlp_binary()
        except Exception:
            pass
        try:
            update_ytdlp()
        except Exception:
            pass

    threading.Thread(target=_bg_init, daemon=True).start()

    if getattr(sys, 'frozen', False):
        import webview

        api = Api()

        threading.Thread(target=_run_flask, daemon=True).start()

        window = webview.create_window(
            "YouTube Downloader",
            f"http://{HOST}:{PORT}",
            width=680,
            height=780,
            min_size=(500, 500),
            js_api=api,
        )
        webview.start()
        os._exit(0)
    else:
        _run_flask()
