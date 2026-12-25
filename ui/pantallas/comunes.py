"""Piezas que comparten varias pantallas: la barra superior, los avisos
emergentes, la cabecera y las acciones sobre victorias y hábitos que se usan
desde Inicio, Hábitos y Victorias."""

import flet as ft

from logica import CATEGORIAS
from services.errores_datos import es_error_conexion, mensaje_error_datos
from ui.componentes_avisos import crear_aviso
from ui.componentes_victorias import crear_tarjeta_victoria
from ui.tema import Colores, Espaciado, Tipografia


def cabecera_pantalla(titulo, descripcion):
    """Debajo de la barra superior (que ya muestra el título) solo va la descripción.
    ``titulo`` se conserva en la firma para que cada pantalla diga cuál es."""
    return [ft.Text(descripcion, color=Colores.TEXTO_SECUNDARIO)]


TOOLTIP_CAMPANA = "Lo que necesita tu atención"


def boton_campana(cantidad, urgente, al_abrir, estilo):
    """Campana con el número de pendientes (rojo si hay algo vencido o en curso)."""
    return ft.IconButton(
        icon=ft.Icons.NOTIFICATIONS_ACTIVE if cantidad else ft.Icons.NOTIFICATIONS_NONE,
        tooltip=TOOLTIP_CAMPANA, width=44, height=44,
        icon_color=Colores.PRIORIDAD if cantidad else Colores.TEXTO_SECUNDARIO, style=estilo,
        badge=ft.Badge(label=str(cantidad) if cantidad < 100 else "99+",
                       bgcolor=Colores.ERROR if urgente else Colores.PRIORIDAD,
                       text_color=Colores.FONDO) if cantidad else None,
        on_click=al_abrir)


def barra_superior(titulo, al_actualizar, al_ajustes, al_cerrar_sesion, subtitulo=None, campana=None):
    """Barra fija arriba: marca, título (y subtítulo) de la pantalla, campana, actualizar y menú.
    ``campana`` es (cantidad, urgente, al_abrir) o None para no mostrarla."""
    estilo_boton = ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=14), bgcolor=Colores.SUPERFICIE)
    return ft.Container(
        padding=ft.Padding.only(bottom=Espaciado.PEQUENO),
        content=ft.Row(vertical_alignment=ft.CrossAxisAlignment.START, controls=[
            ft.Column(spacing=2, expand=True, controls=[
                ft.Text("MIS VICTORIAS", size=12, color=Colores.PROGRESO, weight=Tipografia.PESO_TITULO),
                ft.Text(titulo, size=26, weight=ft.FontWeight.W_700),
                *([ft.Text(subtitulo, size=14, color=Colores.TEXTO_SECUNDARIO)] if subtitulo else []),
            ]),
            *([boton_campana(*campana, estilo_boton)] if campana else []),
            ft.IconButton(icon=ft.Icons.REFRESH, tooltip="Actualizar pantalla", width=44, height=44,
                          icon_color=Colores.TEXTO_SECUNDARIO, style=estilo_boton, on_click=al_actualizar),
            ft.PopupMenuButton(icon=ft.Icons.MORE_VERT, tooltip="Más opciones", style=estilo_boton,
                               bgcolor=Colores.SUPERFICIE_ELEVADA, items=[
                ft.PopupMenuItem(content="Ajustes", icon=ft.Icons.SETTINGS_OUTLINED, on_click=al_ajustes),
                ft.PopupMenuItem(content="Cerrar sesión", icon=ft.Icons.LOGOUT, on_click=al_cerrar_sesion),
            ]),
        ]))


ICONOS_ATENCION = {
    "vencida": (ft.Icons.ERROR_OUTLINE, Colores.ERROR),
    "tarea": (ft.Icons.CHECK_CIRCLE_OUTLINE, Colores.PROGRESO),
    "evento": (ft.Icons.EVENT, Colores.PRIORIDAD),
    "habitos": (ft.Icons.REPEAT, Colores.PROGRESO),
    "repaso": (ft.Icons.STYLE_OUTLINED, Colores.PROGRESO),
    "sesion": (ft.Icons.TIMER_OUTLINED, Colores.PRIORIDAD),
    "mas": (ft.Icons.MORE_HORIZ, Colores.TEXTO_SECUNDARIO),
}


def mostrar_atencion(page, elementos, completo, ir_a):
    """Panel inferior con la lista; cada fila lleva a su pantalla."""
    def abrir(pantalla):
        page.pop_dialog()
        ir_a(pantalla)

    filas = []
    for e in elementos:
        icono, color = ICONOS_ATENCION.get(e.tipo, ICONOS_ATENCION["mas"])
        filas.append(ft.ListTile(
            leading=ft.Container(width=36, height=36, border_radius=12, alignment=ft.Alignment.CENTER,
                                 bgcolor=ft.Colors.with_opacity(0.16, color),
                                 content=ft.Icon(icono, color=color, size=18)),
            title=ft.Text(e.titulo, weight=ft.FontWeight.W_600, max_lines=2, overflow=ft.TextOverflow.ELLIPSIS),
            subtitle=ft.Text(e.detalle, size=12, color=Colores.ERROR if e.urgente else Colores.TEXTO_SECUNDARIO),
            trailing=ft.Icon(ft.Icons.CHEVRON_RIGHT, color=Colores.TEXTO_SECUNDARIO),
            content_padding=ft.Padding.symmetric(horizontal=4),
            on_click=lambda ev, p=e.pantalla: abrir(p)))
    if not filas:
        filas.append(ft.Container(padding=ft.Padding.symmetric(vertical=24), content=ft.Column(
            horizontal_alignment=ft.CrossAxisAlignment.CENTER, controls=[
                ft.Icon(ft.Icons.CELEBRATION_OUTLINED, color=Colores.PROGRESO, size=40),
                ft.Text("Todo al día. Nada pendiente por ahora.", color=Colores.TEXTO_SECUNDARIO)])))
    if not completo:
        filas.append(ft.Text("Parte de la información no se pudo cargar. Toca Actualizar para reintentar.",
                             size=12, color=Colores.ERROR))
    page.show_dialog(ft.BottomSheet(
        bgcolor=Colores.SUPERFICIE, show_drag_handle=True, dismissible=True,
        content=ft.Container(padding=ft.Padding.only(left=16, right=16, bottom=24), content=ft.Column(
            tight=True, scroll=ft.ScrollMode.AUTO, spacing=4, controls=[
                ft.Text("Lo que necesita tu atención", size=18, weight=ft.FontWeight.W_700),
                ft.Text("Hoy", size=12, color=Colores.TEXTO_SECUNDARIO),
                *filas,
            ]))))


def pantalla_error(error, al_reintentar):
    """Cuando una pantalla no puede cargar: qué pasó, que nada se perdió y Reintentar."""
    sin_red = es_error_conexion(error)
    return ft.Container(bgcolor=Colores.SUPERFICIE, border_radius=24, padding=24, content=ft.Column(
        horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=12, controls=[
            ft.Icon(ft.Icons.WIFI_OFF if sin_red else ft.Icons.CLOUD_OFF, size=48,
                    color=Colores.PRIORIDAD if sin_red else Colores.ERROR),
            ft.Text("Sin conexión" if sin_red else "Algo no salió bien", size=20, weight=ft.FontWeight.W_700),
            crear_aviso(mensaje_error_datos(error, "No se pudieron cargar los datos. Inténtalo nuevamente."),
                        tipo="error", selectable=True),
            ft.Text("Tus datos guardados están a salvo y lo que estabas escribiendo se conserva.",
                    size=12, color=Colores.TEXTO_SECUNDARIO, text_align=ft.TextAlign.CENTER),
            ft.Button(content="Reintentar", icon=ft.Icons.REFRESH, on_click=al_reintentar,
                      bgcolor=Colores.PROGRESO, color=Colores.FONDO),
        ]))


CELEBRACIONES = {
    "prioridades": (ft.Icons.EMOJI_EVENTS, Colores.PRIORIDAD, "¡Tus 3 prioridades, completadas!",
                    "Hoy cumpliste lo más importante. Eso es una gran victoria."),
    "habitos": (ft.Icons.LOCAL_FIRE_DEPARTMENT, Colores.PROGRESO, "¡Todos tus hábitos de hoy!",
                "La constancia se construye así: un día a la vez."),
}


def mostrar_celebracion(page, tipo, racha=0):
    """Ventana de festejo al completar el día (prioridades o hábitos)."""
    icono, color, titulo, texto = CELEBRACIONES[tipo]
    insignia = ft.Container(
        width=104, height=104, border_radius=52, alignment=ft.Alignment.CENTER,
        gradient=ft.RadialGradient(colors=[ft.Colors.with_opacity(0.45, color), ft.Colors.with_opacity(0.05, color)]),
        scale=0.6, animate_scale=ft.Animation(500, ft.AnimationCurve.ELASTIC_OUT),
        content=ft.Icon(icono, color=color, size=56))
    dialogo = ft.AlertDialog(
        modal=False, bgcolor=Colores.SUPERFICIE, shape=ft.RoundedRectangleBorder(radius=28),
        content=ft.Column(tight=True, horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=12, controls=[
            ft.Text("🎉", size=32),
            insignia,
            ft.Text(titulo, size=20, weight=ft.FontWeight.W_700, text_align=ft.TextAlign.CENTER),
            ft.Text(texto, color=Colores.TEXTO_SECUNDARIO, text_align=ft.TextAlign.CENTER),
            *([ft.Text(f"Racha: 🔥 {racha} día{'s' if racha != 1 else ''} seguidos", color=Colores.PRIORIDAD,
                       weight=ft.FontWeight.W_600)] if racha else []),
        ]),
        actions_alignment=ft.MainAxisAlignment.CENTER,
        actions=[ft.Button(content="¡Seguir así!", bgcolor=color, color=Colores.FONDO,
                           on_click=lambda e: page.pop_dialog())])
    page.show_dialog(dialogo)
    insignia.scale = 1  # la insignia «salta» al aparecer
    try:
        insignia.update()
    except Exception:
        pass  # sin página montada (pruebas)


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

    def eliminar_victoria(self, item_id, titulo):
        ctx, page = self.ctx, self.ctx.page

        def eliminar(e):
            page.pop_dialog()
            try:
                ctx.repo.eliminar_victoria(ctx.usuario_id, item_id)
                ctx.notificar("Victoria eliminada.")
            except Exception as error:
                ctx.notificar(mensaje_error_datos(error, "No se pudo eliminar la victoria."), True)
            ctx.renderizar()

        page.show_dialog(ft.AlertDialog(
            modal=True, bgcolor=Colores.SUPERFICIE, title=ft.Text("Eliminar victoria"),
            content=ft.Text(f"¿Eliminar «{titulo}»? Esta acción no se puede deshacer."),
            actions=[ft.TextButton(content="Cancelar", on_click=lambda e: page.pop_dialog()),
                     ft.Button(content="Eliminar", on_click=eliminar)]))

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
