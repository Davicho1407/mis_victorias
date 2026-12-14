"""Presentación de hábitos sin acceso a datos ni reglas de programación."""

import flet as ft

from ui.componentes import crear_caja
from ui.tema import Colores


def crear_tarjeta_habito_hoy(habito_id, nombre, categoria, completado, al_cambiar):
    """Presenta la marca diaria de un hábito programado."""
    return ft.Container(
        content=ft.Column(
            controls=[
                ft.Checkbox(
                    label=nombre, value=completado,
                    on_change=lambda e: al_cambiar(habito_id, bool(e.control.value)),
                ),
                ft.Text(categoria, size=12, color=Colores.TEXTO_SECUNDARIO),
            ],
            spacing=2,
        ),
        bgcolor=Colores.SUPERFICIE_ELEVADA,
        border_radius=14,
        border=ft.Border.all(1, Colores.PROGRESO if completado else Colores.SUPERFICIE_ELEVADA),
        padding=9,
    )


def crear_tarjeta_habito_gestion(habito_id, nombre, categoria, dias, activo, al_cambiar):
    """Presenta el estado y la acción de pausa o reactivación."""
    return crear_caja(nombre, [
        ft.Text(f"{categoria} · {dias}"),
        ft.Text("Activo" if activo else "Pausado", color=Colores.PROGRESO if activo else Colores.TEXTO_SECUNDARIO),
        ft.Button(
            content="Pausar" if activo else "Reactivar",
            on_click=lambda e: al_cambiar(habito_id, not activo),
        ),
    ])
