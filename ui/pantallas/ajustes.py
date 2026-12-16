"""Pantalla Ajustes: recordatorio diario."""

import flet as ft


async def mostrar_ajustes(ctx, recordatorio, notificaciones):
    page = ctx.page
    usuario = ctx.usuario_id
    if usuario is None:
        return
    try:
        datos = await recordatorio.leer(usuario)
        permiso = await notificaciones.are_notifications_enabled()
    except Exception:
        ctx.notificar("No se pudo consultar la configuración de notificaciones.", True)
        ctx.renderizar()
        return
    if usuario != ctx.usuario_id:
        return
    estado = ft.Text(f"Permiso de notificación: {'permitido' if permiso else 'no concedido'}")
    hora = ft.TextField(label="Hora (HH:MM)", value=datos['hora'], width=150)

    def seleccionar_hora(e):
        def elegida(evento):
            if evento.control.value:
                hora.value = evento.control.value.strftime('%H:%M')
                page.update()
        page.show_dialog(ft.TimePicker(on_change=elegida))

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

    page.navigation_bar = None
    page.floating_action_button = None
    page.clean()
    page.add(ft.SafeArea(content=ft.Column(controls=[ft.Text("Ajustes", size=24),
        ft.Text("Recordatorio diario", size=18), interruptor, hora,
        ft.Button(content="Elegir hora", on_click=seleccionar_hora), estado, mensaje,
        ft.Button(content="Guardar", on_click=aplicar),
        ft.Button(content="Volver", on_click=lambda e: ctx.renderizar())],
        scroll=ft.ScrollMode.AUTO)))
    page.update()
