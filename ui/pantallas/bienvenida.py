"""Bienvenida de la primera vez: tres pantallas cortas y un primer paso."""
import flet as ft

from ui.tema import Colores

PASOS = (
    (ft.Icons.EMOJI_EVENTS, Colores.PRIORIDAD, "Celebra cada victoria",
     "Elige cada día tus 3 prioridades y registra tus logros, por pequeños que sean. Toca + para empezar."),
    (ft.Icons.LOCAL_FIRE_DEPARTMENT, Colores.PROGRESO, "Construye hábitos",
     "Toca el círculo de un hábito para marcarlo. Tu racha 🔥 crece cada día que cumples."),
    (ft.Icons.NOTIFICATIONS_ACTIVE, Colores.PRIORIDAD, "Nada se te escapa",
     "La campana 🔔 reúne lo pendiente de hoy y en Aprender organizas tu estudio con método."),
)


def mostrar_bienvenida(page, al_terminar):
    """``al_terminar(accion)`` recibe "habito" (crear el primero) o "explorar"."""
    estado = {"paso": 0}
    dialogo = ft.AlertDialog(modal=True, bgcolor=Colores.SUPERFICIE, shape=ft.RoundedRectangleBorder(radius=28),
                             actions_alignment=ft.MainAxisAlignment.SPACE_BETWEEN)

    def terminar(accion):
        page.pop_dialog()
        al_terminar(accion)

    def mover(delta):
        estado["paso"] += delta
        dibujar()
        try:
            page.update()
        except Exception:
            pass

    def dibujar():
        paso = estado["paso"]
        icono, color, titulo, texto = PASOS[paso]
        puntos = ft.Row(alignment=ft.MainAxisAlignment.CENTER, spacing=6, controls=[
            ft.Container(width=20 if i == paso else 8, height=8, border_radius=4,
                         bgcolor=color if i == paso else Colores.SUPERFICIE_ELEVADA)
            for i in range(len(PASOS))])
        dialogo.content = ft.Column(tight=True, width=320, spacing=14,
                                    horizontal_alignment=ft.CrossAxisAlignment.CENTER, controls=[
            ft.Text("MIS VICTORIAS" if paso == 0 else f"{paso + 1} de {len(PASOS)}", size=12,
                    color=Colores.PROGRESO, weight=ft.FontWeight.W_600),
            ft.Container(width=96, height=96, border_radius=48, alignment=ft.Alignment.CENTER,
                         bgcolor=ft.Colors.with_opacity(0.16, color), content=ft.Icon(icono, color=color, size=52)),
            ft.Text(titulo, size=22, weight=ft.FontWeight.W_700, text_align=ft.TextAlign.CENTER),
            ft.Text(texto, color=Colores.TEXTO_SECUNDARIO, text_align=ft.TextAlign.CENTER),
            puntos,
        ])
        if paso < len(PASOS) - 1:
            dialogo.actions = [ft.TextButton(content="Saltar", on_click=lambda e: terminar("explorar")),
                               ft.Button(content="Siguiente", icon=ft.Icons.ARROW_FORWARD,
                                         bgcolor=Colores.PROGRESO, color=Colores.FONDO, on_click=lambda e: mover(1))]
        else:
            dialogo.actions = [ft.TextButton(content="Explorar", on_click=lambda e: terminar("explorar")),
                               ft.Button(content="Crear mi primer hábito", icon=ft.Icons.ADD,
                                         bgcolor=Colores.PROGRESO, color=Colores.FONDO,
                                         on_click=lambda e: terminar("habito"))]

    dibujar()
    page.show_dialog(dialogo)
    return dialogo
