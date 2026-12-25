"""Pantalla Ajustes: recordatorio de cierre, resumen de la mañana y más avisos."""

import flet as ft

from services.avisos_extra import MINUTOS_EVENTO
from services.resumen_manana import validar_hora
from ui.componentes_inicio import tarjeta
from ui.diseno_premium import icono_suave
from ui.tema import Colores


def _selector_hora(page, campo):
    def seleccionar(e):
        def elegida(evento):
            if evento.control.value:
                campo.value = evento.control.value.strftime('%H:%M')
                page.update()
        page.show_dialog(ft.TimePicker(on_change=elegida))
    return seleccionar


def _seccion(icono, color, titulo, descripcion, controles):
    return tarjeta([
        ft.Row(spacing=12, controls=[icono_suave(icono, color, 40), ft.Column(expand=True, spacing=2, controls=[
            ft.Text(titulo, size=16, weight=ft.FontWeight.W_600),
            ft.Text(descripcion, size=12, color=Colores.TEXTO_SECUNDARIO)])]),
        *controles,
    ])


async def mostrar_ajustes(ctx, recordatorio, notificaciones, resumen=None, avisos=None):
    page = ctx.page
    usuario = ctx.usuario_id
    if usuario is None:
        return
    try:
        datos = await recordatorio.leer(usuario)
        datos_resumen = await resumen.leer(usuario) if resumen is not None else None
        datos_avisos = await avisos.leer(usuario) if avisos is not None else None
        permiso = await notificaciones.are_notifications_enabled()
    except Exception:
        ctx.notificar("No se pudo consultar la configuración de notificaciones.", True)
        ctx.renderizar()
        return
    if usuario != ctx.usuario_id:
        return
    estado = ft.Text(f"Permiso de notificación: {'permitido' if permiso else 'no concedido'}")
    hora = ft.TextField(label="Hora (HH:MM)", value=datos['hora'], width=150)

    seleccionar_hora = _selector_hora(page, hora)

    interruptor = ft.Switch(label="Activar recordatorio diario", value=datos['activo'])
    mensaje = ft.Text("En Windows no está disponible la repetición diaria." if not recordatorio.android else "")

    async def guardar(e):
        if usuario != ctx.usuario_id or e.control.disabled:
            return
        e.control.disabled = True
        page.update()
        try:
            activo = await recordatorio.configurar(usuario, bool(interruptor.value), hora.value or "")
            if usuario != ctx.usuario_id:
                await recordatorio.cancelar()
                return
            interruptor.value = activo
            estado.value = f"Permiso de notificación: {'permitido' if await notificaciones.are_notifications_enabled() else 'no concedido'}"
            mensaje.value = "Configuración guardada." if activo or not interruptor.value and not e.control.data else "Permiso denegado."
            if not activo and e.control.data:
                mensaje.value = "Permiso denegado. El recordatorio permanece desactivado."
        except Exception:
            mensaje.value = "No se pudo confirmar el cambio. La programación anterior podría seguir activa; vuelve a intentarlo."
        finally:
            e.control.disabled = False
            page.update()

    async def aplicar(e):
        e.control.data = bool(interruptor.value)
        await guardar(e)

    secciones = [_seccion(ft.Icons.NIGHTS_STAY_OUTLINED, Colores.PRIORIDAD, "Recordatorio de cierre",
                          "Un aviso diario para registrar tus victorias del día.", [
        interruptor, ft.Row(controls=[hora, ft.TextButton(content="Elegir hora", icon=ft.Icons.SCHEDULE,
                                                          on_click=seleccionar_hora)]),
        mensaje, ft.Button(content="Guardar", on_click=aplicar, bgcolor=Colores.PROGRESO, color=Colores.FONDO)])]
    if resumen is not None:
        secciones.append(_seccion_resumen(ctx, resumen, datos_resumen, estado, notificaciones))
    if avisos is not None:
        secciones.append(_seccion_avisos(ctx, avisos, datos_avisos, estado, notificaciones))
    secciones.append(estado)

    page.navigation_bar = None
    page.floating_action_button = None
    page.clean()
    page.add(ft.SafeArea(expand=True, content=ft.Column(scroll=ft.ScrollMode.AUTO, spacing=16, controls=[
        ft.Row(controls=[ft.IconButton(icon=ft.Icons.ARROW_BACK, tooltip="Volver", on_click=lambda e: ctx.renderizar()),
                         ft.Text("Ajustes", size=24, weight=ft.FontWeight.W_700)]),
        *secciones,
    ])))
    page.update()


def _seccion_resumen(ctx, resumen, datos, estado, notificaciones):
    """Resumen de la mañana: interruptor, hora y guardado."""
    page, usuario = ctx.page, ctx.usuario_id
    interruptor = ft.Switch(label="Activar resumen de la mañana", value=datos["activo"])
    hora = ft.TextField(label="Hora (HH:MM)", value=datos["hora"], width=150)
    mensaje = ft.Text("En Windows no está disponible; funciona en el APK de Android." if not resumen.android else "",
                      size=12, color=Colores.TEXTO_SECUNDARIO)

    async def guardar(e):
        if usuario != ctx.usuario_id or e.control.disabled:
            return
        pedido = bool(interruptor.value)
        e.control.disabled = True
        page.update()
        try:
            activo = await resumen.configurar(ctx, pedido, hora.value or "")
            if usuario != ctx.usuario_id:
                await resumen.cancelar()
                return
            interruptor.value = activo
            estado.value = f"Permiso de notificación: {'permitido' if await notificaciones.are_notifications_enabled() else 'no concedido'}"
            if pedido and not activo:
                mensaje.value = "Permiso denegado. El resumen permanece desactivado."
            else:
                mensaje.value = (f"Listo: cada día a las {hora.value} recibirás tu plan." if activo
                                 else "Resumen desactivado.")
        except ValueError as error:
            mensaje.value = str(error)
        except Exception:
            mensaje.value = "No se pudo confirmar el cambio. Revisa tu conexión y vuelve a intentarlo."
        finally:
            e.control.disabled = False
            page.update()

    return _seccion(ft.Icons.WB_SUNNY_OUTLINED, Colores.PROGRESO, "Resumen de la mañana",
                    "Tus tareas de hoy, las vencidas, tus eventos y hábitos en un solo aviso. "
                    "Con la pantalla bloqueada no se muestran los títulos.", [
        interruptor, ft.Row(controls=[hora, ft.TextButton(content="Elegir hora", icon=ft.Icons.SCHEDULE,
                                                          on_click=_selector_hora(page, hora))]),
        mensaje, ft.Button(content="Guardar resumen", on_click=guardar, bgcolor=Colores.PROGRESO, color=Colores.FONDO)])


def _seccion_avisos(ctx, avisos, datos, estado, notificaciones):
    """Más avisos: antes de cada evento, hábitos pendientes y tarjetas de repaso."""
    page, usuario = ctx.page, ctx.usuario_id
    eventos = ft.Switch(label="Antes de cada evento", value=datos["eventos"]["activo"])
    minutos = ft.Dropdown(label="Avisarme", width=170, value=str(datos["eventos"]["minutos"]),
                          options=[ft.DropdownOption(key=str(m), text=f"{m} min antes") for m in MINUTOS_EVENTO])
    habitos = ft.Switch(label="Hábitos pendientes", value=datos["habitos"]["activo"])
    hora_habitos = ft.TextField(label="Hora (HH:MM)", value=datos["habitos"]["hora"], width=150)
    repaso = ft.Switch(label="Tarjetas para repasar", value=datos["repaso"]["activo"])
    hora_repaso = ft.TextField(label="Hora (HH:MM)", value=datos["repaso"]["hora"], width=150)
    mensaje = ft.Text("En Windows no están disponibles; funcionan en el APK de Android." if not avisos.android else "",
                      size=12, color=Colores.TEXTO_SECUNDARIO)

    def nota(texto):
        return ft.Text(texto, size=12, color=Colores.TEXTO_SECUNDARIO)

    async def guardar(e):
        if usuario != ctx.usuario_id or e.control.disabled:
            return
        pedido = {"eventos": {"activo": bool(eventos.value), "minutos": int(minutos.value or 15)},
                  "habitos": {"activo": bool(habitos.value), "hora": hora_habitos.value or ""},
                  "repaso": {"activo": bool(repaso.value), "hora": hora_repaso.value or ""}}
        for tipo in ("habitos", "repaso"):
            if pedido[tipo]["activo"]:
                try:
                    validar_hora(pedido[tipo]["hora"])
                except ValueError as error:
                    mensaje.value = str(error)
                    page.update()
                    return
        e.control.disabled = True
        page.update()
        try:
            quedo = await avisos.configurar(ctx, pedido)
            if usuario != ctx.usuario_id:
                await avisos.cancelar()
                return
            eventos.value, habitos.value, repaso.value = (quedo[t]["activo"] for t in ("eventos", "habitos", "repaso"))
            estado.value = f"Permiso de notificación: {'permitido' if await notificaciones.are_notifications_enabled() else 'no concedido'}"
            pedidos = sum(p["activo"] for p in pedido.values())
            activos = sum(p["activo"] for p in quedo.values())
            if pedidos and not activos:
                mensaje.value = "Permiso denegado. Los avisos permanecen desactivados."
            else:
                mensaje.value = (f"Listo: {activos} aviso{'s' if activos != 1 else ''} activado"
                                 f"{'s' if activos != 1 else ''}." if activos else "Avisos desactivados.")
        except ValueError as error:
            mensaje.value = str(error)
        except Exception:
            mensaje.value = "No se pudo confirmar el cambio. Revisa tu conexión y vuelve a intentarlo."
        finally:
            e.control.disabled = False
            page.update()

    return _seccion(ft.Icons.NOTIFICATIONS_ACTIVE_OUTLINED, Colores.PRIORIDAD, "Más avisos",
                    "Elige qué más quieres que te recuerde la app. Con la pantalla bloqueada no se muestran "
                    "los nombres.", [
        eventos, minutos, nota("Un aviso antes de cada evento de tu Agenda."),
        ft.Divider(color=Colores.SUPERFICIE_ELEVADA),
        habitos, ft.Row(controls=[hora_habitos, ft.TextButton(content="Elegir hora", icon=ft.Icons.SCHEDULE,
                                                              on_click=_selector_hora(page, hora_habitos))]),
        nota("Solo si te falta alguno: si ya los marcaste todos, ese día no hay aviso."),
        ft.Divider(color=Colores.SUPERFICIE_ELEVADA),
        repaso, ft.Row(controls=[hora_repaso, ft.TextButton(content="Elegir hora", icon=ft.Icons.SCHEDULE,
                                                            on_click=_selector_hora(page, hora_repaso))]),
        nota("Solo los días que tengas tarjetas pendientes en Aprender."),
        mensaje, ft.Button(content="Guardar avisos", on_click=guardar, bgcolor=Colores.PROGRESO, color=Colores.FONDO)])
