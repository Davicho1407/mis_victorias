"""Arranque de Mis Victorias: crea los servicios, coordina la sesión y la
navegación. Cada pantalla vive en su propio módulo dentro de ui/pantallas/."""

import asyncio
import os
import flet as ft
from flet_secure_storage import SecureStorage
import flet_notifications as ftn

from config import crear_cliente
from services.autenticacion import ErrorAutenticacion, ServicioAutenticacion
from services.almacen_sesion import AlmacenSesion
from services.atencion import Atencion, cantidad
from services.bienvenida import Bienvenida
from services.presentacion import Presentacion
from services.recordatorio_diario import RecordatorioDiario
from services.avisos_extra import CARGA_HABITOS, CARGA_REPASO, AvisosExtra
from services.resumen_manana import CARGA_AGENDA, ResumenManana
from services.repositorio import Repositorio
from services.repositorio_tareas import RepositorioTareas
from services.repositorio_eventos import RepositorioEventos
from services.repositorio_aprendizaje import RepositorioAprendizaje
from ui.pantallas import acceso
from ui.pantallas.agenda import PantallaAgenda
from ui.pantallas.ajustes import mostrar_ajustes
from ui.pantallas.bienvenida import mostrar_bienvenida
from ui.pantallas.presentacion import mostrar_presentacion
from ui.pantallas.aprender import PantallaAprender
from ui.pantallas.comunes import (Acciones, barra_superior, mostrar_atencion, mostrar_aviso,
                                  mostrar_celebracion, pantalla_error)
from ui.pantallas.contexto import (PANTALLA_AGENDA, PANTALLA_APRENDER, PANTALLA_HABITOS, PANTALLA_INICIO,
                                   PANTALLA_SEMANA, Contexto)
from ui.pantallas.habitos import PantallaHabitos
from ui.pantallas.inicio import PantallaInicio
from ui.pantallas.semana import PantallaSemana
from ui.pantallas.victorias import PantallaVictorias
from ui.tema import aplicar_tema, Colores, Espaciado

TIEMPO_LIMITE_RESTAURACION = 15

# Título de la barra superior de cada pantalla, en el orden de ``pantallas``.
TITULOS = ("Inicio", "Agenda", "Hábitos", "Victorias", "Aprender", "Semana")


def main(page: ft.Page):
    page.title = "Mis Victorias · 6.2.4 · Reparación visual"
    aplicar_tema(page)

    db = crear_cliente()
    ctx = Contexto(page, Repositorio(db), RepositorioTareas(db), RepositorioEventos(db),
                   RepositorioAprendizaje(db))
    auth = ServicioAutenticacion(db)
    # Flet registra el servicio automáticamente en la página activa; el
    # adaptador conserva la referencia durante toda la vida del controlador.
    servicio_seguro = SecureStorage()
    almacen_sesion = AlmacenSesion(servicio_seguro)
    preferencias_recordatorio = ft.SharedPreferences()
    ctx.preferencias = preferencias_recordatorio
    notificaciones_recordatorio = ftn.Notifications()
    recordatorio = RecordatorioDiario(preferencias_recordatorio, notificaciones_recordatorio,
        android=getattr(page, 'platform', None) in (ft.PagePlatform.ANDROID, ft.PagePlatform.ANDROID_TV))
    resumen = ResumenManana(preferencias_recordatorio, notificaciones_recordatorio, android=recordatorio.android)
    avisos_extra = AvisosExtra(preferencias_recordatorio, notificaciones_recordatorio, android=recordatorio.android)
    atencion = Atencion()
    bienvenida = Bienvenida(preferencias_recordatorio)
    presentacion = Presentacion(preferencias_recordatorio)
    # Cualquier cambio guardado (aviso de éxito) hace que la campana vuelva a consultar.
    ctx.al_cambiar_datos = atencion.invalidar

    def al_tocar_aviso(e):
        """Cada aviso abre su pantalla: Agenda, Hábitos o el Repaso de Aprender."""
        carga = getattr(e, "payload", None)
        destino = {CARGA_AGENDA: PANTALLA_AGENDA, CARGA_HABITOS: PANTALLA_HABITOS,
                   CARGA_REPASO: PANTALLA_APRENDER}.get(carga)
        if destino is None:
            return
        if carga == CARGA_REPASO:
            if aprender.controlador is not None:
                aprender.controlador.seccion = "repaso"
            else:
                aprender.seccion_pendiente = "repaso"
        if ctx.usuario_id is None:
            ctx.pantalla = destino  # se abrirá al entrar
        else:
            ctx.ir_a(destino)
    notificaciones_recordatorio.on_tap = al_tocar_aviso

    def lanzar(corrutina):
        """Tarea en segundo plano cuyos errores no interrumpen la app."""
        tarea = asyncio.create_task(corrutina)
        tarea.add_done_callback(lambda t: None if t.cancelled() else t.exception())
        return tarea

    acciones = Acciones(ctx)
    inicio = PantallaInicio(ctx, acciones)
    habitos = PantallaHabitos(ctx, acciones)
    agenda = PantallaAgenda(ctx)
    aprender = PantallaAprender(ctx)
    # En el orden de la barra inferior; Semana (índice 5) no tiene pestaña.
    pantallas = (inicio, agenda, habitos, PantallaVictorias(ctx, acciones), aprender,
                 PantallaSemana(ctx))
    con_borradores = (inicio,)
    con_estado = (inicio, habitos, agenda, aprender)

    tarea_renovacion = None
    detener_renovacion = None

    def cambiar_pantalla(e):
        ctx.ir_a(e.control.selected_index)

    def render_login(correo_inicial="", clave_inicial="", modo="entrar"):
        acceso.mostrar_login(ctx, auth, almacen_sesion, activar_sesion, correo_inicial, clave_inicial,
                             modo=modo, al_ver_presentacion=ver_presentacion)

    def ver_presentacion():
        ctx.aviso = ""
        mostrar_presentacion(page, lambda destino: render_login(modo=destino))

    async def abrir_acceso():
        """Sin sesión: la primera vez en este dispositivo, la presentación; luego, el acceso."""
        try:
            vista = await asyncio.wait_for(presentacion.vista(), 3)
        except Exception:
            vista = True  # sin almacén disponible, directo al acceso
        if vista or ctx.usuario_id is not None:
            render_login()
            return

        def al_terminar(destino):
            lanzar(presentacion.marcar())
            render_login(modo=destino)
        mostrar_presentacion(page, al_terminar)

    cierre_en_curso = False

    async def cerrar_sesion(e):
        nonlocal cierre_en_curso
        if cierre_en_curso or ctx.usuario_id is None:
            return
        cierre_en_curso = True
        if detener_renovacion is not None:
            detener_renovacion.set()
        ctx.usuario_id = None
        for pantalla in con_estado:
            pantalla.reiniciar()
        ctx.pantalla = PANTALLA_INICIO
        ctx.pestana_semana = PANTALLA_HABITOS
        ctx.reiniciar_progreso()
        acceso.mostrar_cerrando(page)
        atencion.invalidar()
        try:
            if recordatorio.android:
                await recordatorio.cancelar()
        except Exception:
            pass  # El contenido del aviso no contiene datos personales.
        try:
            if resumen.android:
                await resumen.cancelar()  # este sí lleva títulos de tareas: se borra al salir
            if avisos_extra.android:
                await avisos_extra.cancelar()
        except Exception:
            pass
        limpia, remoto, sdk_limpio = await auth.cerrar_y_limpiar(almacen_sesion)
        cierre_en_curso = False
        if not limpia:
            acceso.mostrar_limpieza_pendiente(ctx, auth, almacen_sesion, remoto, sdk_limpio, render_login)
            return
        if not sdk_limpio:
            acceso.mostrar_cierre_sdk_pendiente(page)
            return
        ctx.notificar("" if remoto else "Se cerró el acceso local, pero no se pudo confirmar la revocación remota.", not remoto)
        render_login()

    async def mantener_sesion(usuario, detener):
        """Tarea retenida por la página; no bloquea el callback del SDK."""
        diagnostico = os.getenv("MIS_VICTORIAS_DIAGNOSTICO_RENOVACION") == "1"
        try:
            while not detener.is_set() and ctx.usuario_id == usuario:
                espera = auth.segundos_hasta_renovar()
                if espera is None:
                    return
                if diagnostico:
                    espera = 0
                try:
                    await asyncio.wait_for(detener.wait(), timeout=max(0.1, espera))
                    return
                except asyncio.TimeoutError:
                    pass
                try:
                    guardada = await auth.renovar(almacen_sesion)
                except ErrorAutenticacion as error:
                    if diagnostico:
                        print("AUTH_RENOVACION confirmada=False verificada=False", flush=True)
                        diagnostico = False
                    if error.categoria == "cancelada" or detener.is_set():
                        return
                    if error.categoria in ("conexion", "renovacion_incierta"):
                        ctx.notificar("No se pudo confirmar la renovación. Cierra sesión y vuelve a iniciarla para continuar.", True)
                        render_app()
                        return
                    await cerrar_sesion(None)
                    return
                if diagnostico:
                    verificada = guardada and await auth.verificar_persistencia(almacen_sesion)
                    print(f"AUTH_RENOVACION confirmada={guardada} verificada={verificada}", flush=True)
                    diagnostico = False
                if not guardada and not detener.is_set() and ctx.usuario_id == usuario:
                    ctx.notificar("No se pudo actualizar la sesión guardada de forma segura. El acceso automático no está disponible.", True)
                    render_app()
                    try:
                        await asyncio.wait_for(detener.wait(), timeout=60)
                        return
                    except asyncio.TimeoutError:
                        pass
        except Exception:
            if not detener.is_set() and ctx.usuario_id == usuario:
                ctx.notificar("No se pudo mantener la sesión. Cierra sesión y vuelve a intentarlo.", True)
                render_app()

    async def abrir_ajustes(e):
        await mostrar_ajustes(ctx, recordatorio, notificaciones_recordatorio, resumen, avisos_extra)

    indicador = None  # barra fina de carga de la vista actual

    def render_app():
        nonlocal indicador
        if ctx.usuario_id is None:
            render_login()
            return
        if indicador is not None:
            # Mientras llegan los datos, la vista anterior muestra la barra de carga.
            indicador.visible = True
            try:
                page.update()
            except Exception:
                pass
        for pantalla in con_borradores:
            pantalla.guardar_borradores()
        actual = ctx.pantalla
        page.navigation_bar = ft.NavigationBar(
            selected_index=actual if actual != PANTALLA_SEMANA else ctx.pestana_semana,
            max_width=1100,
            bgcolor=Colores.SUPERFICIE,
            indicator_color=Colores.PROGRESO,
            destinations=[
                ft.NavigationBarDestination(icon=ft.Icons.HOME, label="Inicio"),
                ft.NavigationBarDestination(icon=ft.Icons.CALENDAR_MONTH, label="Agenda"),
                ft.NavigationBarDestination(icon=ft.Icons.REPEAT, label="Hábitos"),
                ft.NavigationBarDestination(icon=ft.Icons.GRID_VIEW, label="Victorias"),
                ft.NavigationBarDestination(icon=ft.Icons.SCHOOL_OUTLINED, label="Aprender"),
            ],
            on_change=cambiar_pantalla,
        )
        try:
            contenido = pantallas[actual].construir()
        except Exception as error:
            contenido = [pantalla_error(error, lambda e: actualizar_todo(e))]

        # El aviso se muestra una sola vez, como mensaje emergente.
        aviso, aviso_error = ctx.aviso, ctx.aviso_error
        ctx.notificar("")

        vista = pantallas[actual]
        titulo, subtitulo = vista.encabezado() if hasattr(vista, "encabezado") else (TITULOS[actual], None)
        elementos, completo, recien = atencion.obtener(ctx)
        campana = (cantidad(elementos), any(x.urgente for x in elementos),
                   lambda e: mostrar_atencion(page, elementos, completo, ctx.ir_a))
        if recien and resumen.android:
            lanzar(resumen.actualizar(ctx))  # los datos cambiaron: reprograma el resumen
        if recien and avisos_extra.android:
            lanzar(avisos_extra.actualizar(ctx))  # y los demás avisos (p. ej. hábitos ya hechos)

        barra = barra_superior(titulo, actualizar_todo, abrir_ajustes, cerrar_sesion, subtitulo, campana)
        page.floating_action_button = vista.boton_flotante() if hasattr(vista, "boton_flotante") else None
        indicador = ft.ProgressBar(height=3, color=Colores.PROGRESO, bgcolor=ft.Colors.TRANSPARENT, visible=False)
        page.clean()
        page.add(ft.SafeArea(expand=True, content=ft.Column(
            expand=True, horizontal_alignment=ft.CrossAxisAlignment.CENTER, controls=[
                ft.Container(max_width=1100, width=1100, content=barra),
                ft.Container(max_width=1100, width=1100, height=3, content=indicador),
                ft.Column(expand=True, scroll=ft.ScrollMode.AUTO,
                          horizontal_alignment=ft.CrossAxisAlignment.CENTER, controls=[
                    ft.Container(max_width=1100, width=1100,
                                 # Con botón flotante se deja sitio para que no tape lo último.
                                 padding=ft.Padding.only(top=Espaciado.PEQUENO,
                                                         bottom=96 if page.floating_action_button else Espaciado.SECCION),
                                 content=ft.Column(controls=contenido, spacing=Espaciado.GRANDE)),
                ]),
            ])))
        page.update()
        if ctx.celebracion:
            # Acaba de completarse el día: el festejo sustituye al aviso de éxito.
            tipo, racha = ctx.celebracion
            ctx.celebracion = None
            mostrar_celebracion(page, tipo, racha)
        elif aviso:
            mostrar_aviso(page, aviso, aviso_error)

    def actualizar_todo(e=None):
        atencion.invalidar()
        render_app()

    ctx.render = render_app

    def activar_sesion(usuario, guardada):
        nonlocal tarea_renovacion, detener_renovacion
        ctx.usuario_id = usuario
        atencion.invalidar()
        ctx.notificar("" if guardada else "No se pudo guardar la sesión de forma segura. El acceso automático no estará disponible.", not guardada)
        render_app()

        async def recuperar_recordatorio():
            try:
                datos = await recordatorio.leer(usuario)
                if ctx.usuario_id == usuario and datos["activo"] and recordatorio.android:
                    await recordatorio.configurar(usuario, True, datos["hora"], solicitar_permiso=False)
                    if ctx.usuario_id != usuario:
                        await recordatorio.cancelar()
                elif ctx.usuario_id == usuario and recordatorio.android:
                    await recordatorio.cancelar()
            except Exception:
                pass
        async def comprobar_bienvenida():
            """La primera vez en este dispositivo se muestra la bienvenida, salvo a
            quien ya tiene hábitos (entonces solo se recuerda como vista)."""
            try:
                if await asyncio.wait_for(bienvenida.vista(usuario), 5) or ctx.usuario_id != usuario:
                    return
                if ctx.repo.consultar_habitos(usuario, solo_activos=False):
                    await bienvenida.marcar(usuario)
                    return
            except Exception:
                return  # sin preferencias disponibles, mejor no insistir

            def al_terminar(accion):
                lanzar(bienvenida.marcar(usuario))
                if accion == "habito" and ctx.usuario_id == usuario:
                    ctx.ir_a(PANTALLA_HABITOS)
                    habitos.crear_habito()
            if ctx.usuario_id == usuario:
                mostrar_bienvenida(page, al_terminar)
        lanzar(comprobar_bienvenida())

        if recordatorio.android:
            tarea_recordatorio = asyncio.create_task(recuperar_recordatorio())
            tarea_recordatorio.add_done_callback(lambda tarea: None if tarea.cancelled() else tarea.exception())
        if auth.segundos_hasta_renovar() is not None:
            detener_renovacion = asyncio.Event()
            tarea_renovacion = asyncio.create_task(mantener_sesion(ctx.usuario_id, detener_renovacion))
            tarea_renovacion.add_done_callback(
                lambda tarea: None if tarea.cancelled() else tarea.exception())

    tarea_inicio = None
    comprobando_inicio = False

    def mostrar_reintento(mensaje):
        acceso.mostrar_reintento(page, mensaje, iniciar_restauracion)

    async def iniciar_restauracion():
        nonlocal tarea_inicio, comprobando_inicio
        if comprobando_inicio:
            return
        comprobando_inicio = True
        acceso.mostrar_preparacion(page)
        try:
            if tarea_inicio is None:
                tarea_inicio = asyncio.create_task(auth.restaurar(almacen_sesion))
                tarea_inicio.add_done_callback(
                    lambda tarea: None if tarea.cancelled() else tarea.exception())
            try:
                estado, usuario, guardada = await asyncio.wait_for(asyncio.shield(tarea_inicio), timeout=TIEMPO_LIMITE_RESTAURACION)
                tarea_inicio = None
            except asyncio.TimeoutError:
                mostrar_reintento("La comprobación está tardando. Reintenta cuando tengas conexión.")
                return
            except ErrorAutenticacion as error:
                tarea_inicio = None
                if error.categoria == "cancelada":
                    return
                mostrar_reintento("No se pudo comprobar la sesión. Inténtalo de nuevo.")
                return
            except Exception:
                tarea_inicio = None
                mostrar_reintento("No se pudo comprobar la sesión. Inténtalo de nuevo.")
                return
            if estado == "activa":
                activar_sesion(usuario, guardada)
            elif estado in ("conexion", "almacen"):
                mostrar_reintento("No se pudo comprobar la sesión. Revisa la conexión o el almacenamiento e inténtalo de nuevo.")
            else:
                mensajes = {
                    "renovacion_pendiente": "No se pudo confirmar la sesión anterior. Inicia sesión nuevamente.",
                    "incierta": "No se pudo confirmar la renovación. Inicia sesión nuevamente.",
                    "corrupta": "No se pudo leer la sesión anterior. Inicia sesión nuevamente.",
                    "revocada": "La sesión anterior ya no está disponible. Inicia sesión nuevamente.",
                }
                ctx.notificar(mensajes.get(estado, ""), estado in mensajes)
                if estado in mensajes:
                    render_login()
                else:
                    await abrir_acceso()
        finally:
            comprobando_inicio = False

    acceso.mostrar_preparacion(page)
    page.run_task(iniciar_restauracion)


if __name__ == "__main__":
    ft.run(main)
