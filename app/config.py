"""Configuración, toda por variables de entorno."""
import os
from pathlib import Path

RAIZ = Path(__file__).parent.parent
DATOS = Path(os.getenv("DATOS", RAIZ / "datos"))
MODELO = os.getenv("MODELO", "Qwen/Qwen3-TTS-12Hz-1.7B-Base")
WHISPER = os.getenv("WHISPER", "openai/whisper-large-v3-turbo")
DISPOSITIVO = os.getenv("DISPOSITIVO")  # cuda:0, mps o cpu; vacío = detectar
MODO_PRUEBA = os.getenv("MODO_PRUEBA") == "1"  # genera un tono, sin cargar el modelo
MAX_BYTES = 200 * 1024 * 1024
# en Mac, lo que Metal no soporte se calcula en CPU; debe ir antes de importar torch
os.environ.setdefault("PYTORCH_ENABLE_MPS_FALLBACK", "1")
