"""Piezas que comparten varias pantallas: la cabecera y las acciones sobre
victorias y hábitos que se usan desde Inicio, Hábitos y Victorias."""

import flet as ft

from services.errores_datos import mensaje_error_datos
from ui.componentes_victorias import crear_tarjeta_victoria
from ui.diseno_premium import fila_habito_inicio
from ui.tema import Colores, Tipografia


def cabecera_pantalla(titulo, descripcion):
    return [
        ft.Text("MIS VICTORIAS  ·  AVANCE SERENO", size=Tipografia.AUXILIAR,
                color=Colores.PROGRESO, weight=Tipografia.PESO_TITULO),
        ft.Text(titulo, size=Tipografia.TITULO_PANTALLA, weight=Tipografia.PESO_TITULO),
        ft.Text(descripcion, color=Colores.TEXTO_SECUNDARIO),
    ]


class Acciones:
    """Cambios sobre victorias y hábitos; cada uno avisa y redibuja la app."""

    def __init__(self, ctx):
        self.ctx = ctx

    def tarjeta_victoria(self, tarea):
        """Tarjeta simple: muestra el título también fuera del Checkbox."""
        return crear_tarjeta_victoria(
            item_id=tarea["id"],
            titulo=str(tarea.get("titulo") or "(Sin título)"),
            categoria=str(tarea.get("categoria") or "Personal"),
            completada=bool(tarea.get("completada", False)),
            principal=bool(tarea.get("es_prioridad", False)),
            al_cambiar_estado=self.cambiar_estado_victoria,
            al_cambiar_prioridad=self.cambiar_prioridad,
            al_editar=self.editar_victoria,
        )

    def tarjeta_habito(self, habito, completado):
        return fila_habito_inicio(
            habito["id"], habito["nombre"], habito["categoria"], completado,
            self.cambiar_estado_habito,
        )

    def editar_victoria(self, item_id, titulo):
        ctx, page = self.ctx, self.ctx.page
        campo = ft.TextField(label="Título de la victoria", value=titulo, max_length=160, scroll_padding=80)
        error_texto = ft.Text("", color="#FFB4AB")

        def cancelar(e):
            page.pop_dialog()

        def guardar(e):
            try:
                ctx.repo.actualizar_titulo_victoria(ctx.usuario_id, item_id, campo.value or "")
            except Exception as error:
                error_texto.value = mensaje_error_datos(error, "No se pudo editar la victoria.")
                page.update()
                return
            page.pop_dialog()
            ctx.notificar("Título de la victoria actualizado correctamente.")
            ctx.renderizar()

        page.show_dialog(ft.AlertDialog(
            modal=True,
            scrollable=True,
            title=ft.Text("Editar victoria"),
            content=ft.Column(controls=[campo, error_texto], tight=True),
            actions=[ft.TextButton(content="Cancelar", on_click=cancelar),
                     ft.Button(content="Guardar", on_click=guardar)],
        ))

    def cambiar_estado_victoria(self, item_id: str, completada: bool):
        ctx = self.ctx
        try:
            ctx.repo.actualizar_estado_victoria(usuario_id=ctx.usuario_id, victoria_id=item_id,
                                                completada=completada)
            ctx.notificar("Victoria guardada en Supabase.")
        except Exception as error:
            ctx.notificar(mensaje_error_datos(error, "No se pudo actualizar la victoria."), error=True)
        ctx.renderizar()

    def cambiar_prioridad(self, item_id: str, nuevo: bool):
        ctx = self.ctx
        try:
            ctx.repo.actualizar_prioridad_victoria(usuario_id=ctx.usuario_id, victoria_id=item_id,
                                                   fecha=ctx.hoy(), es_prioridad=nuevo)
            ctx.notificar("Prioridad actualizada correctamente.")
        except Exception as error:
            ctx.notificar(mensaje_error_datos(error, "No se pudo cambiar la prioridad."), True)
        ctx.renderizar()

    def cambiar_estado_habito(self, habito_id: str, completado: bool):
        ctx = self.ctx
        try:
            ctx.repo.guardar_marca_habito(usuario_id=ctx.usuario_id, habito_id=habito_id,
                                          fecha=ctx.hoy(), completado=completado)
            ctx.notificar("Hábito completado correctamente." if completado else "Marca del hábito eliminada.")
        except Exception as error:
            ctx.notificar(mensaje_error_datos(error, "No se pudo actualizar el hábito."), True)
        ctx.renderizar()
