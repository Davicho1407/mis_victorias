"""Consultas a la vez en lugar de una detrás de otra.

Cada consulta a Supabase tarda lo que tarda la red (100–300 ms con datos
móviles). Si una pantalla necesita 7, en fila son 1–2 s; a la vez, lo que tarda
la más lenta. Las consultas son independientes y el cliente HTTP admite varios
hilos.
"""
from concurrent.futures import ThreadPoolExecutor

_HILOS = ThreadPoolExecutor(max_workers=8, thread_name_prefix="consultas")


class Resultado:
    """Valor o error de una consulta. ``valor()`` relanza el error si lo hubo."""

    __slots__ = ("_valor", "error")

    def __init__(self, valor=None, error=None):
        self._valor, self.error = valor, error

    def valor(self):
        if self.error is not None:
            raise self.error
        return self._valor


def _ejecutar(funcion):
    try:
        return Resultado(valor=funcion())
    except Exception as error:  # se entrega al que lo pida, no se pierde
        return Resultado(error=error)


def en_paralelo(**consultas):
    """``en_paralelo(a=lambda: ..., b=lambda: ...)`` → ``{"a": Resultado, "b": Resultado}``."""
    if len(consultas) <= 1:
        return {nombre: _ejecutar(f) for nombre, f in consultas.items()}
    futuros = {nombre: _HILOS.submit(_ejecutar, f) for nombre, f in consultas.items()}
    return {nombre: futuro.result() for nombre, futuro in futuros.items()}
