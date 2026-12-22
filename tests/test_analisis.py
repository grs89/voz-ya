"""Ejecutar: python -m tests.test_analisis (no necesita GPU ni modelo)."""
from app.analisis import agrupar, unir

A, B = [1.0, 0.0, 0.1], [0.0, 1.0, 0.1]
assert agrupar([]) == []
assert agrupar([A]) == [1]
assert agrupar([B, A, [0.0, 1.0, 0.12], A]) == [1, 2, 1, 2]


def t(a, b, voz):
    return {"inicio": a, "fin": b, "voz": voz}


assert unir([t(0, 2, 1), t(2, 4, 1), t(4.2, 5, 1), t(5, 7, 2), t(9, 10, 2)]) == [t(0, 5, 1), t(5, 7, 2), t(9, 10, 2)]
assert unir([]) == []
print("ok")
