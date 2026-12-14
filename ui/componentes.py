"""Componentes visuales básicos, independientes del estado y los datos."""

import flet as ft

from ui.tema import Bordes, Colores, Espaciado, Tipografia


def crear_caja(titulo, controles):
    """Agrupa un título y los controles recibidos sin alterar sus eventos."""
    return ft.Container(
        content=ft.Column(
            controls=[
                ft.Text(titulo, size=Tipografia.TITULO_SECCION, weight=Tipografia.PESO_TITULO, color=Colores.TEXTO),
                *controles,
            ],
            spacing=Espaciado.MEDIO,
        ),
        bgcolor=Colores.SUPERFICIE,
        border_radius=Bordes.TARJETA,
        border=ft.Border.all(1, Colores.SUPERFICIE_ELEVADA),
        padding=Espaciado.GRANDE,
    )


def crear_cabecera(texto):
    """Conserva la cabecera compartida, incluida la del acceso."""
    return [
        ft.Text("MIS VICTORIAS", size=27, weight=ft.FontWeight.BOLD),
        ft.Text("Versión 6.2.4-R · Reparación de victorias", size=11, color="#8DDBAE"),
        ft.Text(texto, color="#AAB7C5"),
    ]
