"""Tokens visuales y configuración global, independientes de los datos."""

import flet as ft


class Colores:
    FONDO = "#0D1420"
    SUPERFICIE = "#172231"
    SUPERFICIE_ELEVADA = "#202D3D"
    TEXTO = "#F4F6F8"
    TEXTO_SECUNDARIO = "#A6B3C2"
    PROGRESO = "#52C992"
    PRIORIDAD = "#D8B574"
    PROGRESO_SUAVE = "#1E4A3B"    # fondo verde de la frase del día y de los iconos de progreso
    PRIORIDAD_SUAVE = "#3A3222"   # fondo dorado de los iconos de prioridad
    TEXTO_SOBRE_VERDE = "#C9E8D9"
    EXITO = PROGRESO
    ADVERTENCIA = "#FFD28A"
    ERROR = "#FFB4AB"
    BORDE = "#6D8291"
    DIVISOR = BORDE


class Tipografia:
    TITULO_PANTALLA = 24
    TITULO_SECCION = 20
    TITULO_TARJETA = 16
    CONTENIDO = 16
    AUXILIAR = 14
    ETIQUETA = 14
    PESO_TITULO = ft.FontWeight.W_600
    PESO_CONTENIDO = ft.FontWeight.NORMAL
    PESO_ETIQUETA = ft.FontWeight.W_500


class Espaciado:
    MINIMO = 4
    PEQUENO = 8
    MEDIO = 12
    GRANDE = 16
    SECCION = 24
    EXTRA_GRANDE = 32
    MARGEN_EXTERIOR = GRANDE


class Bordes:
    GROSOR = 1
    TARJETA = 16
    BOTON = 12
    CAMPO = BOTON


def aplicar_tema(page: ft.Page) -> None:
    """Configura la página sin modificar título, navegación ni contenido."""
    page.theme_mode = ft.ThemeMode.DARK
    page.bgcolor = Colores.FONDO
    page.padding = Espaciado.MARGEN_EXTERIOR
    page.dark_theme = ft.Theme(
        color_scheme=ft.ColorScheme(
            primary=Colores.PROGRESO,
            on_primary=Colores.FONDO,
            secondary=Colores.PRIORIDAD,
            on_secondary=Colores.FONDO,
            surface=Colores.SUPERFICIE,
            on_surface=Colores.TEXTO,
            error=Colores.ERROR,
            on_error=Colores.FONDO,
            outline=Colores.BORDE,
        ),
        text_theme=ft.TextTheme(
            headline_small=ft.TextStyle(size=Tipografia.TITULO_PANTALLA, weight=Tipografia.PESO_TITULO),
            title_large=ft.TextStyle(size=Tipografia.TITULO_SECCION, weight=Tipografia.PESO_TITULO),
            title_medium=ft.TextStyle(size=Tipografia.TITULO_TARJETA, weight=Tipografia.PESO_TITULO),
            body_large=ft.TextStyle(size=Tipografia.CONTENIDO, weight=Tipografia.PESO_CONTENIDO),
            body_medium=ft.TextStyle(size=Tipografia.CONTENIDO, weight=Tipografia.PESO_CONTENIDO),
            body_small=ft.TextStyle(size=Tipografia.AUXILIAR, weight=Tipografia.PESO_CONTENIDO),
            label_large=ft.TextStyle(size=Tipografia.ETIQUETA, weight=Tipografia.PESO_ETIQUETA),
        ),
    )
