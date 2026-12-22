"""Traer el audio de un video de YouTube."""
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from starlette.background import BackgroundTask

from .config import MAX_BYTES

router = APIRouter()
LIMITE = 180  # segundos
_avance = {}  # porcentaje de cada descarga en curso

ENLACE = re.compile(
    r"(?:https?://)?(?:www\.|m\.)?"
    r"(?:youtube\.com/(?:watch\?(?:[^#\s]*&)?v=|shorts/|live/|embed/)|youtu\.be/)"
    r"([\w-]{11})(?:[?&#/]\S*)?",
    re.ASCII,
)


class Enlace(BaseModel):
    url: str = Field(max_length=300)
    tarea: str = Field("", pattern=r"^\d{0,20}$")  # la elige la página para consultar el avance


@router.get("/youtube/{tarea}")
def ver_avance(tarea: str):
    return {"progreso": _avance.get(tarea)}


@router.post("/youtube")
def bajar_youtube(e: Enlace):
    m = ENLACE.fullmatch(e.url.strip())
    if not m:
        raise HTTPException(400, "Ese no es un enlace a un video de YouTube")
    carpeta = Path(tempfile.mkdtemp())
    try:
        # solo pasa el id validado, nunca la URL recibida: evita pedir otros sitios
        fin, salida = time.monotonic() + LIMITE, ""
        with subprocess.Popen(
            [sys.executable, "-m", "yt_dlp", "--ignore-config", "--no-playlist", "--quiet", "--progress", "--newline",
             "--progress-template",
             "download:avance %(progress.downloaded_bytes)s %(progress.total_bytes,progress.total_bytes_estimate)s",
             "--js-runtimes", f"deno:{Path(sys.executable).parent / 'deno'}",
             "--match-filters", "!is_live", "--max-filesize", str(MAX_BYTES),
             "-f", "bestaudio[ext=m4a]/bestaudio", "-o", str(carpeta / "audio.%(ext)s"),
             "--", f"https://www.youtube.com/watch?v={m[1]}"],
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace",
        ) as r:
            reloj = threading.Timer(LIMITE, r.kill)
            reloj.start()
            try:
                for linea in r.stdout:
                    if a := re.match(r"avance (\d+) (\d+)", linea):
                        _avance[e.tarea] = min(99, int(a[1]) * 100 // max(1, int(a[2])))
                    else:
                        salida = (salida + linea)[-500:]
            finally:
                reloj.cancel()
        if time.monotonic() >= fin:
            raise HTTPException(504, "La descarga tardó demasiado")
        archivo = next(carpeta.glob("audio.*"), None)
        if r.returncode or not archivo:
            print("yt-dlp:", salida, file=sys.stderr)
            raise HTTPException(502, "No pude descargar ese video. Revisa que sea público y pese menos de 200 MB")
        return FileResponse(archivo, background=BackgroundTask(shutil.rmtree, carpeta, True))
    except BaseException:
        shutil.rmtree(carpeta, ignore_errors=True)
        raise
    finally:
        _avance.pop(e.tarea, None)
