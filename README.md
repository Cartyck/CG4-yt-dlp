# CG4-yt-dlp
Extensión para navegadores Chromium y servidor local para Windows que descarga vídeo, audio y subtítulos con [yt-dlp](https://github.com/yt-dlp/yt-dlp). [English below](#english).

![Botón en YouTube](images/1.png)
![Panel de descarga](images/2.png)

![Cola de descargas](images/3.png)
![Opciones](images/4.png)

## Funciones
- Botón junto al canal en YouTube y ventana propia de la extensión.
- Vídeo (MP4, MKV, WebM), audio (MP3, M4A, Opus, WAV) y subtítulos (SRT, VTT, ASS).
- Varias pistas de voz y subtítulos dentro del vídeo, cuando el vídeo las ofrece.
- Recorte por inicio y fin, cola con cancelación y de 1 a 5 descargas a la vez.
- Interfaz en español e inglés.
- El servidor se enciende con el navegador y se apaga cuando no queda ninguno abierto.

## Instalación (Windows 10/11 x64)
1. Descarga `descargador-completo.zip` desde **Releases** y extráelo entero.
2. Cierra el navegador y ejecuta `INSTALAR.bat` (sin administrador).
3. Abre la página de extensiones (`chrome://extensions`, `edge://extensions`, `opera://extensions`, `brave://extensions` o `vivaldi://extensions`).
4. Activa el modo de desarrollador, pulsa **Cargar descomprimida** y pega la ruta copiada.

`GUIA.html` muestra los pasos. El paquete incluye Python, Node.js, yt-dlp y ffmpeg.

## Desinstalar
Quita la extensión, cierra el navegador y borra `%LOCALAPPDATA%\DescargadorYtdl`.

## Seguridad y uso
El servidor solo escucha en `127.0.0.1` y rechaza peticiones de páginas web. Descarga solo contenido propio o con permiso, y respeta las condiciones de cada sitio.

Si algo falla, mira `%LOCALAPPDATA%\DescargadorYtdl\servidor\server.log`.

## Componentes de terceros
yt-dlp, FFmpeg (compilación GPL), Python y Node.js conservan sus propias licencias.

---

## English
A Chromium extension plus a local Windows server to download video, audio and subtitles with yt-dlp. The interface is available in English and Spanish.

1. Download `descargador-completo.zip` from **Releases** and extract all of it.
2. Close your browser and run `INSTALAR.bat` (no administrator rights).
3. Open your extensions page, enable developer mode, click **Load unpacked** and paste the copied path.

Open `GUIA.html` for a step-by-step guide. Only download content you own or have permission to download

