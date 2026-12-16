"""Piezas que comparten varias pantallas: la barra superior, los avisos
emergentes, la cabecera y las acciones sobre victorias y hábitos que se usan
desde Inicio, Hábitos y Victorias."""

import flet as ft

from logica import CATEGORIAS
from services.errores_datos import mensaje_error_datos
from ui.componentes_avisos import crear_aviso
from ui.componentes_victorias import crear_tarjeta_victoria
from ui.tema import Colores, Espaciado, Tipografia


def cabecera_pantalla(titulo, descripcion):
    """Debajo de la barra superior (que ya muestra el título) solo va la descripción.
    ``titulo`` se conserva en la firma para que cada pantalla diga cuál es."""
    return [ft.Text(descripcion, color=Colores.TEXTO_SECUNDARIO)]


def barra_superior(titulo, al_actualizar, al_ajustes, al_cerrar_sesion, subtitulo=None):
    """Barra fija arriba: marca, título (y subtítulo) de la pantalla, actualizar y menú."""
    estilo_boton = ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=14), bgcolor=Colores.SUPERFICIE)
    return ft.Container(
        padding=ft.Padding.only(bottom=Espaciado.PEQUENO),
        content=ft.Row(vertical_alignment=ft.CrossAxisAlignment.START, controls=[
            ft.Column(spacing=2, expand=True, controls=[
                ft.Text("MIS VICTORIAS", size=12, color=Colores.PROGRESO, weight=Tipografia.PESO_TITULO),
                ft.Text(titulo, size=26, weight=ft.FontWeight.W_700),
                *([ft.Text(subtitulo, size=14, color=Colores.TEXTO_SECUNDARIO)] if subtitulo else []),
            ]),
            ft.IconButton(icon=ft.Icons.REFRESH, tooltip="Actualizar pantalla", width=44, height=44,
                          icon_color=Colores.TEXTO_SECUNDARIO, style=estilo_boton, on_click=al_actualizar),
            ft.PopupMenuButton(icon=ft.Icons.MORE_VERT, tooltip="Más opciones", style=estilo_boton,
                               bgcolor=Colores.SUPERFICIE_ELEVADA, items=[
                ft.PopupMenuItem(content="Ajustes", icon=ft.Icons.SETTINGS_OUTLINED, on_click=al_ajustes),
                ft.PopupMenuItem(content="Cerrar sesión", icon=ft.Icons.LOGOUT, on_click=al_cerrar_sesion),
            ]),
        ]))


def mostrar_aviso(page, texto, error=False):
    """Aviso emergente abajo: se va solo (los de error duran más y se pueden cerrar)."""
    tipo = "error" if error else "exito"
    page.show_dialog(ft.SnackBar(
        behavior=ft.SnackBarBehavior.FLOATING,
        bgcolor=Colores.SUPERFICIE_ELEVADA,
        show_close_icon=True,
        close_icon_color=Colores.TEXTO_SECUNDARIO,
        duration=ft.Duration(seconds=8 if error else 4),
        content=ft.Row(spacing=Espaciado.MEDIO, controls=[
            ft.Icon(ft.Icons.ERROR_OUTLINE if error else ft.Icons.CHECK_CIRCLE_OUTLINE,
                    color=Colores.ERROR if error else Colores.EXITO),
            ft.Container(expand=True, content=crear_aviso(texto, tipo=tipo)),
        ]),
    ))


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

    def crear_victoria(self, e=None):
        """Ventana "Nueva victoria" (botón + de Inicio y de Victorias).
        Si algo falla, la ventana sigue abierta con lo escrito y el motivo."""
        ctx, page = self.ctx, self.ctx.page
        campo = ft.TextField(label="Resultado concreto", hint_text="Ej. Publicar un carrusel de DIIA",
                             max_length=160, scroll_padding=80, autofocus=True)
        area = ft.Dropdown(label="Área", value="DIIA",
                           options=[ft.DropdownOption(key=c, text=c) for c in CATEGORIAS])
        principal = ft.Checkbox(label="Es una de mis 3 prioridades", value=False)
        error_texto = ft.Text("", color=Colores.ERROR)

        def fallar(mensaje):
            error_texto.value = mensaje
            page.update()

        def guardar(e):
            nombre = (campo.value or "").strip()
            if not nombre:
                fallar("Escribe un resultado concreto.")
                return
            try:
                hoy = ctx.hoy()
                if principal.value:
                    actuales = ctx.repo.consultar_victorias(ctx.usuario_id, hoy, hoy)
                    if sum(1 for v in actuales if v.get("es_prioridad")) >= 3:
                        fallar("Ya tienes 3 prioridades; agrégala como adicional.")
                        return
                nueva = ctx.repo.crear_victoria(usuario_id=ctx.usuario_id, fecha=hoy, titulo=nombre,
                                                categoria=area.value or "Personal",
                                                es_prioridad=bool(principal.value))
            except Exception as error:
                fallar(mensaje_error_datos(error, "No se pudo guardar la victoria."))
                return
            page.pop_dialog()
            ctx.notificar(f"Victoria '{nueva['titulo']}' guardada.")
            ctx.renderizar()

        page.show_dialog(ft.AlertDialog(
            modal=True, scrollable=True, bgcolor=Colores.SUPERFICIE,
            title=ft.Text("Nueva victoria"),
            content=ft.Column(tight=True, controls=[campo, area, principal, error_texto]),
            actions=[ft.TextButton(content="Cancelar", on_click=lambda e: page.pop_dialog()),
                     ft.Button(content="Añadir victoria", on_click=guardar,
                               bgcolor=Colores.PROGRESO, color=Colores.FONDO)],
        ))

    def editar_victoria(self, item_id, titulo):
        ctx, page = self.ctx, self.ctx.page
        campo = ft.TextField(label="Título de la victoria", value=titulo, max_length=160, scroll_padding=80)
        error_texto = ft.Text("", color=Colores.ERROR)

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
