"""Guardar, listar y borrar voces."""
import json
import shutil
import subprocess
from datetime import datetime, timezone
from uuid import UUID, uuid4

import soundfile as sf
from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from .config import DATOS, MAX_BYTES
from .modelo import olvidar_voz

router = APIRouter()


def leer_voz(voz_id: UUID) -> dict:
    ruta = DATOS / str(voz_id) / "voz.json"
    if not ruta.exists():
        raise HTTPException(404, "Esa voz no existe")
    return json.loads(ruta.read_text("utf-8"))


@router.get("/voces")
def listar():
    return [json.loads(p.read_text("utf-8")) for p in sorted(DATOS.glob("*/voz.json"))]


@router.post("/voces", status_code=201)
def crear_voz(
    archivo: UploadFile = File(...),
    nombre: str = Form(..., min_length=1, max_length=80),
    ref_text: str = Form(..., min_length=5, max_length=1000),
    inicio: float = Form(0, ge=0),
    duracion: float = Form(15, ge=3, le=30),
):
    if archivo.size and archivo.size > MAX_BYTES:
        raise HTTPException(413, "El archivo supera 200 MB")

    voz_id = str(uuid4())
    carpeta = DATOS / voz_id
    carpeta.mkdir(parents=True)
    original, wav = carpeta / "original", carpeta / "referencia.wav"
    try:
        with original.open("wb") as f:
            shutil.copyfileobj(archivo.file, f)
        r = subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-protocol_whitelist", "file",
             "-ss", str(inicio), "-t", str(duracion), "-i", str(original),
             "-vn", "-ac", "1", "-ar", "24000", str(wav)],
            capture_output=True, timeout=120,
        )
        if r.returncode or not wav.exists() or sf.info(str(wav)).duration < 3:
            raise HTTPException(400, "No pude sacar al menos 3 segundos de audio de ese archivo")
        voz = {
            "id": voz_id, "nombre": nombre, "ref_text": ref_text,
            "fecha": datetime.now(timezone.utc).isoformat(),
        }
        (carpeta / "voz.json").write_text(json.dumps(voz, ensure_ascii=False), "utf-8")
        return voz
    except BaseException:
        shutil.rmtree(carpeta, ignore_errors=True)
        raise
    finally:
        original.unlink(missing_ok=True)


@router.delete("/voces/{voz_id}", status_code=204)
def borrar_voz(voz_id: UUID):
    leer_voz(voz_id)
    shutil.rmtree(DATOS / str(voz_id))
    olvidar_voz(str(voz_id))
