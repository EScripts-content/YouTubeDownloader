# YouTube Downloader

Aplicacion web profesional para descargar videos de YouTube usando Flask, HTML, JavaScript y la API oficial de Python de **yt-dlp**.

## Caracteristicas

- **Doble click para iniciar**: ejecuta `Start.bat` (o `Start.vbs`) para abrir la app sin ventana de consola.
- **Actualizacion automatica de yt-dlp** al iniciar.
- **Informacion real del video**: miniatura, titulo, canal, duracion, fecha, formatos disponibles obtenidos directamente desde la API de yt-dlp (sin parsear texto de consola).
- **Formatos reales**: solo se muestran las resoluciones y codecs que realmente existen para cada video.
- **Tres modos de descarga**:
  - Video + Audio
  - Solo Video
  - Solo Audio (MP3 / M4A, con conversion via FFmpeg si esta disponible)
- **Barra de progreso real**: porcentaje, velocidad, ETA, obtenidos desde `progress_hooks` de yt-dlp.
- **Selector de carpeta de descarga** nativo de Windows (guarda la ultima carpeta usada).
- **Historial de descargas**: ultimas 10 descargas, accesible desde un boton discreto.
- **Descargas multiples**: pega varias URLs (una por linea) y se descargan en secuencia.
- **Interfaz minimalista y moderna**, inspirada en Windows 11 / Material Design.
- **Manejo robusto de errores**: sin tracebacks expuestos al usuario.
- **Organizacion modular del codigo**.
- **Compatible con PyInstaller** para convertir en `.exe`.

## Requisitos

- Python 3.10+
- pip
- Windows (la app esta optimizada para Windows, aunque Flask puede correr en cualquier SO)

## Instalacion

1. Abre una terminal (CMD o PowerShell) en la carpeta del proyecto.
2. Instala las dependencias:

```bash
pip install -r requirements.txt
```

## Uso

### Metodo recomendado (doble click)

Ejecuta `Start.bat` con doble click. Esto:
- Inicia Flask en segundo plano sin consola.
- Abre automaticamente el navegador.
- Si el servidor ya esta corriendo, solo abre la pagina.

### Metodo manual

```bash
python app.py
```

Luego abre `http://localhost:5000` en tu navegador.

## Estructura del proyecto

```
youtube-downloader/
├── app.py              # Backend Flask (rutas, progreso, hilos)
├── config.py           # Configuracion (carpeta de descarga, first-run)
├── history.py            # Historial JSON (ultimas 10 descargas)
├── utils.py              # Utilidades generales (FFmpeg check, formateo de bytes, seguridad de rutas)
├── ytdlp_utils.py        # Logica de yt-dlp usando la API oficial de Python (sin subprocess excepto -U)
├── requirements.txt      # Dependencias
├── Start.bat             # Launcher de doble click (invoca Start.vbs)
├── Start.vbs             # Script VBS que inicia el servidor sin consola y abre el navegador
├── templates/
│   └── index.html        # Frontend principal
├── static/
│   ├── css/
│   │   └── style.css     # Estilos modernos
│   └── js/
│       └── app.js        # Logica del frontend (polling, UI dinamica)
└── downloads/            # Carpeta de descargas (por defecto)
```

## Notas tecnicas

- **No se usa `subprocess`** para descargar ni analizar videos. Toda la interaccion con yt-dlp se hace via `import yt_dlp` y `YoutubeDL`.
- La unica excepcion permitida es `yt-dlp -U` (actualizacion automatica) que se ejecuta via `subprocess` en segundo plano al arrancar la app.
- El progreso se transmite al frontend usando **polling** (peticiones periodicas a `/api/progress/<task_id>`), lo cual es robusto y no requiere dependencias adicionales como WebSockets.
- FFmpeg es opcional: si esta en el PATH, se usa para convertir audio a MP3/M4A y para mergear video+audio. Si no esta, el backend se adapta automaticamente.

## Compatibilidad con PyInstaller

Para empaquetar como un unico ejecutable `.exe`:

1. Instala PyInstaller:
```bash
pip install pyinstaller
```

2. Empaqueta:
```bash
pyinstaller --onefile --add-data "templates;templates" --add-data "static;static" app.py
```

Nota: ajusta las rutas de `templates` y `static` segun la documentacion de PyInstaller para tu version.

## Licencia

Uso personal. No distribuir con fines comerciales.
