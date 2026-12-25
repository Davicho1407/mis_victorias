"""Pantallas fuera de la sesión: inicio de sesión, preparación, reintento y
avisos de cierre incompleto. La lógica de la sesión sigue en main.py; aquí
solo se dibuja y se llama a lo que main.py pasa como función."""

import flet as ft

from services.autenticacion import CLAVE_MINIMA, ErrorAutenticacion, validar_clave_nueva
from services.diagnostico_auth import registrar as registrar_auth
from ui.componentes_avisos import crear_aviso
from ui.tema import Colores, Espaciado, Tipografia

MENSAJES_LOGIN = {
    "campos_vacios": "Ingresa tu correo y contraseña.",
    "credenciales": "No se pudo iniciar sesión. Verifica tus credenciales.",
    "conexion": "No se pudo conectar con el servicio. Inténtalo nuevamente.",
    "correo_invalido": "Escribe un correo válido, por ejemplo nombre@correo.com.",
    "clave_corta": f"La contraseña debe tener al menos {CLAVE_MINIMA} caracteres.",
    "claves_distintas": "Las contraseñas no coinciden.",
    "clave_debil": "Esa contraseña es muy fácil de adivinar. Usa una más larga, con letras y números.",
    "limite_correos": "Se enviaron demasiados correos. Espera unos minutos e inténtalo de nuevo.",
    "codigo_invalido": "El código no es válido o ya caducó. Revísalo o pide uno nuevo.",
    "registro_cerrado": "El registro de cuentas nuevas está desactivado por ahora.",
    "ya_registrado": "Ya existe una cuenta con ese correo. Inicia sesión o recupera tu contraseña.",
    "misma_clave": "La nueva contraseña debe ser distinta de la anterior.",
    "correo_sin_confirmar": "Tu correo aún no está confirmado. Te enviamos un código para confirmarlo.",
}
MENSAJE_GENERICO = "No fue posible completar la operación. Inténtalo nuevamente."

# modo → (título, subtítulo)
TITULOS = {
    "entrar": ("Hola de nuevo", "Tres prioridades. Un paso a la vez."),
    "registro": ("Crea tu cuenta", "Empieza a celebrar tus avances, por pequeños que sean."),
    "codigo_registro": ("Confirma tu correo", ""),
    "recuperar": ("Recupera tu contraseña", "Te enviaremos un código a tu correo."),
    "codigo_recuperacion": ("Nueva contraseña", ""),
}


def mostrar_login(ctx, auth, almacen_sesion, al_entrar, correo_inicial="", clave_inicial="",
                  modo="entrar", al_ver_presentacion=None):
    """Pantalla de acceso. ``al_entrar(usuario, guardada)`` activa la sesión.

    modo: "entrar", "registro", "codigo_registro" (confirmar la cuenta con el
    código del correo), "recuperar" o "codigo_recuperacion" (código + nueva clave).
    """
    page = ctx.page
    page.navigation_bar = None
    page.floating_action_button = None

    def campo_clave(etiqueta, valor=""):
        return ft.TextField(label=etiqueta, value=valor, password=True, can_reveal_password=True, scroll_padding=80)

    correo = ft.TextField(label="Correo electrónico", value=correo_inicial, scroll_padding=80,
                          keyboard_type=ft.KeyboardType.EMAIL)
    clave = campo_clave("Nueva contraseña" if modo == "codigo_recuperacion" else "Contraseña",
                        clave_inicial if modo == "entrar" else "")
    confirmacion = campo_clave("Repite la contraseña")
    codigo = ft.TextField(label="Código del correo", hint_text="123456", max_length=8, scroll_padding=80,
                          keyboard_type=ft.KeyboardType.NUMBER, text_align=ft.TextAlign.CENTER,
                          text_size=22)

    def ir(nuevo_modo, conservar_clave=False):
        mostrar_login(ctx, auth, almacen_sesion, al_entrar, correo.value or "",
                      (clave.value or "") if conservar_clave else "", nuevo_modo, al_ver_presentacion)

    def cambiar(nuevo_modo):
        """Enlaces entre pantallas: el aviso de la pantalla anterior ya no aplica."""
        ctx.aviso = ""
        ir(nuevo_modo)

    def fallar(error, etapa, mismo_modo=True):
        if isinstance(error, ErrorAutenticacion):
            if error.categoria == "cancelada":
                return
            registrar_auth(etapa, error, error.categoria)
            ctx.notificar(MENSAJES_LOGIN.get(error.categoria, MENSAJE_GENERICO), True)
        else:
            registrar_auth(etapa, error, "interno_o_servidor")
            ctx.notificar(MENSAJE_GENERICO, True)
        if mismo_modo:
            ir(modo, conservar_clave=modo == "entrar")

    async def ejecutar(e, accion):
        """Desactiva el botón mientras dura la operación (evita dobles envíos)."""
        if e.control.disabled:
            return
        e.control.disabled = True
        page.update()
        await accion()

    async def entrar(e):
        async def accion():
            try:
                ctx.usuario_id, guardada = await auth.iniciar_y_guardar(
                    correo.value or "", clave.value or "", almacen_sesion)
            except ErrorAutenticacion as error:
                if error.categoria == "correo_sin_confirmar":
                    ctx.notificar(MENSAJES_LOGIN["correo_sin_confirmar"], True)
                    try:
                        await auth.reenviar_codigo(correo.value or "")
                    except Exception:
                        pass  # puede pedir otro desde la pantalla del código
                    ir("codigo_registro")
                    return
                fallar(error, "inicio_sesion")
                return
            except Exception as error:
                fallar(error, "inicio_sesion")
                return
            clave.value = ""
            al_entrar(ctx.usuario_id, guardada)
        await ejecutar(e, accion)

    async def crear_cuenta(e):
        async def accion():
            try:
                entra_directo = await auth.registrar(correo.value or "", clave.value or "", confirmacion.value or "")
            except Exception as error:
                fallar(error, "registro")
                return
            if entra_directo:  # el proyecto no exige confirmar el correo
                try:
                    ctx.usuario_id, guardada = await auth.iniciar_y_guardar(
                        correo.value or "", clave.value or "", almacen_sesion)
                except Exception as error:
                    fallar(error, "inicio_sesion", mismo_modo=False)
                    ir("entrar")
                    return
                al_entrar(ctx.usuario_id, guardada)
                return
            ctx.notificar("Cuenta creada. Revisa tu correo: te enviamos un código para confirmarla.")
            ir("codigo_registro")
        await ejecutar(e, accion)

    async def confirmar_codigo(e):
        tipo = "signup" if modo == "codigo_registro" else "recovery"

        async def accion():
            try:
                if tipo == "recovery":
                    validar_clave_nueva(clave.value or "", confirmacion.value or "")
                ctx.usuario_id, guardada = await auth.verificar_y_guardar(
                    correo.value or "", codigo.value or "", tipo, almacen_sesion,
                    nueva_clave=clave.value if tipo == "recovery" else None)
            except Exception as error:
                fallar(error, "verificar_codigo")
                return
            ctx.notificar("¡Correo confirmado! Bienvenido a Mis Victorias." if tipo == "signup"
                          else "Contraseña cambiada. ¡Ya puedes seguir avanzando!")
            al_entrar(ctx.usuario_id, guardada)
        await ejecutar(e, accion)

    async def reenviar(e):
        async def accion():
            try:
                await auth.reenviar_codigo(correo.value or "")
            except Exception as error:
                fallar(error, "reenviar_codigo")
                return
            ctx.notificar("Te enviamos un código nuevo.")
            ir(modo)
        await ejecutar(e, accion)

    async def enviar_recuperacion(e):
        async def accion():
            try:
                await auth.solicitar_recuperacion(correo.value or "")
            except Exception as error:
                fallar(error, "recuperar_clave")
                return
            ctx.notificar("Si el correo tiene una cuenta, te llegará un código en unos minutos.")
            ir("codigo_recuperacion")
        await ejecutar(e, accion)

    def boton_principal(texto, al_pulsar, icono=None):
        return ft.Button(content=texto, icon=icono, on_click=al_pulsar, bgcolor=Colores.PROGRESO,
                         color=Colores.FONDO, height=48,
                         style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=14)))

    def enlace(texto, al_pulsar, color=Colores.PROGRESO):
        return ft.TextButton(content=texto, on_click=al_pulsar, style=ft.ButtonStyle(color=color))

    def nota(texto):
        return ft.Text(texto, size=12, color=Colores.TEXTO_SECUNDARIO)

    titulo, subtitulo = TITULOS[modo]
    correo_visible = (correo.value or "").strip()
    if modo == "codigo_registro":
        subtitulo = f"Escribe el código que enviamos a {correo_visible or 'tu correo'}."
    elif modo == "codigo_recuperacion":
        subtitulo = f"Escribe el código que enviamos a {correo_visible or 'tu correo'} y elige una contraseña nueva."

    if modo == "entrar":
        campos = [correo, clave,
                  ft.Row(alignment=ft.MainAxisAlignment.END, controls=[
                      enlace("¿Olvidaste tu contraseña?", lambda e: cambiar("recuperar"), Colores.TEXTO_SECUNDARIO)]),
                  boton_principal("Iniciar sesión", entrar),
                  ft.Divider(color=Colores.SUPERFICIE_ELEVADA),
                  ft.Row(alignment=ft.MainAxisAlignment.CENTER, wrap=True, spacing=0, controls=[
                      nota("¿No tienes cuenta?"), enlace("Crear cuenta", lambda e: cambiar("registro"))])]
    elif modo == "registro":
        campos = [correo, clave, confirmacion,
                  nota(f"Mínimo {CLAVE_MINIMA} caracteres. Mezcla letras y números para que sea segura."),
                  boton_principal("Crear cuenta", crear_cuenta, ft.Icons.PERSON_ADD_ALT),
                  nota("Te enviaremos un código para confirmar que el correo es tuyo. "
                       "Tus datos son privados: solo tú puedes verlos."),
                  ft.Row(alignment=ft.MainAxisAlignment.CENTER, wrap=True, spacing=0, controls=[
                      nota("¿Ya tienes cuenta?"), enlace("Iniciar sesión", lambda e: cambiar("entrar"))])]
    elif modo == "recuperar":
        campos = [correo, boton_principal("Enviar código", enviar_recuperacion, ft.Icons.MAIL_OUTLINE),
                  enlace("Volver a iniciar sesión", lambda e: cambiar("entrar"))]
    else:
        campos = [codigo]
        if modo == "codigo_recuperacion":
            campos += [clave, confirmacion, nota(f"Mínimo {CLAVE_MINIMA} caracteres.")]
        campos += [boton_principal("Confirmar y entrar" if modo == "codigo_registro" else "Cambiar contraseña y entrar",
                                   confirmar_codigo, ft.Icons.CHECK),
                   nota("¿No te llega? Revisa la carpeta de spam o promociones."),
                   ft.Row(alignment=ft.MainAxisAlignment.CENTER, wrap=True, spacing=0, controls=[
                       enlace("Reenviar código", reenviar if modo == "codigo_registro" else enviar_recuperacion),
                       enlace("Cambiar correo", lambda e: cambiar("registro" if modo == "codigo_registro" else "recuperar"),
                              Colores.TEXTO_SECUNDARIO)])]

    cabecera = [
        ft.Row(spacing=12, controls=[
            ft.Container(width=44, height=44, border_radius=14, alignment=ft.Alignment.CENTER,
                         bgcolor=Colores.PROGRESO_SUAVE,
                         content=ft.Icon(ft.Icons.EMOJI_EVENTS, color=Colores.PRIORIDAD, size=26)),
            ft.Column(spacing=0, controls=[
                ft.Text("MIS VICTORIAS", size=Tipografia.AUXILIAR, weight=Tipografia.PESO_TITULO,
                        color=Colores.TEXTO),
                ft.Text("AVANCE SERENO", size=11, color=Colores.PROGRESO, weight=Tipografia.PESO_TITULO)]),
        ]),
        ft.Text(titulo, size=Tipografia.TITULO_PANTALLA, weight=ft.FontWeight.W_700, color=Colores.TEXTO),
        *([ft.Text(subtitulo, color=Colores.TEXTO_SECUNDARIO)] if subtitulo else []),
    ]
    controles = [*cabecera, *campos]
    if ctx.aviso:
        controles.append(crear_aviso(ctx.aviso, tipo="error" if ctx.aviso_error else "exito"))
    pie = []
    if al_ver_presentacion is not None and modo in ("entrar", "registro"):
        pie.append(ft.TextButton(content="¿Qué es Mis Victorias?", icon=ft.Icons.HELP_OUTLINE,
                                 style=ft.ButtonStyle(color=Colores.TEXTO_SECUNDARIO),
                                 on_click=lambda e: al_ver_presentacion()))
    page.clean()
    page.add(ft.SafeArea(content=ft.Column(controls=[ft.Container(
        content=ft.Column(controls=controles, spacing=Espaciado.GRANDE,
                          horizontal_alignment=ft.CrossAxisAlignment.STRETCH),
        bgcolor=Colores.SUPERFICIE, border_radius=24, padding=Espaciado.SECCION,
        max_width=440,
    ), *pie], spacing=Espaciado.GRANDE, expand=True, scroll=ft.ScrollMode.AUTO,
        alignment=ft.MainAxisAlignment.CENTER,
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
