"""Pestaña Aprender: subnavegación interna y contenido de cada sección.

El controlador vive mientras dura la sesión del usuario (como CarruselFrases)
y conserva la subsección elegida entre renderizados de main.render_app().
"""
import flet as ft

from ui.componentes_estados import crear_estado_vacio
from ui.diseno_premium import seccion_inicio
from ui.tema import Colores, Tipografia

# (clave, etiqueta, icono, descripción)
SECCIONES = (
    ("ruta", "Ruta", ft.Icons.ROUTE, "Organiza tu estudio en fases, semanas y temas."),
    ("sesion", "Sesión", ft.Icons.TIMER_OUTLINED, "Estudia con temporizador y registra tus horas."),
    ("notas", "Notas", ft.Icons.STICKY_NOTE_2_OUTLINED, "Guarda ideas ligadas a cada tema."),
    ("repaso", "Repaso", ft.Icons.STYLE_OUTLINED, "Repasa con tarjetas en el momento justo."),
    ("panel", "Panel", ft.Icons.INSIGHTS, "Tus horas de estudio de la semana."),
)
CLAVES = tuple(s[0] for s in SECCIONES)


class ControladorAprendizaje:
    def __init__(self, page, usuario, repo, renderizar):
        self.page, self.usuario, self.repo, self.renderizar = page, usuario, repo, renderizar
        self.seccion = "ruta"

    def elegir(self, clave):
        if clave in CLAVES and clave != self.seccion:
            self.seccion = clave
            self.renderizar()

    def subnavegacion(self):
        botones = []
        for clave, etiqueta, icono, _ in SECCIONES:
            activa = clave == self.seccion
            botones.append(ft.Button(
                content=etiqueta, icon=icono, data=clave,
                bgcolor=Colores.PROGRESO if activa else Colores.SUPERFICIE_ELEVADA,
                color=Colores.FONDO if activa else Colores.TEXTO,
                tooltip=f"Sección {etiqueta}",
                on_click=lambda e, c=clave: self.elegir(c)))
        return ft.Row(wrap=True, spacing=6, run_spacing=6, controls=botones)

    def construir(self):
        """Controles de la pestaña (sin la cabecera común de pantalla)."""
        _, etiqueta, icono, descripcion = next(s for s in SECCIONES if s[0] == self.seccion)
        return [
            self.subnavegacion(),
            seccion_inicio(etiqueta, icono, Colores.PROGRESO, [
                ft.Text(descripcion, color=Colores.TEXTO_SECUNDARIO, size=Tipografia.AUXILIAR),
                crear_estado_vacio("Esta sección estará disponible en la próxima actualización."),
            ]),
        ]
