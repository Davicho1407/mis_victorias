"""Presentación de mensajes previamente preparados por los controladores."""

from typing import Literal

import flet as ft

from ui.tema import Colores


def crear_aviso(texto: str, tipo: Literal["exito", "error", "advertencia"], *, selectable: bool | None = None) -> ft.Text:
    """Crea texto no modal; el llamador determina el contenido y su categoría."""
    colores = {
        "exito": Colores.EXITO,
        "error": Colores.ERROR,
        "advertencia": Colores.ADVERTENCIA,
    }
    if tipo not in colores:
        raise ValueError("Tipo de aviso no reconocido")
    return ft.Text(texto, color=colores[tipo], selectable=selectable)
