"""Servicio web de texto a voz con voces autorizadas (Qwen3-TTS)."""
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse

from . import analisis, audios, modelo, transcripcion, voces, youtube
from .config import MODELO, MODO_PRUEBA, RAIZ

app = FastAPI(title="Voces")
app.include_router(voces.router)
app.include_router(youtube.router)
app.include_router(audios.router)
app.include_router(analisis.router)
app.include_router(transcripcion.router)


@app.get("/")
def inicio():
    # no-cache: el navegador pregunta siempre si hay una versión nueva
    return FileResponse(RAIZ / "web" / "index.html", headers={"Cache-Control": "no-cache"})


@app.get("/hardware")
def ver_hardware():
    estado = modelo.estado()
    extra = modelo.progreso() if estado in ("cargando", "generando") else {}
    # solo el nombre: MODELO puede ser una ruta del equipo
    return {**modelo.hardware(), "modelo": estado, "nombre_modelo": Path(MODELO).name, **extra}


@app.post("/modelo", status_code=204)
def pedir_modelo():
    if not MODO_PRUEBA:
        with modelo.candado:
            modelo.cargar_modelo()
