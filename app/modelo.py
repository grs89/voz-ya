"""Detección de hardware, carga de Qwen3-TTS y generación de voz."""
import threading
from functools import lru_cache
from pathlib import Path

import numpy as np

from .config import DATOS, DISPOSITIVO, MODELO, MODO_PRUEBA

candado = threading.Lock()  # una sola generación a la vez en la GPU
_modelo = None
_cargando = False
_prompts = {}
_etapa = "preparando"  # preparando, descargando o cargando
_total = 0  # bytes que se esperan al terminar la etapa
_pasos = _pasos_previstos = 0  # avance de la generación en curso


@lru_cache
def hardware() -> dict:
    if MODO_PRUEBA:
        return {"dispositivo": "prueba", "nombre": "Modo de prueba, sin modelo"}
    import torch

    disp = DISPOSITIVO or (
        "cuda:0" if torch.cuda.is_available()
        else "mps" if torch.backends.mps.is_available()
        else "cpu"
    )
    if disp.startswith("cuda"):
        nombre = torch.cuda.get_device_name(disp)
    elif disp == "mps":
        nombre = f"{torch.backends.mps.get_name()} (GPU de Mac)"
    else:
        nombre = "CPU, sin GPU: será lento"
    return {"dispositivo": disp, "nombre": nombre}


def en_disco(repo: str) -> int:
    """Bytes del modelo ya guardados, incluida una descarga a medias."""
    from huggingface_hub import constants
    from huggingface_hub.file_download import repo_folder_name

    carpeta = Path(repo)
    if not carpeta.is_dir():
        carpeta = Path(constants.HF_HUB_CACHE) / repo_folder_name(repo_id=repo, repo_type="model") / "blobs"
    total = 0
    for p in carpeta.rglob("*"):
        try:
            total += p.stat().st_size
        except FileNotFoundError:  # la descarga renombra archivos al terminarlos
            pass
    return total


def _descargar():
    global _etapa, _total
    from huggingface_hub import HfApi, snapshot_download

    if Path(MODELO).is_dir():
        return
    archivos = HfApi().model_info(MODELO, files_metadata=True).siblings
    _total = sum(a.size or 0 for a in archivos)
    if en_disco(MODELO) < _total * 0.999:
        _etapa = "descargando"
        snapshot_download(MODELO)


def _contar_paso(*_):
    global _pasos
    _pasos += 1


def progreso() -> dict:
    """Etapa y porcentaje de la carga o la generación; None si no se puede medir."""
    if _modelo is not None:
        return {"etapa": "generando", "progreso": min(95, int(_pasos * 100 / max(1, _pasos_previstos)))}
    etapa, total, hecho = _etapa, _total, None
    if etapa == "descargando":
        hecho = en_disco(MODELO)
    elif etapa == "cargando":
        import torch

        disp = hardware()["dispositivo"]
        if disp.startswith("cuda"):
            hecho = torch.cuda.memory_allocated(disp)
        elif disp == "mps":
            hecho = torch.mps.current_allocated_memory()
    return {"etapa": etapa, "progreso": None if hecho is None or not total else min(99, hecho * 100 // total)}


def cargar_modelo():
    """Llamar siempre con el candado tomado."""
    global _cargando
    if _modelo is None:
        _cargando = True
        try:
            _cargar()
        finally:
            _cargando = False


def _cargar():
    global _modelo, _etapa, _total
    _etapa = "preparando"
    _descargar()
    _etapa = "preparando"
    import torch
    from qwen_tts import Qwen3TTSModel

    disp = hardware()["dispositivo"]
    # en disco ocupa 2 bytes por valor; en Mac se carga con 4
    _total = en_disco(MODELO) * (1 if disp.startswith("cuda") else 2)
    _etapa = "cargando"
    _modelo = Qwen3TTSModel.from_pretrained(
        MODELO,
        device_map=disp,
        dtype=torch.bfloat16 if disp.startswith("cuda") else torch.float32,
        attn_implementation="sdpa",
    )
    _modelo.model.talker.register_forward_hook(_contar_paso)


def generar(voz_id: str, ref_text: str, texto: str):
    global _pasos, _pasos_previstos
    if MODO_PRUEBA:
        t = np.arange(24000) / 24000
        return 0.2 * np.sin(2 * np.pi * 440 * t), 24000
    with candado:
        # estimación medida con frases de 18 a 214 letras; solo sirve para la barra
        _pasos, _pasos_previstos = 0, 10 + 0.72 * len(texto)
        cargar_modelo()
        if voz_id not in _prompts:
            _prompts[voz_id] = _modelo.create_voice_clone_prompt(
                ref_audio=str(DATOS / voz_id / "referencia.wav"), ref_text=ref_text
            )
        wavs, sr = _modelo.generate_voice_clone(
            text=texto, language="Spanish", voice_clone_prompt=_prompts[voz_id],
            # a veces el modelo no para solo; 12,5 pasos = 1 s, esto da ~4 veces lo que dura leer el texto
            max_new_tokens=60 + 3 * len(texto),
        )
        return wavs[0], sr


def huellas(ondas: list) -> list | None:
    """Un vector por onda (24 kHz) que se parece entre audios de la misma persona; None sin modelo."""
    with candado:
        if _modelo is None or getattr(_modelo.model, "speaker_encoder", None) is None:
            return None
        return [_modelo.model.extract_speaker_embedding(o, 24000).float().cpu().numpy() for o in ondas]


def olvidar_voz(voz_id: str):
    _prompts.pop(voz_id, None)


def estado() -> str:
    ocupado = candado.locked()
    if _modelo is None:
        return "cargando" if _cargando else "sin cargar"  # Whisper también toma el candado
    return "generando" if ocupado else "listo"
