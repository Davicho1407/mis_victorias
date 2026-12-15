"""Pantalla Agenda: tareas agrupadas por estado y eventos, con paginación."""

import flet as ft

from logica import fecha_hoy
from services.errores_datos import mensaje_error_datos
from ui.agenda import abrir_formulario, tarjeta_evento, tarjeta_tarea
from ui.componentes_avisos import crear_aviso
from ui.componentes_estados import crear_estado_vacio
from ui.diseno_premium import cuadricula_metricas, dos_columnas, fecha_legible, seccion_inicio
from ui.pantallas.comunes import cabecera_pantalla
from ui.tema import Colores, Tipografia


class PantallaAgenda:
    def __init__(self, ctx):
        self.ctx = ctx
        self.paginas = {}

    def reiniciar(self):
        self.paginas.clear()

    def construir(self):
        ctx, page, paginas = self.ctx, self.ctx.page, self.paginas
        usuario_id, repo_tareas, repo_eventos = ctx.usuario_id, ctx.repo_tareas, ctx.repo_eventos

        def actualizar(mensaje, error=False):
            ctx.notificar(mensaje, error)
            ctx.renderizar()

        def cambiar_pagina(nombre, delta):
            paginas[nombre] = max(0, paginas.get(nombre, 0) + delta)
            ctx.renderizar()

        def controles_paginas(nombre, mas):
            pagina = paginas.get(nombre, 0)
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
                filas, mas = repo_tareas.consultar(usuario_id, pagina=paginas.get(nombre, 0), **filtros)
                controles = [tarjeta_tarea(page, usuario_id, repo_tareas, t, actualizar) for t in filas]
                if not filas:
                    controles.append(crear_estado_vacio("Sin tareas."))
                controles.extend(controles_paginas(nombre, mas))
            except Exception as error:
                controles = [crear_aviso(mensaje_error_datos(error, "No se pudieron consultar las tareas."), tipo="error")]
            icono = ft.Icons.ERROR_OUTLINE if nombre == "Vencidas" else ft.Icons.CHECK_CIRCLE_OUTLINE
            tarjetas_grupos.append(seccion_inicio(nombre, icono, Colores.PROGRESO, controles))
        for nombre, consulta in (("Eventos del día", lambda p: repo_eventos.del_dia(usuario_id, hoy_local, pagina=p)),
                                 ("Eventos en curso", lambda p: repo_eventos.en_curso(usuario_id, pagina=p)),
                                 ("Próximos eventos", lambda p: repo_eventos.proximos(usuario_id, pagina=p))):
            try:
                filas, mas = consulta(paginas.get(nombre, 0))
                controles = [tarjeta_evento(page, usuario_id, repo_eventos, ev, actualizar) for ev in filas]
                if not filas:
                    controles.append(crear_estado_vacio("Sin eventos."))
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
