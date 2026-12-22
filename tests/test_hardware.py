"""Ejecutar: python -m tests.test_hardware (no necesita GPU ni torch)."""
import sys
from types import SimpleNamespace as NS

from app import modelo


def detectar(cuda, mps, forzado=None):
    sys.modules["torch"] = NS(
        cuda=NS(is_available=lambda: cuda, get_device_name=lambda d: "RTX"),
        backends=NS(mps=NS(is_available=lambda: mps, get_name=lambda: "Apple M4")),
    )
    modelo.MODO_PRUEBA, modelo.DISPOSITIVO = False, forzado
    modelo.hardware.cache_clear()
    return modelo.hardware()


assert detectar(True, False) == {"dispositivo": "cuda:0", "nombre": "RTX"}
assert detectar(False, True) == {"dispositivo": "mps", "nombre": "Apple M4 (GPU de Mac)"}
assert detectar(False, False)["dispositivo"] == "cpu"
assert detectar(True, True, "cpu")["dispositivo"] == "cpu"
assert detectar(True, False, "cuda:1")["dispositivo"] == "cuda:1"
print("ok")
