"""Presentación reutilizable de una victoria, sin acceso a datos."""

import flet as ft

from ui.tema import Colores, Espaciado, Tipografia


def crear_tarjeta_victoria(
    item_id, titulo, categoria, completada, principal,
    al_cambiar_estado, al_cambiar_prioridad, al_editar=None,
):
    """Entrega los cambios al controlador asociado a esta victoria."""
    return ft.Container(
        content=ft.Column(
            controls=[
                ft.Text(titulo, size=Tipografia.TITULO_TARJETA,
                        weight=ft.FontWeight.BOLD, color=Colores.TEXTO),
                ft.Checkbox(
                    label="Marcar como completada",
                    value=completada,
                    on_change=lambda e: al_cambiar_estado(item_id, bool(e.control.value)),
                ),
                ft.Text(f"Área: {categoria}", size=12, color=Colores.TEXTO_SECUNDARIO),
                ft.Button(
                    content="★ Principal" if principal else "☆ Priorizar",
                    on_click=lambda e: al_cambiar_prioridad(item_id, not principal),
                ),
                *([ft.Button(content="Editar", on_click=lambda e: al_editar(item_id, titulo))]
                  if al_editar is not None else []),
            ],
            spacing=6,
        ),
        bgcolor=Colores.SUPERFICIE_ELEVADA,
        border_radius=14,
        border=ft.Border.all(1, Colores.PRIORIDAD if principal else Colores.SUPERFICIE_ELEVADA),
        padding=Espaciado.MEDIO,
    )
