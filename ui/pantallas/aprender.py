"""Pantalla Aprender: envoltura del ControladorAprendizaje (ui/aprendizaje.py)."""

from ui.aprendizaje import ControladorAprendizaje
from ui.pantallas.comunes import cabecera_pantalla


class PantallaAprender:
    def __init__(self, ctx):
        self.ctx = ctx
        self.controlador = None
        self.seccion_pendiente = None  # p. ej. "repaso" al tocar su aviso

    def reiniciar(self):
        """Al cerrar sesión: para el reloj de la sesión de estudio y olvida el estado."""
        if self.controlador is not None:
            self.controlador.detener()
        self.controlador = None

    def construir(self):
        ctx = self.ctx
        if self.controlador is None or self.controlador.usuario != ctx.usuario_id:
            self.controlador = ControladorAprendizaje(ctx.page, ctx.usuario_id, ctx.repo_aprendizaje,
                                                      ctx.renderizar, ctx.notificar, repo_app=ctx.repo,
                                                      preferencias=getattr(ctx, "preferencias", None))
        if self.seccion_pendiente:
            self.controlador.seccion, self.seccion_pendiente = self.seccion_pendiente, None
        return [*cabecera_pantalla("Aprender", "Tu ruta de estudio, un tema a la vez."),
                *self.controlador.construir()]
