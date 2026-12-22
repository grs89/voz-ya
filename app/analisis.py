"""Detectar en qué momentos se habla y cuántas voces distintas hay."""
import shutil
import subprocess
import tempfile
from pathlib import Path

import numpy as np
from fastapi import APIRouter, File, HTTPException, UploadFile

from . import modelo
from .config import MAX_BYTES

router = APIRouter()
SR = 24000
MAX_SEGUNDOS = 20 * 60
# distancia entre voces; medida con una voz real (0,033 consigo misma) y tres sintéticas (0,05 a 0,11 entre ellas)
UMBRAL = 0.045


def agrupar(huellas: list) -> list[int]:
    """Número de voz de cada huella, desde 1 y por orden de aparición."""
    if len(huellas) < 2:
        return [1] * len(huellas)
    from sklearn.cluster import AgglomerativeClustering

    grupos = AgglomerativeClustering(
        n_clusters=None, distance_threshold=UMBRAL, metric="cosine", linkage="average"
    ).fit_predict(np.array(huellas))
    orden = {}
    return [orden.setdefault(g, len(orden) + 1) for g in grupos]


def unir(tramos: list[dict]) -> list[dict]:
    """Junta tramos seguidos de la misma voz separados por una pausa corta."""
    unidos = []
    for t in tramos:
        if unidos and unidos[-1]["voz"] == t["voz"] and t["inicio"] - unidos[-1]["fin"] < 0.5:
            unidos[-1]["fin"] = t["fin"]
        else:
            unidos.append(dict(t))
    return unidos


def leer_audio(archivo: UploadFile, inicio: float = 0, duracion: float = MAX_SEGUNDOS, sr: int = SR) -> np.ndarray:
    with tempfile.TemporaryDirectory() as carpeta:
        original = Path(carpeta) / "original"
        with original.open("wb") as f:
            shutil.copyfileobj(archivo.file, f)
        r = subprocess.run(
            ["ffmpeg", "-v", "error", "-protocol_whitelist", "file,pipe", "-ss", str(inicio), "-t", str(duracion), "-i", str(original),
             "-vn", "-ac", "1", "-ar", str(sr), "-f", "f32le", "pipe:1"],
            capture_output=True, timeout=120,
        )
    if r.returncode or not r.stdout:
        raise HTTPException(400, "No pude leer el audio de ese archivo")
    return np.frombuffer(r.stdout, dtype=np.float32).copy()


@router.post("/analizar")
def analizar(archivo: UploadFile = File(...)):
    if archivo.size and archivo.size > MAX_BYTES:
        raise HTTPException(413, "El archivo supera 200 MB")
    import torch
    from silero_vad import get_speech_timestamps, load_silero_vad
    from torchaudio.functional import resample

    onda = leer_audio(archivo)
    habla = get_speech_timestamps(
        resample(torch.from_numpy(onda), SR, 16000), load_silero_vad(onnx=True), return_seconds=True
    )
    # ventanas de unos 2,5 s: dentro de un tramo puede cambiar quien habla
    tramos = []
    for h in habla:
        n = max(1, round((h["end"] - h["start"]) / 2.5))
        cortes = np.linspace(h["start"], h["end"], n + 1).round(2).tolist()
        tramos += [{"inicio": a, "fin": b, "voz": 0} for a, b in zip(cortes, cortes[1:])]

    # menos de 1 s no basta para reconocer una voz: queda como 0
    largos = [t for t in tramos if t["fin"] - t["inicio"] >= 1]
    huellas = modelo.huellas([onda[int(t["inicio"] * SR):int(t["fin"] * SR)] for t in largos])
    if huellas is not None:
        for t, voz in zip(largos, agrupar(huellas)):
            t["voz"] = voz
    return {
        "tramos": unir(tramos),
        "distingue": huellas is not None,
        "recortado": len(onda) >= MAX_SEGUNDOS * SR,
    }
