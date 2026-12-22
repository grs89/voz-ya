"""Ejecutar: python -m tests.test_transcripcion (necesita ffmpeg; no carga Whisper)."""
import io

import numpy as np
import soundfile as sf
from fastapi import UploadFile

from app.analisis import leer_audio
from app.transcripcion import SR

# 10 s: silencio hasta el segundo 4 y tono después
onda = np.zeros(10 * 24000, dtype=np.float32)
onda[4 * 24000:] = 0.5 * np.sin(2 * np.pi * 440 * np.arange(6 * 24000) / 24000)
wav = io.BytesIO()
sf.write(wav, onda, 24000, format="WAV")
wav.seek(0)

trozo = leer_audio(UploadFile(wav), 1, 5, SR)
assert abs(len(trozo) - 5 * SR) < 100, len(trozo)
assert abs(trozo[:int(2.9 * SR)]).max() < 0.01 and abs(trozo[int(3.1 * SR):]).max() > 0.4
print("ok")
