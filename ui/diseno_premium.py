"""Detalles de presentación puros para el panel de Inicio."""

import flet as ft
from ui.tema import Colores

FRASES = (
    "Avanza con intención, a tu propio ritmo.",
    "Hoy también cuenta lo que haces con calma.",
    "Un paso pequeño puede abrir un gran camino.",
    "Celebra el progreso que construyes cada día.",
)


def frase_del_dia(fecha):
    return FRASES[fecha.toordinal() % len(FRASES)]


def saludo_por_hora(hora):
    if hora < 12:
        return "Buenos días"
    if hora < 19:
        return "Buenas tardes"
    return "Buenas noches"


def fecha_legible(fecha):
    dias = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")
    meses = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre")
    return f"{dias[fecha.weekday()].capitalize()}, {fecha.day} de {meses[fecha.month - 1]}"


def icono_suave(icono, color, tamano=32):
    """Icono dentro de un cuadrado redondeado con un tono suave de su color."""
    return ft.Container(width=tamano, height=tamano, border_radius=tamano * 0.32,
                        bgcolor=ft.Colors.with_opacity(0.16, color), alignment=ft.Alignment.CENTER,
                        content=ft.Icon(icono, color=color, size=tamano // 2))


def cuadricula_metricas(datos):
    """Indicadores en dos columnas, con cifra grande (estilo de las cifras de Inicio)."""
    return ft.ResponsiveRow(
        controls=[ft.Container(col={"xs": 6, "md": 6}, bgcolor=Colores.SUPERFICIE_ELEVADA,
            border_radius=18, padding=ft.Padding.symmetric(vertical=12, horizontal=12),
            content=ft.Column(spacing=6, controls=[
                icono_suave(icon, color),
                ft.Text(valor, size=20, weight=ft.FontWeight.W_700, color=Colores.TEXTO),
                ft.Text(etiqueta, size=12, color=Colores.TEXTO_SECUNDARIO)]))
            for etiqueta, valor, icon, color in datos],
        spacing=8, run_spacing=8, breakpoints={"xs": 0, "md": 900},
    )


def dos_columnas(*controles):
    return ft.ResponsiveRow(controls=[ft.Container(content=control, col={"xs": 12, "md": 6})
                                      for control in controles],
                            spacing=16, run_spacing=16, breakpoints={"xs": 0, "md": 900})


def progreso_inicio(valor, color, etiqueta, detalle):
    """Barra de 8 px con ancho proporcional y etiqueta accesible."""
    proporcion = max(0.0, min(1.0, float(valor)))
    unidades = round(proporcion * 1000)
    segmentos = []
    if unidades:
        segmentos.append(ft.Container(expand=unidades, height=8, bgcolor=color))
    if unidades < 1000:
        segmentos.append(ft.Container(expand=1000 - unidades, height=8, bgcolor=Colores.SUPERFICIE_ELEVADA))
    return ft.Semantics(label=etiqueta, value=detalle,
        content=ft.Container(height=8, border_radius=4, clip_behavior=ft.ClipBehavior.HARD_EDGE,
                             content=ft.Row(height=8, spacing=0, controls=segmentos)))


def crear_hero(frase):
    return ft.Container(border_radius=18, padding=20,
        gradient=ft.LinearGradient(begin=ft.Alignment.TOP_LEFT, end=ft.Alignment.BOTTOM_RIGHT,
                                   colors=["#28544E", "#1A363C", "#202D3D"]),
        image=ft.DecorationImage(src="amanecer_andino.png", fit=ft.BoxFit.COVER),
        clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
        content=ft.Column(spacing=8, controls=[
            ft.Row(controls=[ft.Icon(ft.Icons.WB_TWILIGHT, color=Colores.PRIORIDAD, size=26),
                             ft.Text("UN PASO A LA VEZ", color=Colores.PRIORIDAD, size=12,
                                     weight=ft.FontWeight.W_600)]),
            ft.Text("Cada pequeño avance cuenta.", size=22, weight=ft.FontWeight.W_600),
            ft.Text(frase, color=Colores.TEXTO_SECUNDARIO),
        ]))


def seccion_inicio(titulo, icono, color, controles):
    """Sección de Inicio con el contenido y eventos entregados por el controlador."""
    return ft.Container(bgcolor=Colores.SUPERFICIE, border_radius=24, padding=16,
        content=ft.Column(spacing=10, controls=[
            ft.Row(spacing=10, controls=[icono_suave(icono, color),
                ft.Text(titulo, size=16, weight=ft.FontWeight.W_600, expand=True)]),
            *controles,
        ]))


def crear_pestanas(opciones, activa, al_elegir):
    """Fila de pestañas en una sola línea (se desplaza si no cabe).

    ``opciones`` es una lista de (clave, etiqueta, icono). Cada pestaña es un
    botón con ``data=clave``; la activa se resalta en verde.
    """
    botones = []
    for clave, etiqueta, icono in opciones:
        seleccionada = clave == activa
        botones.append(ft.Button(
            content=etiqueta, icon=icono, data=clave, elevation=0,
            bgcolor=Colores.PROGRESO if seleccionada else Colores.SUPERFICIE,
            color=Colores.FONDO if seleccionada else Colores.TEXTO_SECUNDARIO,
            tooltip=f"Sección {etiqueta}",
            style=ft.ButtonStyle(shape=ft.StadiumBorder()),
            on_click=lambda e, c=clave: al_elegir(c)))
    return ft.Container(bgcolor=Colores.SUPERFICIE, border_radius=28, padding=5,
                        content=ft.Row(spacing=4, scroll=ft.ScrollMode.AUTO, controls=botones))
