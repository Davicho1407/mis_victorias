from collections import defaultdict
from datetime import datetime, time, timedelta
import asyncio
import os
import flet as ft
from flet_secure_storage import SecureStorage
import flet_notifications as ftn

from config import crear_cliente
from logica import CATEGORIAS, DIAS, contadores, fecha_hoy, periodo_semana, programado, resumen_habitos
from services.autenticacion import ErrorAutenticacion, ServicioAutenticacion
from services.almacen_sesion import AlmacenSesion
from services.recordatorio_diario import RecordatorioDiario
from services.diagnostico_auth import registrar as registrar_auth
from services.errores_datos import mensaje_error_datos
from services.repositorio import Repositorio
from services.repositorio_tareas import RepositorioTareas
from services.repositorio_eventos import RepositorioEventos, ZONA, convertir_instante
from services.repositorio_aprendizaje import RepositorioAprendizaje
from ui.agenda import abrir_formulario, tarjeta_tarea, tarjeta_evento
from ui.aprendizaje import ControladorAprendizaje
from ui.componentes import crear_cabecera, crear_caja
from ui.componentes_avisos import crear_aviso
from ui.componentes_estados import crear_estado_vacio
from ui.habitos_premium import tarjeta_progreso, tarjeta_habito as tarjeta_habito_gestion_premium, datos_semana, seguimiento_semana, resumen_dias
from ui.victorias_premium import fila_victoria, resumen_victorias, tarjeta_area
from ui.semana_premium import tarjeta_semanal, tarjeta_estudio, fila_dia
from logica_aprendizaje import formato_duracion, segundos_por_dia
from ui.carrusel_frases import CarruselFrases
from ui.componentes_victorias import crear_tarjeta_victoria
from ui.diseno_premium import frase_del_dia, saludo_por_hora, fecha_legible, cuadricula_metricas, dos_columnas, pareja_inicio, crear_hero, fila_prioridad, seccion_inicio, fila_habito_inicio, progreso_inicio
from ui.tema import aplicar_tema, Colores, Tipografia, Espaciado

TIEMPO_LIMITE_RESTAURACION = 15

# Pantallas 0-4 tienen pestaña en la barra; Semana se abre desde Hábitos o Victorias.
PANTALLA_HABITOS, PANTALLA_VICTORIAS, PANTALLA_APRENDER, PANTALLA_SEMANA = 2, 3, 4, 5


def main(page: ft.Page):
    page.title = "Mis Victorias · 6.2.4 · Reparación visual"
    aplicar_tema(page)

    db = crear_cliente()
    repo = Repositorio(db)
    repo_tareas = RepositorioTareas(db)
    repo_eventos = RepositorioEventos(db)
    repo_aprendizaje = RepositorioAprendizaje(db)
    auth = ServicioAutenticacion(db)
    # Flet registra el servicio automáticamente en la página activa; el
    # adaptador conserva la referencia durante toda la vida del controlador.
    servicio_seguro = SecureStorage()
    almacen_sesion = AlmacenSesion(servicio_seguro)
    preferencias_recordatorio = ft.SharedPreferences()
    notificaciones_recordatorio = ftn.Notifications()
    recordatorio = RecordatorioDiario(preferencias_recordatorio, notificaciones_recordatorio,
        android=getattr(page, 'platform', None) in (ft.PagePlatform.ANDROID, ft.PagePlatform.ANDROID_TV))
    usuario_id = None
    pantalla = 0
    aviso = ""
    aviso_error = False
    borrador_cierre = None
    campos_cierre = None
    borrador_habito = None
    campos_habito = None
    borrador_victoria = None
    campos_victoria = None
    paginas_agenda = {}
    formularios_inicio = {"victoria": False, "cierre": False}
    formulario_habito_abierto = False
    carrusel_frases = None
    controlador_aprendizaje = None
    pestana_semana = PANTALLA_HABITOS  # pestaña que se ilumina mientras se ve Semana
    tarea_renovacion = None
    detener_renovacion = None

    def hoy():
        return fecha_hoy().isoformat()

    def notificar(texto, error=False):
        nonlocal aviso, aviso_error
        aviso, aviso_error = texto, error

    def consultar_victorias(desde: str, hasta: str):
        return repo.consultar_victorias(
            usuario_id,
            desde,
            hasta
        )

    
    def consultar_habitos(solo_activos=False):
        return repo.consultar_habitos(
            usuario_id, 
            solo_activos=solo_activos
        )

    def consultar_marcas(desde: str, hasta: str):
       return repo.consultar_marcas(
           usuario_id, 
           desde, 
           hasta
        )

    def consultar_cierre():
        return repo.consultar_cierre(
            usuario_id, 
            hoy()
        )

    def caja(titulo, controles):
        return crear_caja(titulo, controles)

    def cabecera(texto):
        return crear_cabecera(texto)

    def cabecera_pantalla(titulo, descripcion):
        return [
            ft.Text("MIS VICTORIAS  ·  AVANCE SERENO", size=Tipografia.AUXILIAR,
                    color=Colores.PROGRESO, weight=Tipografia.PESO_TITULO),
            ft.Text(titulo, size=Tipografia.TITULO_PANTALLA, weight=Tipografia.PESO_TITULO),
            ft.Text(descripcion, color=Colores.TEXTO_SECUNDARIO),
        ]

    def tarjeta_victoria(tarea):
        """Tarjeta simple: muestra el título también fuera del Checkbox."""
        item_id = tarea["id"]
        principal = bool(tarea.get("es_prioridad", False))
        titulo_victoria = str(tarea.get("titulo") or "(Sin título)")
        categoria_victoria = str(tarea.get("categoria") or "Personal")
        return crear_tarjeta_victoria(
            item_id=item_id,
            titulo=titulo_victoria,
            categoria=categoria_victoria,
            completada=bool(tarea.get("completada", False)),
            principal=principal,
            al_cambiar_estado=cambiar_estado_victoria,
            al_cambiar_prioridad=cambiar_prioridad,
            al_editar=editar_victoria,
        )

    def editar_victoria(item_id, titulo):
        campo = ft.TextField(label="Título de la victoria", value=titulo, max_length=160, scroll_padding=80)
        error_texto = ft.Text("", color="#FFB4AB")

        def cancelar(e):
            page.pop_dialog()

        def guardar(e):
            try:
                repo.actualizar_titulo_victoria(usuario_id, item_id, campo.value or "")
            except Exception as error:
                error_texto.value = mensaje_error_datos(error, "No se pudo editar la victoria.")
                page.update()
                return
            page.pop_dialog()
            notificar("Título de la victoria actualizado correctamente.")
            render_app()

        dialogo = ft.AlertDialog(
            modal=True,
            scrollable=True,
            title=ft.Text("Editar victoria"),
            content=ft.Column(controls=[campo, error_texto], tight=True),
            actions=[ft.TextButton(content="Cancelar", on_click=cancelar),
                     ft.Button(content="Guardar", on_click=guardar)],
        )
        page.show_dialog(dialogo)

    
    def cambiar_estado_victoria(
        item_id: str,
        completada: bool
    ):
        try:
            repo.actualizar_estado_victoria(
                usuario_id=usuario_id,
                victoria_id=item_id,
                completada=completada
            )

            notificar("Victoria guardada en Supabase.")

        except Exception as error:
            notificar(
                mensaje_error_datos(error, "No se pudo actualizar la victoria."),
                error=True
            )

        render_app()


    
    def cambiar_prioridad(
        item_id: str,
        nuevo: bool
    ):
        try:
            repo.actualizar_prioridad_victoria(
                usuario_id=usuario_id,
                victoria_id=item_id,
                fecha=hoy(),
                es_prioridad=nuevo
            )

            notificar("Prioridad actualizada correctamente.")

        except Exception as error:
            notificar(
                mensaje_error_datos(error, "No se pudo cambiar la prioridad."),
                True
            )

        render_app()


    
    def cambiar_estado_habito(
        habito_id: str,
        completado: bool
    ):
        try:
            repo.guardar_marca_habito(
                usuario_id=usuario_id,
                habito_id=habito_id,
                fecha=hoy(),
                completado=completado
            )

            mensaje = (
                "Hábito completado correctamente."
                if completado
                else "Marca del hábito eliminada."
            )

            notificar(mensaje)

        except Exception as error:
            notificar(
                mensaje_error_datos(error, "No se pudo actualizar el hábito."),
                True
            )

        render_app()


    def tarjeta_habito(habito, completado):
        return fila_habito_inicio(
            habito["id"], habito["nombre"], habito["categoria"], completado,
            cambiar_estado_habito,
        )

    def vista_hoy():
        nonlocal carrusel_frases
        if carrusel_frases is None or carrusel_frases.usuario != usuario_id:
            carrusel_frases = CarruselFrases(page, usuario_id, render_app)
        nonlocal borrador_cierre, campos_cierre, campos_victoria
        def alternar_formulario(nombre, e):
            formularios_inicio[nombre] = bool(e.control.expanded)

        def ir_agenda(e):
            nonlocal pantalla
            pantalla = 1
            notificar("")
            render_app()

        def completar_tarea(item_id, valor):
            try:
                repo_tareas.completar(usuario_id, item_id, valor)
                notificar("Tarea actualizada correctamente.")
            except Exception as error:
                notificar(mensaje_error_datos(error, "No se pudo actualizar la tarea."), True)
            render_app()

        tareas = consultar_victorias(hoy(), hoy())
        principales = [t for t in tareas if t["es_prioridad"]]
        extras = [t for t in tareas if not t["es_prioridad"]]
        pri_hechas, _ = contadores(principales)
        extras_hechas, _ = contadores(extras)

        rutinas = [
            h for h in consultar_habitos(solo_activos=True)
            if programado(h, fecha_hoy())
        ]
        marcas = consultar_marcas(hoy(), hoy())
        hab_hechos = sum((h["id"], hoy()) in marcas for h in rutinas)
        cierre = consultar_cierre()
        valor_tareas = "Error"
        valor_eventos = "Error"
        try:
            tareas_hoy, tareas_hay_mas = repo_tareas.consultar(usuario_id, fecha=fecha_hoy(), estado=False)
            valor_tareas = str(len(tareas_hoy)) + ("+" if tareas_hay_mas else "")
            contenido_tareas = [ft.Text(f"Pendientes: {len(tareas_hoy)}" + (" o más" if tareas_hay_mas else "")),
                                *[ft.Row(controls=[ft.Checkbox(value=False,
                                    on_change=lambda e, item=t: completar_tarea(item["id"], bool(e.control.value))),
                                    ft.Column(expand=True, spacing=2, controls=[ft.Text(t["titulo"]),
                                        ft.Text(str(t.get("prioridad", "normal")).capitalize(), size=12, color=Colores.TEXTO_SECUNDARIO)])])
                                  for t in tareas_hoy[:3]]] if tareas_hoy else [crear_estado_vacio("No hay tareas pendientes para hoy.")]
        except Exception as error:
            contenido_tareas = [crear_aviso(mensaje_error_datos(error, "No se pudieron consultar las tareas."), tipo="error")]
        try:
            eventos_proximos, eventos_hay_mas = repo_eventos.proximos(usuario_id)
            valor_eventos = str(len(eventos_proximos)) + ("+" if eventos_hay_mas else "")
            if eventos_proximos:
                ev = eventos_proximos[0]
                contenido_evento = [ft.Text(ev["titulo"]), ft.Text(convertir_instante(ev["inicio"]).astimezone(ZONA).strftime("%d/%m/%Y %H:%M")), *([ft.Text(ev["ubicacion"])] if ev.get("ubicacion") else [])]
            else:
                contenido_evento = [crear_estado_vacio("No hay próximos eventos.")]
        except Exception as error:
            contenido_evento = [crear_aviso(mensaje_error_datos(error, "No se pudieron consultar los eventos."), tipo="error")]

        nueva_tarea = ft.TextField(
            label="Resultado concreto",
            hint_text="Ej. Publicar un carrusel de DIIA",
            max_length=160,
            value=borrador_victoria[0] if borrador_victoria else "",
            scroll_padding=80,
        )
        area = ft.Dropdown(
            label="Área",
            value=borrador_victoria[1] if borrador_victoria else "DIIA",
            options=[ft.DropdownOption(key=c, text=c) for c in CATEGORIAS],
        )
        principal = ft.Checkbox(label="Es una de mis 3 prioridades", value=borrador_victoria[2] if borrador_victoria else False)
        campos_victoria = (nueva_tarea, area, principal)

        def crear_victoria(e):
            nonlocal borrador_victoria, campos_victoria
            nombre = (nueva_tarea.value or "").strip()
            if not nombre:
                notificar("Escribe un resultado concreto.", True)
                render_app()
                return
            if principal.value and len(principales) >= 3:
                notificar("Ya tienes 3 prioridades; agrégala como adicional.", True)
                render_app()
                return
            try:
                nueva_victoria = repo.crear_victoria(
                    usuario_id=usuario_id,
                    fecha=hoy(),
                    titulo=nombre,
                    categoria=area.value or "Personal",
                    es_prioridad=bool(principal.value)
                )

                notificar(
                    f"Victoria '{nueva_victoria['titulo']}' guardada."
                )
                borrador_victoria = None
                campos_victoria = None

            except Exception as error:
                notificar(
                    mensaje_error_datos(error, "No se pudo guardar la victoria."),
                    True
                )

            render_app()


        logros = ft.TextField(
            label="¿Qué conseguí hoy?",
            hint_text="Una victoria concreta, incluso si fue pequeña",
            value=borrador_cierre[0] if borrador_cierre is not None else cierre.get("logros", ""),
            multiline=True,
            min_lines=2,
            max_lines=4,
            max_length=2000,
            scroll_padding=80,
        )
        siguiente = ft.TextField(
            label="¿Qué voy a mejorar mañana?",
            hint_text="Escribe un siguiente paso alcanzable",
            value=borrador_cierre[1] if borrador_cierre is not None else cierre.get("siguiente_paso", ""),
            multiline=True,
            min_lines=2,
            max_lines=4,
            max_length=2000,
            scroll_padding=80,
        )
        campos_cierre = (logros, siguiente, (logros.value or "", siguiente.value or ""))

        
        def guardar_cierre(e):
            nonlocal borrador_cierre, campos_cierre
            try:
                cierre_guardado = repo.guardar_cierre(
                    usuario_id=usuario_id,
                    fecha=hoy(),
                    logros=logros.value,
                    siguiente_paso=siguiente.value
                )

                borrador_cierre = None
                campos_cierre = None
                notificar(
                    "Cierre diario guardado correctamente."
                )

            except Exception as error:
                borrador_cierre = (logros.value, siguiente.value)
                notificar(
                    mensaje_error_datos(error, "No se pudo guardar el cierre diario."),
                    True
                )

            render_app()


        return [
            ft.Row(spacing=8, controls=[
                ft.Icon(ft.Icons.LANDSCAPE_OUTLINED, color=Colores.PRIORIDAD, size=26),
                ft.Column(spacing=1, controls=[
                    ft.Text("MIS VICTORIAS", size=Tipografia.AUXILIAR, color=Colores.TEXTO, weight=ft.FontWeight.W_600),
                    ft.Text("AVANCE SERENO", size=12, color=Colores.PROGRESO),
                ]),
            ]),
            ft.Text("Inicio", size=Tipografia.TITULO_PANTALLA, weight=Tipografia.PESO_TITULO),
            ft.Text(f"{saludo_por_hora(datetime.now(ZONA).hour)}  ·  {fecha_legible(fecha_hoy())}", color=Colores.TEXTO_SECUNDARIO),
            dos_columnas(carrusel_frases.construir(),
            caja("Resumen del día", [
                cuadricula_metricas([
                    ("Tareas pendientes", valor_tareas, ft.Icons.CHECK_CIRCLE_OUTLINE, Colores.PROGRESO),
                    ("Hábitos hoy", f"{hab_hechos}/{len(rutinas)}", ft.Icons.REPEAT, Colores.PROGRESO),
                    ("Victorias", str(len(tareas)), ft.Icons.STAR_OUTLINE, Colores.PRIORIDAD),
                    ("Eventos próximos", valor_eventos, ft.Icons.EVENT, Colores.PRIORIDAD),
                ]),
            ])),
            seccion_inicio("Tus 3 prioridades", ft.Icons.TRACK_CHANGES, Colores.PRIORIDAD, [
                ft.Text(f"{pri_hechas}/3 prioridades completadas"),
                progreso_inicio(pri_hechas / 3, Colores.PRIORIDAD, "Prioridades completadas", f"{pri_hechas} de 3"),
                *(fila_prioridad(i, str(t.get("titulo") or "(Sin título)"), str(t.get("categoria") or "Personal"),
                    bool(t.get("completada", False)),
                    lambda e, item=t: cambiar_estado_victoria(item["id"], bool(e.control.value)),
                    lambda e, item=t: cambiar_prioridad(item["id"], False),
                    lambda e, item=t: editar_victoria(item["id"], str(item.get("titulo") or "(Sin título)")))
                  for i, t in enumerate(principales, 1)),
                *([crear_estado_vacio("Selecciona hasta tres resultados importantes para hoy.")]
                  if not principales else []),
            ]),
            pareja_inicio(seccion_inicio("Tareas de hoy", ft.Icons.CHECKLIST, Colores.PROGRESO,
                         [*contenido_tareas, ft.TextButton(content="Ver Agenda", on_click=ir_agenda)]),
                         seccion_inicio("Próximo evento", ft.Icons.EVENT, Colores.PRIORIDAD,
                         [*contenido_evento, ft.TextButton(content="Abrir Agenda", on_click=ir_agenda)])),
            seccion_inicio(f"Hábitos programados hoy · {hab_hechos}/{len(rutinas)}", ft.Icons.REPEAT, Colores.PROGRESO, [
                progreso_inicio((hab_hechos / len(rutinas)) if rutinas else 0,
                                Colores.PROGRESO, "Hábitos completados", f"{hab_hechos} de {len(rutinas)}"),
                *(tarjeta_habito(h, (h["id"], hoy()) in marcas) for h in rutinas),
                *([crear_estado_vacio("Crea tus hábitos recurrentes en la pestaña Hábitos.")]
                  if not rutinas else []),
            ]),
            seccion_inicio(f"Victorias adicionales · {extras_hechas}/{len(extras)}", ft.Icons.STAR_OUTLINE, Colores.PRIORIDAD, [
                *(tarjeta_victoria(t) for t in extras),
                *([crear_estado_vacio("Aún no agregaste victorias adicionales.")]
                  if not extras else []),
            ]),
            dos_columnas(
                ft.ExpansionTile(title="Crear una victoria para hoy", subtitle="Registra un logro de hoy",
                    leading=ft.Icons.ADD_CIRCLE_OUTLINE, bgcolor=Colores.SUPERFICIE,
                    collapsed_bgcolor=Colores.SUPERFICIE, icon_color=Colores.PROGRESO,
                    collapsed_icon_color=Colores.PROGRESO, maintain_state=True,
                    expanded=formularios_inicio["victoria"],
                    on_change=lambda e: alternar_formulario("victoria", e), controls_padding=16,
                    controls=[nueva_tarea, area, principal, ft.Button(content="Añadir victoria", on_click=crear_victoria)]),
                ft.ExpansionTile(title="Cierre diario · 2 minutos", subtitle="Reflexiona y planifica mañana",
                    leading=ft.Icons.EDIT_NOTE, bgcolor=Colores.SUPERFICIE,
                    collapsed_bgcolor=Colores.SUPERFICIE, icon_color=Colores.PROGRESO,
                    collapsed_icon_color=Colores.PROGRESO, maintain_state=True,
                    expanded=formularios_inicio["cierre"],
                    on_change=lambda e: alternar_formulario("cierre", e), controls_padding=16,
                    controls=[logros, siguiente, ft.Button(content="Guardar reflexión", on_click=guardar_cierre)])),
        ]

    def vista_agenda():
        def actualizar(mensaje, error=False):
            notificar(mensaje, error)
            render_app()

        def cambiar_pagina(nombre, delta):
            paginas_agenda[nombre] = max(0, paginas_agenda.get(nombre, 0) + delta)
            render_app()

        def controles_paginas(nombre, mas):
            pagina = paginas_agenda.get(nombre, 0)
            if pagina == 0 and not mas:
                return []
            return [ft.Row(wrap=True, controls=[
                ft.TextButton(content="Anterior", disabled=pagina == 0,
                              on_click=lambda e: cambiar_pagina(nombre, -1)),
                ft.Text(f"Página {pagina + 1}"),
                ft.TextButton(content="Siguiente", disabled=not mas,
                              on_click=lambda e: cambiar_pagina(nombre, 1)),
            ])]

        contenido = [*cabecera_pantalla("Agenda", f"Organiza tus tareas y eventos del día · {fecha_legible(fecha_hoy())}"),
                     ft.Row(wrap=True, controls=[
                         ft.Button(content="Nueva tarea", icon=ft.Icons.ADD, bgcolor=Colores.PROGRESO, color=Colores.FONDO, on_click=lambda e: abrir_formulario(page, usuario_id, repo_tareas, "tarea", actualizar)),
                         ft.Button(content="Nuevo evento", icon=ft.Icons.EVENT, color=Colores.PRIORIDAD, on_click=lambda e: abrir_formulario(page, usuario_id, repo_eventos, "evento", actualizar)),
                     ])]
        hoy_local = fecha_hoy()
        def resumir(consulta):
            try:
                filas, mas = consulta()
                return str(len(filas)) + ("+" if mas else "")
            except Exception:
                return "Error"

        conteo_dia = resumir(lambda: repo_tareas.consultar(usuario_id, fecha=hoy_local, pagina=0))
        conteo_pendientes = resumir(lambda: repo_tareas.consultar(usuario_id, estado=False, fecha=hoy_local, pagina=0))
        conteo_eventos = resumir(lambda: repo_eventos.proximos(usuario_id, pagina=0))
        contenido.append(seccion_inicio("Resumen de Agenda", ft.Icons.CALENDAR_MONTH, Colores.PROGRESO, [
            cuadricula_metricas([
                ("Tareas de hoy", conteo_dia, ft.Icons.CHECKLIST, Colores.PROGRESO),
                ("Pendientes de hoy", conteo_pendientes, ft.Icons.CHECK_CIRCLE_OUTLINE, Colores.PROGRESO),
                ("Eventos próximos", conteo_eventos, ft.Icons.EVENT, Colores.PRIORIDAD),
            ]),
            ft.Text("+ indica que hay más resultados", size=12, color=Colores.TEXTO_SECUNDARIO),
        ]))
        grupos = [
            ("Pendientes de hoy", dict(estado=False, fecha=hoy_local)),
            ("Vencidas", dict(estado=False, antes=hoy_local)),
            ("Próximas", dict(estado=False, despues=hoy_local)),
            ("Sin fecha", dict(estado=False, sin_fecha=True)),
            ("Completadas", dict(estado=True)),
        ]
        tarjetas_grupos = []
        for nombre, filtros in grupos:
            try:
                filas, mas = repo_tareas.consultar(usuario_id, pagina=paginas_agenda.get(nombre, 0), **filtros)
                controles = [tarjeta_tarea(page, usuario_id, repo_tareas, t, actualizar) for t in filas]
                if not filas: controles.append(crear_estado_vacio("Sin tareas."))
                controles.extend(controles_paginas(nombre, mas))
            except Exception as error:
                controles = [crear_aviso(mensaje_error_datos(error, "No se pudieron consultar las tareas."), tipo="error")]
            icono = ft.Icons.ERROR_OUTLINE if nombre == "Vencidas" else ft.Icons.CHECK_CIRCLE_OUTLINE
            tarjetas_grupos.append(seccion_inicio(nombre, icono, Colores.PROGRESO, controles))
        for nombre, consulta in (("Eventos del día", lambda p: repo_eventos.del_dia(usuario_id, hoy_local, pagina=p)),
                                 ("Eventos en curso", lambda p: repo_eventos.en_curso(usuario_id, pagina=p)),
                                 ("Próximos eventos", lambda p: repo_eventos.proximos(usuario_id, pagina=p))):
            try:
                filas, mas = consulta(paginas_agenda.get(nombre, 0))
                controles = [tarjeta_evento(page, usuario_id, repo_eventos, ev, actualizar) for ev in filas]
                if not filas: controles.append(crear_estado_vacio("Sin eventos."))
                controles.extend(controles_paginas(nombre, mas))
            except Exception as error:
                controles = [crear_aviso(mensaje_error_datos(error, "No se pudieron consultar los eventos."), tipo="error")]
            tarjetas_grupos.append(seccion_inicio(nombre, ft.Icons.EVENT, Colores.PRIORIDAD, controles))
        contenido.append(ft.Text("Tareas", size=Tipografia.TITULO_SECCION, weight=Tipografia.PESO_TITULO))
        for indice in range(0, len(grupos), 2):
            contenido.append(dos_columnas(*tarjetas_grupos[indice:min(indice + 2, len(grupos))]))
        contenido.append(ft.Text("Eventos", size=Tipografia.TITULO_SECCION, weight=Tipografia.PESO_TITULO))
        for indice in range(len(grupos), len(tarjetas_grupos), 2):
            contenido.append(dos_columnas(*tarjetas_grupos[indice:indice + 2]))
        return contenido

    def vista_habitos():
        nonlocal campos_habito, formulario_habito_abierto
        habitos = consultar_habitos()
        inicio_semana = fecha_hoy() - timedelta(days=fecha_hoy().weekday())
        marcas_hoy = consultar_marcas(inicio_semana.isoformat(), hoy())
        programados_hoy = [h for h in habitos if h.get("activo") and programado(h, fecha_hoy())]
        completados_hoy = sum((h["id"], hoy()) in marcas_hoy for h in programados_hoy)

        def abrir_creacion(e):
            nonlocal formulario_habito_abierto
            formulario_habito_abierto = bool(e.control.expanded)

        def ir_semana(e):
            nonlocal pantalla, pestana_semana
            pantalla, pestana_semana = PANTALLA_SEMANA, PANTALLA_HABITOS
            notificar("")
            render_app()

        nombre = ft.TextField(
            label="Nuevo hábito recurrente",
            hint_text="Ej. Estudiar Python 25 minutos",
            max_length=160,
            value=borrador_habito[0] if borrador_habito else "",
            scroll_padding=80,
        )
        categoria = ft.Dropdown(
            label="Área",
            value=borrador_habito[1] if borrador_habito else "Estudio",
            options=[ft.DropdownOption(key=c, text=c) for c in CATEGORIAS],
        )
        casillas_dias = [ft.Checkbox(label=etiqueta, value=(numero in borrador_habito[2]) if borrador_habito else True) for numero, etiqueta in DIAS]
        campos_habito = (nombre, categoria, casillas_dias)

        def crear(e):
            nonlocal borrador_habito, campos_habito
            titulo = (nombre.value or "").strip()
            dias = [numero for (numero, _), control in zip(DIAS, casillas_dias) if control.value]
            if not titulo:
                notificar("Escribe un nombre para el hábito.", True)
                render_app()
                return
            if not dias:
                notificar("Marca al menos un día de la semana.", True)
                render_app()
                return
            
            try:
                nuevo_habito = repo.crear_habito(
                    usuario_id=usuario_id,
                    nombre=titulo,
                    categoria=categoria.value or "Personal",
                    dias_semana=dias
                )

                notificar(
                    f"Hábito '{nuevo_habito['nombre']}' "
                    "creado correctamente."
                )
                borrador_habito = None
                campos_habito = None

            except Exception as error:
                notificar(
                    mensaje_error_datos(error, "No se pudo crear el hábito."),
                    True
                )

            render_app()


        
        def cambiar_activo(habito_id, nuevo):
            try:
                habito_actualizado = repo.actualizar_activo_habito(
                    usuario_id=usuario_id,
                    habito_id=habito_id,
                    activo=nuevo
                )

                estado = (
                    "reactivado" if habito_actualizado["activo"]
                    else "pausado"
                )

                notificar(
                    f"Hábito {estado} correctamente."
                )

            except Exception as error:
                notificar(
                    mensaje_error_datos(error, "No se pudo cambiar el hábito."),
                    True
                )

            render_app()

        contenido = [
            *cabecera_pantalla("Hábitos", "La constancia transforma tus días."),
            tarjeta_progreso(completados_hoy, len(programados_hoy)),
            ft.ExpansionTile(title="Mis hábitos", trailing=ft.Text("+ Nuevo", color=Colores.PROGRESO),
                bgcolor=Colores.SUPERFICIE,
                collapsed_bgcolor=Colores.SUPERFICIE, maintain_state=True,
                expanded=formulario_habito_abierto, on_change=abrir_creacion, controls_padding=16,
                controls=[nombre, categoria, ft.Text("Repetir los días:"),
                    ft.Row(controls=casillas_dias, wrap=True), ft.Button(content="Guardar hábito", on_click=crear)]),
        ]

        for habito in habitos:
            activo = bool(habito["activo"])
            dias = resumen_dias(habito["dias_semana"])
            programado_hoy = activo and programado(habito, fecha_hoy())
            contenido.append(tarjeta_habito_gestion_premium(habito, dias, programado_hoy,
                (habito["id"], hoy()) in marcas_hoy, cambiar_estado_habito, cambiar_activo))
        if not habitos:
            contenido.append(crear_estado_vacio("Todavía no hay hábitos. Crea el primero arriba."))
        elif not any(h.get("activo") for h in habitos):
            contenido.append(crear_estado_vacio("No hay hábitos activos. Puedes reactivar uno."))
        contenido.append(seguimiento_semana(datos_semana(habitos, marcas_hoy, fecha_hoy()), ir_semana))
        return contenido

    def vista_areas():
        tareas = consultar_victorias(hoy(), hoy())
        principales = [t for t in tareas if t.get("es_prioridad")]
        adicionales = [t for t in tareas if not t.get("es_prioridad")]
        hechas, total = contadores(tareas)
        hechas_principales, total_principales = contadores(principales)

        def crear_desde_inicio(e):
            nonlocal pantalla
            pantalla = 0
            formularios_inicio["victoria"] = True
            notificar("")
            render_app()

        def ir_semana(e):
            nonlocal pantalla, pestana_semana
            pantalla, pestana_semana = PANTALLA_SEMANA, PANTALLA_VICTORIAS
            notificar("")
            render_app()

        grupos = defaultdict(list)
        for tarea in tareas:
            grupos[tarea["categoria"]].append(tarea)
        contenido = [
            *cabecera_pantalla("Victorias", "Reconoce tus avances de hoy, un paso a la vez."),
            ft.Row(wrap=True, controls=[
                ft.Button(content="+ Nueva victoria", on_click=crear_desde_inicio),
                ft.TextButton(content="Ver Semana", icon=ft.Icons.BAR_CHART, on_click=ir_semana),
            ]),
            resumen_victorias(total, hechas, hechas_principales, total_principales, len(adicionales)),
            seccion_inicio("Tus prioridades", ft.Icons.TRACK_CHANGES, Colores.PRIORIDAD, [
                ft.Text(f"{hechas_principales}/{total_principales} prioridades completadas"),
                progreso_inicio(hechas_principales / total_principales if total_principales else 0,
                    Colores.PRIORIDAD, "Prioridades completadas", f"{hechas_principales} de {total_principales}"),
                *(fila_victoria(t["id"], str(t.get("titulo") or "(Sin título)"), str(t.get("categoria") or "Personal"),
                    bool(t.get("completada", False)), True, cambiar_estado_victoria,
                    cambiar_prioridad, editar_victoria, numero=i)
                  for i, t in enumerate(principales, 1)),
                *([crear_estado_vacio("Todavía no hay prioridades para hoy.")] if not principales else []),
            ]),
            seccion_inicio("Victorias adicionales", ft.Icons.STAR_OUTLINE, Colores.PRIORIDAD, [
                *(fila_victoria(t["id"], str(t.get("titulo") or "(Sin título)"),
                    str(t.get("categoria") or "Personal"), bool(t.get("completada", False)), False,
                    cambiar_estado_victoria, cambiar_prioridad, editar_victoria) for t in adicionales),
                *([crear_estado_vacio("Todavía no hay victorias adicionales.")] if not adicionales else []),
            ]),
        ]
        if not grupos:
            contenido.append(crear_estado_vacio("Crea victorias desde la pestaña Inicio."))
        for categoria in sorted(grupos):
            hechas, total = contadores(grupos[categoria])
            contenido.append(tarjeta_area(categoria, hechas, total))
        contenido.append(ft.Text(
            "Los hábitos recurrentes se configuran en la pestaña Hábitos.",
            color="#AAB7C5", size=12,
        ))
        return contenido

    def vista_aprendizaje():
        nonlocal controlador_aprendizaje
        if controlador_aprendizaje is None or controlador_aprendizaje.usuario != usuario_id:
            controlador_aprendizaje = ControladorAprendizaje(page, usuario_id, repo_aprendizaje, render_app, notificar,
                                                             repo_app=repo)
        return [*cabecera_pantalla("Aprender", "Tu ruta de estudio, un tema a la vez."),
                *controlador_aprendizaje.construir()]

    def vista_semana():
        def volver(e):
            nonlocal pantalla
            pantalla = pestana_semana
            notificar("")
            render_app()

        dias = periodo_semana()
        inicio, fin = dias[0].isoformat(), dias[-1].isoformat()
        tareas = consultar_victorias(inicio, fin)
        habitos = consultar_habitos(solo_activos=True)
        marcas = consultar_marcas(inicio, fin)

        por_fecha = defaultdict(list)
        for tarea in tareas:
            por_fecha[tarea["fecha"]].append(tarea)

        # Horas de estudio (módulo Aprender). Si falla, Semana se muestra igual sin ellas.
        estudio_por_dia = None
        try:
            desde = datetime.combine(dias[0], time.min, ZONA)
            sesiones = repo_aprendizaje.sesiones_entre(usuario_id, desde, desde + timedelta(days=7))
            estudio_por_dia = segundos_por_dia(sesiones, dias[0])
            sesiones_cerradas = sum(1 for s in sesiones if s.get("fin"))
        except Exception:
            pass

        tareas_hechas, tareas_total = contadores(tareas)
        habitos_hechos = 0
        habitos_total = 0
        for dia in dias:
            hechos, total = resumen_habitos(habitos, marcas, dia)
            habitos_hechos += hechos
            habitos_total += total

        contenido = [
            ft.TextButton(content="Volver", icon=ft.Icons.ARROW_BACK, on_click=volver),
            *cabecera_pantalla("Semana", "Tus últimos siete días, incluido hoy"),
            ft.ResponsiveRow(spacing=8, run_spacing=8, controls=[
                ft.Container(col=6, content=tarjeta_semanal("Victorias de la semana", ft.Icons.EMOJI_EVENTS_OUTLINED,
                    tareas_hechas, tareas_total, Colores.PRIORIDAD, "realizadas")),
                ft.Container(col=6, content=tarjeta_semanal("Hábitos de la semana", ft.Icons.REPEAT,
                    habitos_hechos, habitos_total, Colores.PROGRESO, "marcas previstas")),
                ft.Container(col=12, content=tarjeta_estudio(
                    formato_duracion(sum(estudio_por_dia)) if estudio_por_dia is not None else None,
                    ("1 sesión" if sesiones_cerradas == 1 else f"{sesiones_cerradas} sesiones")
                    if estudio_por_dia is not None else None)),
            ]),
        ]

        contenido.append(ft.Text("Día a día", size=Tipografia.TITULO_SECCION,
                                 weight=Tipografia.PESO_TITULO, color=Colores.TEXTO))

        filas_dias = []
        for indice, dia in enumerate(dias):
            hechas, total = contadores(por_fecha[dia.isoformat()])
            hab_hechos, hab_total = resumen_habitos(habitos, marcas, dia)
            estudio = formato_duracion(estudio_por_dia[indice]) if estudio_por_dia is not None else None
            filas_dias.append(fila_dia(dia, (hechas, total), (hab_hechos, hab_total), estudio))
        contenido.append(ft.Container(bgcolor=Colores.SUPERFICIE, border_radius=16, padding=12,
                                      content=ft.Column(spacing=2, controls=filas_dias)))

        contenido.append(ft.Text(
            "El resumen histórico de hábitos utiliza la programación ACTUAL de hábitos "
            "activos. Si pausas un hábito o cambias sus días, las cifras históricas "
            "pueden variar. Las victorias puntuales no cambian.",
            color="#AAB7C5", size=12,
        ))
        return contenido

    def cambiar_pantalla(e):
        nonlocal pantalla
        pantalla = e.control.selected_index
        notificar("")
        render_app()

    cierre_en_curso = False

    async def cerrar_sesion(e):
        nonlocal usuario_id, pantalla, borrador_cierre, campos_cierre, borrador_habito, campos_habito, borrador_victoria, campos_victoria, formulario_habito_abierto, carrusel_frases
        nonlocal controlador_aprendizaje, pestana_semana
        nonlocal cierre_en_curso
        if cierre_en_curso or usuario_id is None:
            return
        cierre_en_curso = True
        if detener_renovacion is not None:
            detener_renovacion.set()
        usuario_id = None
        carrusel_frases = None
        if controlador_aprendizaje is not None:
            controlador_aprendizaje.detener()
        controlador_aprendizaje = None
        pestana_semana = PANTALLA_HABITOS
        pantalla = 0
        borrador_cierre = campos_cierre = None
        borrador_habito = campos_habito = None
        borrador_victoria = campos_victoria = None
        paginas_agenda.clear()
        formularios_inicio.update(victoria=False, cierre=False)
        formulario_habito_abierto = False
        page.navigation_bar = None
        page.clean()
        page.add(ft.SafeArea(content=ft.Column(controls=[ft.ProgressRing(), ft.Text("Cerrando sesión…")])))
        page.update()
        try:
            if recordatorio.android:
                await recordatorio.cancelar()
        except Exception:
            pass  # El contenido del aviso no contiene datos personales.
        limpia, remoto, sdk_limpio = await auth.cerrar_y_limpiar(almacen_sesion)
        cierre_en_curso = False
        if not limpia:
            mostrar_limpieza_pendiente(remoto, sdk_limpio)
            return
        if not sdk_limpio:
            mostrar_cierre_sdk_pendiente()
            return
        notificar("" if remoto else "Se cerró el acceso local, pero no se pudo confirmar la revocación remota.", not remoto)
        render_login()

    def mostrar_cierre_sdk_pendiente():
        page.navigation_bar = None
        page.clean()
        page.add(ft.SafeArea(content=ft.Column(controls=[crear_aviso(
            "No se pudo confirmar el cierre local del cliente. Cierra completamente la aplicación antes de volver a utilizarla.",
            tipo="error")])))
        page.update()

    def mostrar_limpieza_pendiente(remoto, sdk_limpio):
        page.navigation_bar = None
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
                    mostrar_cierre_sdk_pendiente()
                    return
                notificar("" if remoto else "No se pudo confirmar la revocación remota.", not remoto)
                render_login()
            else:
                mostrar_limpieza_pendiente(remoto, sdk_limpio)

        page.clean()
        page.add(ft.SafeArea(content=ft.Column(controls=[
            crear_aviso(mensaje, tipo="error"),
            ft.Button(content="Reintentar limpieza", on_click=reintentar),
        ])))
        page.update()

    async def mantener_sesion(usuario, detener):
        """Tarea retenida por la página; no bloquea el callback del SDK."""
        diagnostico = os.getenv("MIS_VICTORIAS_DIAGNOSTICO_RENOVACION") == "1"
        try:
            while not detener.is_set() and usuario_id == usuario:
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
                        notificar("No se pudo confirmar la renovación. Cierra sesión y vuelve a iniciarla para continuar.", True)
                        render_app()
                        return
                    await cerrar_sesion(None)
                    return
                if diagnostico:
                    verificada = guardada and await auth.verificar_persistencia(almacen_sesion)
                    print(f"AUTH_RENOVACION confirmada={guardada} verificada={verificada}", flush=True)
                    diagnostico = False
                if not guardada and not detener.is_set() and usuario_id == usuario:
                    notificar("No se pudo actualizar la sesión guardada de forma segura. El acceso automático no está disponible.", True)
                    render_app()
                    try:
                        await asyncio.wait_for(detener.wait(), timeout=60)
                        return
                    except asyncio.TimeoutError:
                        pass
        except Exception:
            if not detener.is_set() and usuario_id == usuario:
                notificar("No se pudo mantener la sesión. Cierra sesión y vuelve a intentarlo.", True)
                render_app()

    async def abrir_ajustes(e):
        usuario = usuario_id
        if usuario is None:
            return
        try:
            datos = await recordatorio.leer(usuario)
            permiso = await notificaciones_recordatorio.are_notifications_enabled()
        except Exception:
            notificar("No se pudo consultar la configuración de notificaciones.", True)
            render_app()
            return
        if usuario != usuario_id:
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
            if usuario != usuario_id or e.control.disabled:
                return
            e.control.disabled = True
            page.update()
            try:
                activo = await recordatorio.configurar(usuario, bool(interruptor.value), hora.value or "")
                if usuario != usuario_id:
                    await recordatorio.cancelar()
                    return
                interruptor.value = activo
                estado.value = f"Permiso de notificación: {'permitido' if await notificaciones_recordatorio.are_notifications_enabled() else 'no concedido'}"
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
        page.clean()
        page.add(ft.SafeArea(content=ft.Column(controls=[ft.Text("Ajustes", size=24),
            ft.Text("Recordatorio diario", size=18), interruptor, hora,
            ft.Button(content="Elegir hora", on_click=seleccionar_hora), estado, mensaje,
            ft.Button(content="Guardar", on_click=aplicar),
            ft.Button(content="Volver", on_click=lambda e: render_app())],
            scroll=ft.ScrollMode.AUTO)))
        page.update()

    def render_app():
        nonlocal borrador_cierre, campos_cierre, borrador_habito, campos_habito, borrador_victoria, campos_victoria
        if usuario_id is None:
            render_login()
            return
        if campos_cierre is not None:
            valores = (campos_cierre[0].value or "", campos_cierre[1].value or "")
            if valores != campos_cierre[2]:
                borrador_cierre = valores
            campos_cierre = None
        if campos_habito is not None:
            nombre, categoria, dias = campos_habito
            borrador_habito = (nombre.value or "", categoria.value or "Estudio",
                               [numero for (numero, _), control in zip(DIAS, dias) if control.value])
            campos_habito = None
        if campos_victoria is not None:
            titulo, categoria, principal = campos_victoria
            borrador_victoria = (titulo.value or "", categoria.value or "DIIA", bool(principal.value))
            campos_victoria = None
        page.navigation_bar = ft.NavigationBar(
            selected_index=pantalla if pantalla != PANTALLA_SEMANA else pestana_semana,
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
        if pantalla in (0, 1):
            page.clean()
            page.add(ft.SafeArea(content=ft.Column(controls=[ft.ProgressRing(), ft.Text("Cargando datos…")], expand=True), expand=True))
            page.update()
        try:
            vistas = (vista_hoy, vista_agenda, vista_habitos, vista_areas, vista_aprendizaje, vista_semana)
            contenido = vistas[pantalla]()
        except Exception as error:
            contenido = [crear_aviso(
                mensaje_error_datos(error, "No se pudieron cargar los datos. Inténtalo nuevamente."),
                tipo="error",
                selectable=True,
            )]

        if aviso:
            contenido.insert(
                min(2, len(contenido)),
                crear_aviso(aviso, tipo="error" if aviso_error else "exito"),
            )
        estilo_secundario = {"bgcolor": Colores.SUPERFICIE, "color": Colores.TEXTO_SECUNDARIO} if pantalla == 3 else {}
        contenido.append(ft.Button(content="Actualizar pantalla", on_click=lambda e: render_app(), **estilo_secundario))
        contenido.append(ft.Button(content="Ajustes", on_click=abrir_ajustes, **estilo_secundario))
        contenido.append(ft.Button(content="Cerrar sesión", on_click=cerrar_sesion, **estilo_secundario))

        page.clean()
        page.add(ft.SafeArea(content=ft.Column(controls=[ft.Container(max_width=1100, width=1100,
                           content=ft.Column(controls=contenido, spacing=Espaciado.GRANDE))],
                           expand=True, scroll=ft.ScrollMode.AUTO,
                           horizontal_alignment=ft.CrossAxisAlignment.CENTER), expand=True))
        page.update()

    def render_login(correo_inicial="", clave_inicial=""):
        nonlocal usuario_id
        page.navigation_bar = None
        correo = ft.TextField(label="Correo electrónico", value=correo_inicial, scroll_padding=80)
        clave = ft.TextField(label="Contraseña", value=clave_inicial, password=True, can_reveal_password=True, scroll_padding=80)

        async def entrar(e):
            nonlocal usuario_id
            if e.control.disabled:
                return
            e.control.disabled = True
            page.update()
            try:
                usuario_id, guardada = await auth.iniciar_y_guardar(
                    correo.value or "", clave.value or "", almacen_sesion)
            except ErrorAutenticacion as error:
                if error.categoria == "cancelada":
                    return
                registrar_auth("inicio_sesion", error, error.categoria)
                mensajes = {
                    "campos_vacios": "Ingresa tu correo y contraseña.",
                    "credenciales": "No se pudo iniciar sesión. Verifica tus credenciales.",
                    "conexion": "No se pudo conectar con el servicio. Inténtalo nuevamente.",
                }
                notificar(mensajes.get(error.categoria, "No fue posible completar la operación. Inténtalo nuevamente."), True)
                render_login(correo.value or "", clave.value or "")
                return
            except Exception as error:
                registrar_auth("inicio_sesion", error, "interno_o_servidor")
                notificar("No fue posible completar la operación. Inténtalo nuevamente.", True)
                render_login(correo.value or "", clave.value or "")
                return
            clave.value = ""
            activar_sesion(usuario_id, guardada)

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
        if aviso:
            controles.append(crear_aviso(aviso, tipo="error"))
        page.clean()
        page.add(ft.SafeArea(content=ft.Column(controls=[ft.Container(
            content=ft.Column(controls=controles, spacing=Espaciado.GRANDE),
            bgcolor=Colores.SUPERFICIE, border_radius=16, padding=Espaciado.SECCION,
            max_width=440,
        )], spacing=Espaciado.GRANDE, expand=True, scroll=ft.ScrollMode.AUTO,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER), expand=True))
        page.update()

    def activar_sesion(usuario, guardada):
        nonlocal usuario_id, tarea_renovacion, detener_renovacion
        usuario_id = usuario
        notificar("" if guardada else "No se pudo guardar la sesión de forma segura. El acceso automático no estará disponible.", not guardada)
        render_app()
        async def recuperar_recordatorio():
            try:
                datos = await recordatorio.leer(usuario)
                if usuario_id == usuario and datos["activo"] and recordatorio.android:
                    await recordatorio.configurar(usuario, True, datos["hora"], solicitar_permiso=False)
                    if usuario_id != usuario:
                        await recordatorio.cancelar()
                elif usuario_id == usuario and recordatorio.android:
                    await recordatorio.cancelar()
            except Exception:
                pass
        if recordatorio.android:
            tarea_recordatorio = asyncio.create_task(recuperar_recordatorio())
            tarea_recordatorio.add_done_callback(lambda tarea: None if tarea.cancelled() else tarea.exception())
        if auth.segundos_hasta_renovar() is not None:
            detener_renovacion = asyncio.Event()
            tarea_renovacion = asyncio.create_task(mantener_sesion(usuario_id, detener_renovacion))
            tarea_renovacion.add_done_callback(
                lambda tarea: None if tarea.cancelled() else tarea.exception())

    tarea_inicio = None
    comprobando_inicio = False

    def mostrar_preparacion():
        page.navigation_bar = None
        page.clean()
        page.add(ft.SafeArea(content=ft.Column(controls=[
            ft.Text("MIS VICTORIAS", size=Tipografia.TITULO_PANTALLA,
                    weight=Tipografia.PESO_TITULO, color=Colores.TEXTO),
            ft.Text("Preparando tu espacio…", color=Colores.TEXTO_SECUNDARIO),
            ft.ProgressRing(),
        ], horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=Espaciado.GRANDE)))
        page.update()

    def mostrar_reintento(mensaje):
        async def reintentar(e):
            if e.control.disabled:
                return
            e.control.disabled = True
            await iniciar_restauracion()
        page.navigation_bar = None
        page.clean()
        page.add(ft.SafeArea(content=ft.Column(controls=[
            ft.Text("MIS VICTORIAS", size=Tipografia.TITULO_PANTALLA),
            crear_aviso(mensaje, tipo="error"),
            ft.Button(content="Reintentar", on_click=reintentar),
        ])))
        page.update()

    async def iniciar_restauracion():
        nonlocal tarea_inicio, comprobando_inicio
        if comprobando_inicio:
            return
        comprobando_inicio = True
        mostrar_preparacion()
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
                notificar(mensajes.get(estado, ""), estado in mensajes)
                render_login()
        finally:
            comprobando_inicio = False

    mostrar_preparacion()
    page.run_task(iniciar_restauracion)


if __name__ == "__main__":
    ft.run(main)
