"""Pantalla Agenda: tareas agrupadas por estado y eventos, con paginación."""

import flet as ft

from logica import fecha_hoy
from services.errores_datos import mensaje_error_datos
from services.paralelo import en_paralelo
from ui.agenda import abrir_formulario, tarjeta_evento, tarjeta_tarea
from ui.componentes_avisos import crear_aviso
from ui.componentes_estados import crear_estado_vacio
from ui.componentes_inicio import tarjeta_cifra
from ui.diseno_premium import crear_pestanas, dos_columnas, fecha_legible, seccion_inicio
from ui.pantallas.comunes import cabecera_pantalla
from ui.tema import Colores


PESTANAS = (("tareas", "Tareas", ft.Icons.CHECKLIST), ("eventos", "Eventos", ft.Icons.EVENT))


class PantallaAgenda:
    def __init__(self, ctx):
        self.ctx = ctx
        self.paginas = {}
        self.pestana = "tareas"

    def reiniciar(self):
        self.paginas.clear()
        self.pestana = "tareas"

    def _actualizar(self, mensaje, error=False):
        self.ctx.notificar(mensaje, error)
        self.ctx.renderizar()

    def boton_flotante(self):
        """Botón + según la pestaña: nueva tarea o nuevo evento."""
        ctx = self.ctx
        tarea = self.pestana == "tareas"
        repo = ctx.repo_tareas if tarea else ctx.repo_eventos
        return ft.FloatingActionButton(
            icon=ft.Icons.ADD, tooltip="Nueva tarea" if tarea else "Nuevo evento",
            bgcolor=Colores.PROGRESO if tarea else Colores.PRIORIDAD, foreground_color=Colores.FONDO,
            shape=ft.RoundedRectangleBorder(radius=20),
            on_click=lambda e: abrir_formulario(ctx.page, ctx.usuario_id, repo,
                                                "tarea" if tarea else "evento", self._actualizar))

    def construir(self):
        ctx, page, paginas = self.ctx, self.ctx.page, self.paginas
        usuario_id, repo_tareas, repo_eventos = ctx.usuario_id, ctx.repo_tareas, ctx.repo_eventos
        actualizar = self._actualizar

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

        contenido = [*cabecera_pantalla("Agenda", f"Organiza tus tareas y eventos del día · {fecha_legible(fecha_hoy())}")]
        hoy_local = fecha_hoy()

        # Solo se consulta la pestaña visible. Los grupos vacíos se ocultan,
        # salvo el principal de cada pestaña (y los que tienen error o página > 0).
        if self.pestana == "tareas":
            grupos = [
                ("Pendientes de hoy", dict(estado=False, fecha=hoy_local)),
                ("Vencidas", dict(estado=False, antes=hoy_local)),
                ("Próximas", dict(estado=False, despues=hoy_local)),
                ("Sin fecha", dict(estado=False, sin_fecha=True)),
                ("Completadas", dict(estado=True)),
            ]
            consultas = [(nombre, lambda p, f=filtros: repo_tareas.consultar(usuario_id, pagina=p, **f))
                         for nombre, filtros in grupos]
            tarjeta = lambda fila: tarjeta_tarea(page, usuario_id, repo_tareas, fila, actualizar)
            vacio, error_texto = "No hay tareas pendientes para hoy.", "No se pudieron consultar las tareas."
        else:
            consultas = [("Eventos del día", lambda p: repo_eventos.del_dia(usuario_id, hoy_local, pagina=p)),
                         ("Eventos en curso", lambda p: repo_eventos.en_curso(usuario_id, pagina=p)),
                         ("Próximos eventos", lambda p: repo_eventos.proximos(usuario_id, pagina=p))]
            tarjeta = lambda fila: tarjeta_evento(page, usuario_id, repo_eventos, fila, actualizar)
            vacio, error_texto = "No hay eventos hoy.", "No se pudieron consultar los eventos."

        # Cifras y grupos, todo a la vez.
        resultados = en_paralelo(
            dia=lambda: repo_tareas.consultar(usuario_id, fecha=hoy_local, pagina=0),
            pendientes=lambda: repo_tareas.consultar(usuario_id, estado=False, fecha=hoy_local, pagina=0),
            proximos=lambda: repo_eventos.proximos(usuario_id, pagina=0),
            **{f"grupo{i}": (lambda c=consulta, n=nombre: c(paginas.get(n, 0)))
               for i, (nombre, consulta) in enumerate(consultas)})

        def resumir(resultado):
            try:
                filas, mas = resultado.valor()
                return str(len(filas)) + ("+" if mas else "")
            except Exception:
                return "Error"

        conteo_dia = resumir(resultados["dia"])
        conteo_pendientes = resumir(resultados["pendientes"])
        conteo_eventos = resumir(resultados["proximos"])
        contenido.append(ft.Row(spacing=10, controls=[
            tarjeta_cifra(ft.Icons.CHECKLIST, Colores.PROGRESO, Colores.PROGRESO_SUAVE, conteo_dia, "Tareas de hoy"),
            tarjeta_cifra(ft.Icons.CHECK_CIRCLE_OUTLINE, Colores.PROGRESO, Colores.PROGRESO_SUAVE,
                          conteo_pendientes, "Pendientes"),
            tarjeta_cifra(ft.Icons.EVENT, Colores.PRIORIDAD, Colores.PRIORIDAD_SUAVE, conteo_eventos, "Próximos eventos"),
        ]))
        if any(c.endswith("+") for c in (conteo_dia, conteo_pendientes, conteo_eventos)):
            contenido.append(ft.Text("+ indica que hay más resultados", size=12, color=Colores.TEXTO_SECUNDARIO))
        def elegir(pestana):
            self.pestana = pestana
            ctx.renderizar()

        contenido.append(crear_pestanas(PESTANAS, self.pestana, elegir))

        secciones = []
        for indice, (nombre, _consulta) in enumerate(consultas):
            pagina = paginas.get(nombre, 0)
            try:
                filas, mas = resultados[f"grupo{indice}"].valor()
                if not filas and pagina == 0 and indice > 0:
                    continue
                controles = [tarjeta(f) for f in filas] or [crear_estado_vacio(vacio)]
                controles.extend(controles_paginas(nombre, mas))
            except Exception as error:
                controles = [crear_aviso(mensaje_error_datos(error, error_texto), tipo="error")]
            if self.pestana == "tareas":
                icono, color = (ft.Icons.ERROR_OUTLINE if nombre == "Vencidas" else ft.Icons.CHECK_CIRCLE_OUTLINE), Colores.PROGRESO
            else:
                icono, color = ft.Icons.EVENT, Colores.PRIORIDAD
            secciones.append(seccion_inicio(nombre, icono, color, controles))
        for indice in range(0, len(secciones), 2):
            contenido.append(dos_columnas(*secciones[indice:indice + 2]))
        return contenido
