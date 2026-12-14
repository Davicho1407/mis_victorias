"""Prototipo visual aislado: todos los contenidos son datos de demostración.

No importa servicios, no inicia sesión y no guarda cambios.
"""
import flet as ft

from ui.tema import Colores


def seccion(titulo, detalle=""):
    return ft.Row(controls=[
        ft.Text(titulo, size=18, weight=ft.FontWeight.W_600, expand=True),
        ft.Text(detalle, size=12, color=Colores.TEXTO_SECUNDARIO),
    ])


def superficie(contenido, padding=16):
    return ft.Container(content=contenido, bgcolor=Colores.SUPERFICIE,
                        border_radius=16, padding=padding)


def hero():
    return ft.Container(
        padding=20, border_radius=20,
        gradient=ft.LinearGradient(begin=ft.Alignment.TOP_LEFT, end=ft.Alignment.BOTTOM_RIGHT,
                                   colors=["#28544E", "#1A363C", "#252F39"]),
        content=ft.Column(spacing=12, controls=[
            ft.Row(controls=[ft.Icon(ft.Icons.WB_TWILIGHT, color=Colores.PRIORIDAD, size=28),
                             ft.Text("UN PASO A LA VEZ", size=11, color=Colores.PRIORIDAD,
                                     weight=ft.FontWeight.BOLD)]),
            ft.Text("Hoy también cuenta\ncada pequeño avance.", size=22,
                    weight=ft.FontWeight.W_600, color=Colores.TEXTO),
            ft.Row(controls=[ft.Container(width=30, height=3, bgcolor=Colores.PRIORIDAD, border_radius=3),
                             ft.Text("Avanza a tu propio ritmo", size=12, color=Colores.TEXTO_SECUNDARIO)]),
        ]),
    )


def metrica(icono, valor, etiqueta, color):
    return ft.Container(col={"xs": 6, "md": 3}, padding=12, border_radius=14,
        bgcolor=Colores.SUPERFICIE, content=ft.Row(spacing=10, controls=[
            ft.Container(content=ft.Icon(icono, color=color, size=20), bgcolor=Colores.SUPERFICIE_ELEVADA,
                         border_radius=10, padding=8),
            ft.Column(spacing=1, expand=True, controls=[ft.Text(valor, size=18, weight=ft.FontWeight.BOLD),
                ft.Text(etiqueta, size=11, color=Colores.TEXTO_SECUNDARIO)]),
        ]))


def fila_prioridad(numero, titulo, completada=False):
    return ft.Row(spacing=10, controls=[
        ft.Text(f"{numero:02}", color=Colores.PRIORIDAD, size=13, weight=ft.FontWeight.BOLD),
        ft.Text(titulo, size=14, expand=True),
        ft.Checkbox(value=completada, disabled=True, tooltip="Ejemplo visual"),
    ])


def tarjeta_tarea(titulo, prioridad, completada=False):
    return ft.Row(spacing=8, controls=[
        ft.Checkbox(value=completada, disabled=True, tooltip="Ejemplo visual"),
        ft.Text(titulo, size=14, expand=True),
        ft.Container(content=ft.Text(prioridad, size=11, color=Colores.PRIORIDAD),
                     bgcolor=Colores.SUPERFICIE_ELEVADA, padding=6, border_radius=8),
    ])


def tarjeta_evento():
    return superficie(ft.Row(spacing=14, controls=[
        ft.Container(padding=10, border_radius=12, bgcolor=Colores.SUPERFICIE_ELEVADA,
            content=ft.Column(horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=1, controls=[
                ft.Text("NOV", size=11, color=Colores.PRIORIDAD),
                ft.Text("29", size=22, weight=ft.FontWeight.BOLD)])),
        ft.Column(expand=True, spacing=4, controls=[
            ft.Text("10:30 · Conversación de equipo", size=14, weight=ft.FontWeight.W_600),
            ft.Text("Sala de reuniones", size=12, color=Colores.TEXTO_SECUNDARIO)]),
        ft.Icon(ft.Icons.CHEVRON_RIGHT, color=Colores.TEXTO_SECUNDARIO),
    ]))


def crear_contenido():
    prioridades = superficie(ft.Column(spacing=4, controls=[
        ft.Row(controls=[ft.Text("2 de 3 completadas", size=12, color=Colores.TEXTO_SECUNDARIO, expand=True),
                         ft.Text("67 %", size=12, color=Colores.PRIORIDAD)]),
        ft.ProgressBar(value=2/3, color=Colores.PRIORIDAD, bgcolor=Colores.SUPERFICIE_ELEVADA, bar_height=4),
        fila_prioridad(1, "Dar forma a una idea", True),
        fila_prioridad(2, "Mover el cuerpo", True),
        fila_prioridad(3, "Preparar el siguiente paso"),
    ]))
    tareas = superficie(ft.Column(spacing=2, controls=[
        tarjeta_tarea("Organizar la semana", "Alta"),
        tarjeta_tarea("Responder mensajes", "Normal"),
    ]))
    izquierda = ft.Column(spacing=14, controls=[
        hero(), seccion("Resumen del día"),
        ft.ResponsiveRow(spacing=8, run_spacing=8, breakpoints={"xs": 0, "md": 900}, controls=[
            metrica(ft.Icons.CHECK_CIRCLE_OUTLINE, "2/4", "Tareas", Colores.PROGRESO),
            metrica(ft.Icons.REPEAT, "1/3", "Hábitos", Colores.PROGRESO),
            metrica(ft.Icons.STAR_OUTLINE, "2", "Victorias", Colores.PRIORIDAD),
            metrica(ft.Icons.EVENT_OUTLINED, "1", "Eventos", Colores.PRIORIDAD),
        ]),
        seccion("Mis prioridades", "2 de 3"), prioridades,
        seccion("Tareas de hoy", "Agenda →"), tareas,
    ])
    derecha = ft.Column(spacing=14, controls=[
        seccion("Próximo evento", "Hoy"), tarjeta_evento(),
        seccion("Hábitos de hoy", "1 de 3"),
        superficie(ft.Column(spacing=8, controls=[
            ft.Row(controls=[ft.Icon(ft.Icons.WATER_DROP_OUTLINED, color=Colores.PROGRESO),
                ft.Text("Tomar agua", size=14, expand=True), ft.Text("✓", color=Colores.PROGRESO)]),
            ft.Row(controls=[ft.Icon(ft.Icons.SELF_IMPROVEMENT, color=Colores.PROGRESO),
                ft.Text("Pausa consciente", size=14, expand=True), ft.Text("Pendiente", size=12, color=Colores.TEXTO_SECUNDARIO)]),
        ])),
        seccion("Mis victorias", "Hoy"),
        superficie(ft.Row(controls=[ft.Icon(ft.Icons.AUTO_AWESOME, color=Colores.PRIORIDAD),
            ft.Text("Celebrar lo que sí avancé", size=14, expand=True)])),
        superficie(ft.Column(spacing=6, controls=[ft.Text("Un momento para ti", size=16, weight=ft.FontWeight.W_600),
            ft.Text("Al final del día, reconoce tu camino.", size=13, color=Colores.TEXTO_SECUNDARIO)])),
    ])
    return ft.Column(spacing=16, controls=[
        ft.Text("MIS VICTORIAS  ·  DEMOSTRACIÓN", size=11, color=Colores.PROGRESO, weight=ft.FontWeight.BOLD),
        ft.Text("Vista de muestra · controles sin guardar", size=12, color=Colores.TEXTO_SECUNDARIO),
        ft.Row(controls=[ft.Column(expand=True, spacing=3, controls=[
            ft.Text("Buenos días", size=26, weight=ft.FontWeight.BOLD),
            ft.Text("Domingo, 29 de noviembre", size=13, color=Colores.TEXTO_SECUNDARIO)]),
            ft.Icon(ft.Icons.WB_SUNNY_OUTLINED, color=Colores.PRIORIDAD, size=28)]),
        ft.ResponsiveRow(spacing=20, run_spacing=16, breakpoints={"xs": 0, "md": 900}, controls=[
            ft.Container(content=izquierda, col={"xs": 12, "md": 7}),
            ft.Container(content=derecha, col={"xs": 12, "md": 5}),
        ]),
    ])


def main(page: ft.Page):
    page.title = "Mis Victorias · Prototipo de demostración"
    page.theme_mode = ft.ThemeMode.DARK
    page.bgcolor = Colores.FONDO
    page.padding = 16
    page.navigation_bar = ft.NavigationBar(selected_index=0, bgcolor=Colores.SUPERFICIE, disabled=True,
        indicator_color=Colores.PROGRESO, max_width=1100, destinations=[
            ft.NavigationBarDestination(icon=ft.Icons.HOME, label="Inicio"),
            ft.NavigationBarDestination(icon=ft.Icons.CALENDAR_MONTH, label="Agenda"),
            ft.NavigationBarDestination(icon=ft.Icons.REPEAT, label="Hábitos"),
            ft.NavigationBarDestination(icon=ft.Icons.GRID_VIEW, label="Victorias"),
            ft.NavigationBarDestination(icon=ft.Icons.BAR_CHART, label="Semana"),
        ])
    page.add(ft.Column(expand=True, scroll=ft.ScrollMode.AUTO,
        horizontal_alignment=ft.CrossAxisAlignment.CENTER, controls=[
            ft.Container(width=1100, max_width=1100, content=crear_contenido())]))


if __name__ == "__main__":
    ft.run(main)
