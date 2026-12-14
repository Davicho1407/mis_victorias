"""Presentación de estados vacíos decididos por las vistas."""

import flet as ft

from ui.tema import Colores


def crear_estado_vacio(texto: str, *, color: str = Colores.TEXTO) -> ft.Text:
    """Representa un mensaje existente sin consultar ni alterar datos."""
    return ft.Text(texto, color=color)
