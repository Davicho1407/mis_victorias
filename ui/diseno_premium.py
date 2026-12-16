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


def cuadricula_metricas(datos):
    """Cuatro indicadores en dos columnas."""
    return ft.ResponsiveRow(
        controls=[ft.Container(col={"xs": 6, "md": 6}, bgcolor=Colores.SUPERFICIE_ELEVADA,
            border_radius=12, padding=10, content=ft.Row(spacing=8, controls=[
                ft.Icon(icon, color=color, size=22),
                ft.Column(expand=True, spacing=2, controls=[
                    ft.Text(valor, size=18, weight=ft.FontWeight.BOLD, color=Colores.TEXTO),
                    ft.Text(etiqueta, size=12, color=Colores.TEXTO_SECUNDARIO)])
            ])) for etiqueta, valor, icon, color in datos],
        spacing=8, run_spacing=8, breakpoints={"xs": 0, "md": 900},
    )


def dos_columnas(*controles):
    return ft.ResponsiveRow(controls=[ft.Container(content=control, col={"xs": 12, "md": 6})
                                      for control in controles],
                            spacing=16, run_spacing=16, breakpoints={"xs": 0, "md": 900})


def pareja_inicio(primero, segundo):
    """Apila tarjetas en teléfonos estrechos y usa dos columnas desde 500 px."""
    return ft.ResponsiveRow(controls=[ft.Container(content=control, col={"xs": 12, "sm": 6})
                                      for control in (primero, segundo)],
                            spacing=8, run_spacing=8, breakpoints={"xs": 0, "sm": 500})


def progreso_inicio(valor, color, etiqueta, detalle):
    """Barra de 6 px con ancho proporcional y etiqueta accesible."""
    proporcion = max(0.0, min(1.0, float(valor)))
    unidades = round(proporcion * 1000)
    segmentos = []
    if unidades:
        segmentos.append(ft.Container(expand=unidades, height=6, bgcolor=color))
    if unidades < 1000:
        segmentos.append(ft.Container(expand=1000 - unidades, height=6, bgcolor=Colores.SUPERFICIE_ELEVADA))
    return ft.Semantics(label=etiqueta, value=detalle,
        content=ft.Container(height=6, border_radius=3, clip_behavior=ft.ClipBehavior.HARD_EDGE,
                             content=ft.Row(height=6, spacing=0, controls=segmentos)))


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


def fila_prioridad(numero, titulo, categoria, completada, al_estado, al_prioridad, al_editar):
    return ft.Container(bgcolor=Colores.SUPERFICIE_ELEVADA, border_radius=10, padding=8,
        content=ft.Column(spacing=0, controls=[
            ft.Row(spacing=4, controls=[
                ft.Text(f"{numero:02}", color=Colores.PRIORIDAD, weight=ft.FontWeight.BOLD),
                ft.Checkbox(value=completada, tooltip="Marcar como completada", on_change=al_estado),
                ft.Column(expand=True, spacing=2, controls=[ft.Text(titulo, size=15, weight=ft.FontWeight.W_600),
                    ft.Text(f"Área: {categoria}", size=12, color=Colores.TEXTO_SECUNDARIO)]),
            ]),
            ft.Row(wrap=True, spacing=4, controls=[ft.Button(content="★ Principal", on_click=al_prioridad),
                                                  ft.Button(content="Editar", on_click=al_editar)]),
        ]))


def seccion_inicio(titulo, icono, color, controles):
    """Sección de Inicio con el contenido y eventos entregados por el controlador."""
    return ft.Container(bgcolor=Colores.SUPERFICIE, border_radius=16, padding=12,
        border=ft.Border.all(1, Colores.SUPERFICIE_ELEVADA),
        content=ft.Column(spacing=8, controls=[
            ft.Row(spacing=8, controls=[ft.Icon(icono, color=color, size=22),
                ft.Text(titulo, size=18, weight=ft.FontWeight.W_600, expand=True)]),
            *controles,
        ]))


def fila_habito_inicio(habito_id, nombre, categoria, completado, al_cambiar):
    return ft.Container(bgcolor=Colores.SUPERFICIE_ELEVADA, border_radius=10, padding=4,
        content=ft.Column(spacing=0, controls=[
            ft.Checkbox(label=nombre, value=completado,
                        on_change=lambda e: al_cambiar(habito_id, bool(e.control.value))),
            ft.Text(categoria, size=12, color=Colores.TEXTO_SECUNDARIO),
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
            style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=10)),
            on_click=lambda e, c=clave: al_elegir(c)))
    return ft.Container(bgcolor=Colores.SUPERFICIE, border_radius=14, padding=4,
                        border=ft.Border.all(1, Colores.SUPERFICIE_ELEVADA),
                        content=ft.Row(spacing=4, scroll=ft.ScrollMode.AUTO, controls=botones))
