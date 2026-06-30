# YouTube Downloader

Portable .exe para descargar videos de YouTube. Sin necesidad de Python, sin browser, sin CMD visible.

## Caracteristicas

- **Portable** — un solo .exe, corre desde USB en cualquier PC sin instalar nada
- **Ventana nativa** — usa pywebview (Edge WebView2), no abre navegador
- **Multi-URL con tabs** — pega hasta 7 links, selecciona formato individual por cada uno
- **Auto-update** — descarga y actualiza yt-dlp desde el repo oficial de GitHub
- **Tres modos** — Video+Audio, Solo Video, Solo Audio (MP3/M4A)
- **Barra de progreso real** — porcentaje, velocidad, ETA via yt-dlp progress_hooks
- **Folder picker nativo** — dialogo moderno de Windows via pywebview
- **Historial** — ultimas descargas accesibles desde un boton
- **Dark theme** — interfaz oscura minimalista

## Arquitectura

```
YouTubeDownloader/
├── YouTubeDownloader.exe    ← portable, doble click para iniciar
├── engine/
│   └── yt-dlp.exe           ← auto-descargado en primer inicio
├── app.py                   ← Flask + pywebview
├── ytdlp_utils.py           ← logica yt-dlp (API Python + engine local)
├── config.py                ← configuracion persistente
├── history.py               ← historial de descargas
├── utils.py                 ← utilidades generales
├── templates/
│   └── index.html           ← frontend
├── static/
│   ├── css/style.css        ← dark theme
│   └── js/app.js            ← frontend logic
├── YouTubeDownloader.spec   ← configuracion PyInstaller
└── requirements.txt
```

## Desarrollo

### Desde fuente (Python)

```bash
pip install -r requirements.txt
python app.py
```

Abre `http://localhost:5000` en tu navegador.

### Compilar .exe

```bash
pip install pyinstaller pywebview
pyinstaller --noconfirm YouTubeDownloader.spec
```

El .exe queda en `dist/YouTubeDownloader.exe`.

## Como funciona el update

1. Al iniciar, descarga `yt-dlp.exe` a `engine/` si no existe
2. Consulta `api.github.com/repos/yt-dlp/yt-dlp/releases/latest`
3. Footer muestra "Updated" (verde) o "Update vX.X.X" (amarillo)
4. Click en update → modal → descarga y reemplaza `engine/yt-dlp.exe`

## Dependencias

- **Flask** — backend web
- **yt-dlp** — descarga de videos (API Python bundeada + CLI para update)
- **pywebview** — ventana nativa (Edge WebView2 en Windows 10/11)
- **PyInstaller** — empaquetado como .exe

## Licencia

Uso personal. No distribuir con fines comerciales.

---

## Donar

Si te fue util, puedes invitarme un cafe:
👉 [paypal.me/ESpayments](https://paypal.me/ESpayments)
