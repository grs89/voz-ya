"""Generar audio y convertirlo a MP3."""
import io
from uuid import UUID

import soundfile as sf
from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field

from .config import MAX_BYTES
from .modelo import generar
from .voces import leer_voz

router = APIRouter()


class Pedido(BaseModel):
    voz_id: UUID
    texto: str = Field(min_length=1, max_length=1000)


@router.post("/audios")
def crear_audio(p: Pedido):
    voz = leer_voz(p.voz_id)
    onda, sr = generar(voz["id"], voz["ref_text"], p.texto)
    salida = io.BytesIO()
    sf.write(salida, onda, sr, format="WAV")
    return Response(salida.getvalue(), media_type="audio/wav")


@router.post("/mp3")
def convertir_mp3(archivo: UploadFile = File(...)):
    if archivo.size and archivo.size > MAX_BYTES:
        raise HTTPException(413, "El archivo supera 200 MB")
    try:
        with sf.SoundFile(archivo.file) as f:
            if f.format != "WAV":
                raise HTTPException(400, "Solo se convierten archivos WAV")
            onda, sr = f.read(dtype="float32"), f.samplerate
        salida = io.BytesIO()
        sf.write(salida, onda, sr, format="MP3")
    except sf.LibsndfileError:
        raise HTTPException(400, "No pude convertir ese audio a MP3")
    return Response(salida.getvalue(), media_type="audio/mpeg")
