"""Escribir lo que se dice en un fragmento, con Whisper."""
import threading
from pathlib import Path

from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from . import modelo
from .analisis import leer_audio
from .config import MAX_BYTES, MODO_PRUEBA, WHISPER

router = APIRouter()
SR = 16000
ARCHIVOS = ["*.json", "*.txt", "model.safetensors"]  # el repositorio trae el mismo modelo en otros formatos
_carga = threading.Lock()
_whisper = None
_total = 0  # bytes por descargar; 0 si no hay descarga en curso


def _descargar():
    global _total
    from fnmatch import fnmatch

    from huggingface_hub import HfApi, snapshot_download

    if Path(WHISPER).is_dir():
        return
    archivos = HfApi().model_info(WHISPER, files_metadata=True).siblings
    total = sum(a.size or 0 for a in archivos if any(fnmatch(a.rfilename, p) for p in ARCHIVOS))
    if modelo.en_disco(WHISPER) < total * 0.999:
        _total = total
        try:
            snapshot_download(WHISPER, allow_patterns=ARCHIVOS)
        finally:
            _total = 0


def _cargar():
    """Llamar con el candado del modelo tomado: usa la GPU."""
    global _whisper
    import torch
    from transformers import WhisperForConditionalGeneration, WhisperProcessor

    disp = modelo.hardware()["dispositivo"]
    # 2 bytes por valor: junto al modelo de voz, con 4 no cabría en la memoria de Docker
    tipo = torch.bfloat16 if disp == "cpu" else torch.float16
    red = WhisperForConditionalGeneration.from_pretrained(WHISPER, dtype=tipo).to(disp)
    _whisper = red, WhisperProcessor.from_pretrained(WHISPER)


@router.get("/transcribir")
def ver_descarga():
    total = _total
    return {"progreso": min(99, modelo.en_disco(WHISPER) * 100 // total) if total else None}


@router.post("/transcribir")
def transcribir(
    archivo: UploadFile = File(...),
    inicio: float = Form(0, ge=0),
    duracion: float = Form(15, ge=3, le=30),
):
    if archivo.size and archivo.size > MAX_BYTES:
        raise HTTPException(413, "El archivo supera 200 MB")
    onda = leer_audio(archivo, inicio, duracion, SR)
    if MODO_PRUEBA:
        return {"texto": "Texto de prueba, sin transcribir"}
    with _carga:
        if _whisper is None:
            _descargar()
            with modelo.candado:
                _cargar()
    red, procesador = _whisper
    with modelo.candado:
        datos = procesador(onda, sampling_rate=SR, return_tensors="pt").input_features
        salida = red.generate(datos.to(red.device, red.dtype), language="es", task="transcribe")
    return {"texto": procesador.batch_decode(salida, skip_special_tokens=True)[0].strip()}
