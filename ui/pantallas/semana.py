"""Pantalla Semana: victorias, hábitos y estudio de los últimos siete días."""

from collections import defaultdict
from datetime import datetime, time, timedelta

import flet as ft

from logica import ZONA, contadores, periodo_semana, resumen_habitos
from logica_aprendizaje import formato_duracion, segundos_por_dia
from ui.pantallas.comunes import cabecera_pantalla
from ui.semana_premium import fila_dia, tarjeta_estudio, tarjeta_semanal
from ui.tema import Colores, Tipografia


class PantallaSemana:
    def __init__(self, ctx):
        self.ctx = ctx

    def construir(self):
        ctx = self.ctx
        repo, usuario_id = ctx.repo, ctx.usuario_id

        def volver(e):
            ctx.ir_a(ctx.pestana_semana)

        dias = periodo_semana()
        inicio, fin = dias[0].isoformat(), dias[-1].isoformat()
        tareas = repo.consultar_victorias(usuario_id, inicio, fin)
        habitos = repo.consultar_habitos(usuario_id, solo_activos=True)
        marcas = repo.consultar_marcas(usuario_id, inicio, fin)

        por_fecha = defaultdict(list)
        for tarea in tareas:
            por_fecha[tarea["fecha"]].append(tarea)

        # Horas de estudio (módulo Aprender). Si falla, Semana se muestra igual sin ellas.
        estudio_por_dia = None
        sesiones_cerradas = 0
        try:
            desde = datetime.combine(dias[0], time.min, ZONA)
            sesiones = ctx.repo_aprendizaje.sesiones_entre(usuario_id, desde, desde + timedelta(days=7))
            estudio_por_dia = segundos_por_dia(sesiones, dias[0])
            sesiones_cerradas = sum(1 for s in sesiones if s.get("fin"))
        except Exception:
            estudio_por_dia = None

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
            ft.Text("Día a día", size=Tipografia.TITULO_SECCION,
                    weight=Tipografia.PESO_TITULO, color=Colores.TEXTO),
        ]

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
            color=Colores.TEXTO_SECUNDARIO, size=12,
        ))
        return contenido
