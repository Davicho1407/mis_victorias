"""Presentación antes del acceso: qué es Mis Victorias, para qué sirve y cómo usarla.

Pantalla completa con cuatro páginas. Al final, «Crear mi cuenta» o «Ya tengo cuenta».
"""
import flet as ft

from ui.tema import Colores

# (icono, color, etiqueta, título, texto, puntos)
PAGINAS = (
    (ft.Icons.EMOJI_EVENTS, Colores.PRIORIDAD, "QUÉ ES",
     "Bienvenido a Mis Victorias",
     "Tu espacio para avanzar un paso a la vez: aquí celebras lo que logras cada día, por pequeño que sea.",
     ()),
    (ft.Icons.SPA_OUTLINED, Colores.PROGRESO, "PARA QUÉ SIRVE",
     "Constancia sin agobio",
     "Menos listas interminables y más avances reales. La meta es que te enfoques en lo importante "
     "y veas tu progreso con claridad.",
     ("Enfócate en 3 prioridades al día", "Convierte tus metas en hábitos", "Mira cuánto has avanzado")),
    (ft.Icons.CHECKLIST_ROUNDED, Colores.PRIORIDAD, "CÓMO USARLA",
     "Tu día en 3 pasos",
     "Toma menos de dos minutos al día:",
     ("1. Por la mañana, elige tus 3 prioridades en Inicio",
      "2. Durante el día, marca tus hábitos y cuida tu racha 🔥",
      "3. Por la noche, registra tus victorias y cierra el día")),
    (ft.Icons.SCHOOL_OUTLINED, Colores.PROGRESO, "APRENDE Y SUBE DE NIVEL",
     "Tu segundo cerebro",
     "En Aprender organizas tu estudio por fases, estudias con temporizador, ganas XP y simulas cuándo "
     "cumplirás tu meta. La campana 🔔 te recuerda lo pendiente.",
     ()),
)


def mostrar_presentacion(page, al_terminar):
    """``al_terminar(destino)`` recibe "registro" (crear cuenta) o "entrar"."""
    estado = {"pagina": 0}
    contenedor = ft.Container(expand=True)

    def terminar(destino):
        al_terminar(destino)

    def mover(delta):
        estado["pagina"] = max(0, min(len(PAGINAS) - 1, estado["pagina"] + delta))
        dibujar()
        try:
            page.update()
        except Exception:
            pass  # sin página montada (pruebas)

    def dibujar():
        indice = estado["pagina"]
        icono, color, etiqueta, titulo, texto, puntos = PAGINAS[indice]
        ultima = indice == len(PAGINAS) - 1
        lista = [ft.Container(bgcolor=Colores.SUPERFICIE, border_radius=14, padding=12,
                              content=ft.Row(spacing=10, controls=[
                                  ft.Icon(ft.Icons.CHECK_CIRCLE, color=color, size=20),
                                  ft.Text(p, expand=True)]))
                 for p in puntos]
        indicador = ft.Row(alignment=ft.MainAxisAlignment.CENTER, spacing=6, controls=[
            ft.Container(width=22 if i == indice else 8, height=8, border_radius=4,
                         bgcolor=color if i == indice else Colores.SUPERFICIE_ELEVADA,
                         animate=ft.Animation(250, ft.AnimationCurve.EASE_OUT))
            for i in range(len(PAGINAS))])
        if ultima:
            botones = [
                ft.Button(content="Crear mi cuenta", icon=ft.Icons.PERSON_ADD_ALT, height=50,
                          bgcolor=Colores.PROGRESO, color=Colores.FONDO, on_click=lambda e: terminar("registro"),
                          style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=14))),
                ft.TextButton(content="Ya tengo cuenta", on_click=lambda e: terminar("entrar")),
            ]
        else:
            botones = [
                ft.Button(content="Siguiente", icon=ft.Icons.ARROW_FORWARD, height=50,
                          bgcolor=Colores.PROGRESO, color=Colores.FONDO, on_click=lambda e: mover(1),
                          style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=14))),
                ft.Row(alignment=ft.MainAxisAlignment.SPACE_BETWEEN, controls=[
                    ft.TextButton(content="Atrás", on_click=lambda e: mover(-1), disabled=indice == 0),
                    ft.TextButton(content="Saltar", on_click=lambda e: terminar("entrar"),
                                  style=ft.ButtonStyle(color=Colores.TEXTO_SECUNDARIO)),
                ]),
            ]
        contenedor.content = ft.Column(
            expand=True, scroll=ft.ScrollMode.AUTO, spacing=18,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH, controls=[
                ft.Container(height=12),
                ft.Row(alignment=ft.MainAxisAlignment.CENTER, controls=[ft.Container(
                    width=150, height=150, border_radius=75, alignment=ft.Alignment.CENTER,
                    gradient=ft.RadialGradient(colors=[ft.Colors.with_opacity(0.40, color),
                                                       ft.Colors.with_opacity(0.04, color)]),
                    content=ft.Icon(icono, color=color, size=76))]),
                ft.Text(etiqueta, size=12, color=color, weight=ft.FontWeight.W_700, text_align=ft.TextAlign.CENTER),
                ft.Text(titulo, size=26, weight=ft.FontWeight.W_800, text_align=ft.TextAlign.CENTER),
                ft.Text(texto, color=Colores.TEXTO_SECUNDARIO, size=16, text_align=ft.TextAlign.CENTER),
                *lista,
                indicador,
                *botones,
            ])

    page.navigation_bar = None
    page.floating_action_button = None
    dibujar()
    page.clean()
    page.add(ft.SafeArea(expand=True, content=ft.Column(
        horizontal_alignment=ft.CrossAxisAlignment.CENTER, expand=True,
        controls=[ft.Container(content=contenedor, max_width=440, expand=True, padding=20)])))
    page.update()
    return contenedor
