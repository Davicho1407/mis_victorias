"""Pantallas fuera de la sesión: inicio de sesión, preparación, reintento y
avisos de cierre incompleto. La lógica de la sesión sigue en main.py; aquí
solo se dibuja y se llama a lo que main.py pasa como función."""

import flet as ft

from services.autenticacion import ErrorAutenticacion
from services.diagnostico_auth import registrar as registrar_auth
from ui.componentes_avisos import crear_aviso
from ui.tema import Colores, Espaciado, Tipografia

MENSAJES_LOGIN = {
    "campos_vacios": "Ingresa tu correo y contraseña.",
    "credenciales": "No se pudo iniciar sesión. Verifica tus credenciales.",
    "conexion": "No se pudo conectar con el servicio. Inténtalo nuevamente.",
}


def mostrar_login(ctx, auth, almacen_sesion, al_entrar, correo_inicial="", clave_inicial=""):
    """Formulario de acceso. ``al_entrar(usuario, guardada)`` activa la sesión."""
    page = ctx.page
    page.navigation_bar = None
    page.floating_action_button = None
    correo = ft.TextField(label="Correo electrónico", value=correo_inicial, scroll_padding=80)
    clave = ft.TextField(label="Contraseña", value=clave_inicial, password=True, can_reveal_password=True, scroll_padding=80)

    def repetir():
        mostrar_login(ctx, auth, almacen_sesion, al_entrar, correo.value or "", clave.value or "")

    async def entrar(e):
        if e.control.disabled:
            return
        e.control.disabled = True
        page.update()
        try:
            ctx.usuario_id, guardada = await auth.iniciar_y_guardar(
                correo.value or "", clave.value or "", almacen_sesion)
        except ErrorAutenticacion as error:
            if error.categoria == "cancelada":
                return
            registrar_auth("inicio_sesion", error, error.categoria)
            ctx.notificar(MENSAJES_LOGIN.get(error.categoria, "No fue posible completar la operación. Inténtalo nuevamente."), True)
            repetir()
            return
        except Exception as error:
            registrar_auth("inicio_sesion", error, "interno_o_servidor")
            ctx.notificar("No fue posible completar la operación. Inténtalo nuevamente.", True)
            repetir()
            return
        clave.value = ""
        al_entrar(ctx.usuario_id, guardada)

    controles = [
        ft.Text("MIS VICTORIAS", size=Tipografia.TITULO_PANTALLA,
                weight=Tipografia.PESO_TITULO, color=Colores.TEXTO),
        ft.Text("AVANCE SERENO", size=Tipografia.AUXILIAR,
                color=Colores.PROGRESO, weight=Tipografia.PESO_TITULO),
        ft.Text("Tres prioridades. Un paso a la vez.", color=Colores.TEXTO_SECUNDARIO),
        correo,
        clave,
        ft.Button(content="Iniciar sesión", on_click=entrar,
                  bgcolor=Colores.PROGRESO, color=Colores.FONDO),
    ]
    if ctx.aviso:
        controles.append(crear_aviso(ctx.aviso, tipo="error"))
    page.clean()
    page.add(ft.SafeArea(content=ft.Column(controls=[ft.Container(
        content=ft.Column(controls=controles, spacing=Espaciado.GRANDE),
        bgcolor=Colores.SUPERFICIE, border_radius=16, padding=Espaciado.SECCION,
        max_width=440,
    )], spacing=Espaciado.GRANDE, expand=True, scroll=ft.ScrollMode.AUTO,
        horizontal_alignment=ft.CrossAxisAlignment.CENTER), expand=True))
    page.update()


def mostrar_preparacion(page):
    page.navigation_bar = None
    page.floating_action_button = None
    page.clean()
    page.add(ft.SafeArea(content=ft.Column(controls=[
        ft.Text("MIS VICTORIAS", size=Tipografia.TITULO_PANTALLA,
                weight=Tipografia.PESO_TITULO, color=Colores.TEXTO),
        ft.Text("Preparando tu espacio…", color=Colores.TEXTO_SECUNDARIO),
        ft.ProgressRing(),
    ], horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=Espaciado.GRANDE)))
    page.update()


def mostrar_reintento(page, mensaje, al_reintentar):
    """``al_reintentar`` es una corrutina sin argumentos."""
    async def reintentar(e):
        if e.control.disabled:
            return
        e.control.disabled = True
        await al_reintentar()
    page.navigation_bar = None
    page.floating_action_button = None
    page.clean()
    page.add(ft.SafeArea(content=ft.Column(controls=[
        ft.Text("MIS VICTORIAS", size=Tipografia.TITULO_PANTALLA),
        crear_aviso(mensaje, tipo="error"),
        ft.Button(content="Reintentar", on_click=reintentar),
    ])))
    page.update()


def mostrar_cerrando(page):
    page.navigation_bar = None
    page.floating_action_button = None
    page.clean()
    page.add(ft.SafeArea(content=ft.Column(controls=[ft.ProgressRing(), ft.Text("Cerrando sesión…")])))
    page.update()


def mostrar_cierre_sdk_pendiente(page):
    page.navigation_bar = None
    page.floating_action_button = None
    page.clean()
    page.add(ft.SafeArea(content=ft.Column(controls=[crear_aviso(
        "No se pudo confirmar el cierre local del cliente. Cierra completamente la aplicación antes de volver a utilizarla.",
        tipo="error")])))
    page.update()


def mostrar_limpieza_pendiente(ctx, auth, almacen_sesion, remoto, sdk_limpio, al_terminar):
    """Ofrece reintentar el borrado de la sesión guardada; ``al_terminar`` vuelve al login."""
    page = ctx.page
    page.navigation_bar = None
    page.floating_action_button = None
    mensaje = "No se pudo eliminar la sesión guardada. Reintenta la limpieza antes de iniciar sesión."
    if not remoto:
        mensaje += " Tampoco se pudo confirmar la revocación remota."

    async def reintentar(e):
        if e.control.disabled:
            return
        e.control.disabled = True
        page.update()
        if await auth.reintentar_limpieza(almacen_sesion):
            if not sdk_limpio:
                mostrar_cierre_sdk_pendiente(page)
                return
            ctx.notificar("" if remoto else "No se pudo confirmar la revocación remota.", not remoto)
            al_terminar()
        else:
            mostrar_limpieza_pendiente(ctx, auth, almacen_sesion, remoto, sdk_limpio, al_terminar)

    page.clean()
    page.add(ft.SafeArea(content=ft.Column(controls=[
        crear_aviso(mensaje, tipo="error"),
        ft.Button(content="Reintentar limpieza", on_click=reintentar),
    ])))
    page.update()
