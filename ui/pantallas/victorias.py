"""Pantalla Victorias: prioridades y victorias del día agrupadas por área."""

from collections import defaultdict

import flet as ft

from logica import contadores
from ui.componentes_estados import crear_estado_vacio
from ui.diseno_premium import progreso_inicio, seccion_inicio
from ui.pantallas.comunes import cabecera_pantalla
from ui.pantallas.contexto import PANTALLA_INICIO, PANTALLA_SEMANA, PANTALLA_VICTORIAS
from ui.tema import Colores
from ui.victorias_premium import fila_victoria, resumen_victorias, tarjeta_area


class PantallaVictorias:
    def __init__(self, ctx, acciones, inicio):
        self.ctx = ctx
        self.acciones = acciones
        self.inicio = inicio  # "+ Nueva victoria" abre el formulario de Inicio

    def construir(self):
        ctx, acciones, hoy = self.ctx, self.acciones, self.ctx.hoy()
        tareas = ctx.repo.consultar_victorias(ctx.usuario_id, hoy, hoy)
        principales = [t for t in tareas if t.get("es_prioridad")]
        adicionales = [t for t in tareas if not t.get("es_prioridad")]
        hechas, total = contadores(tareas)
        hechas_principales, total_principales = contadores(principales)

        def crear_desde_inicio(e):
            self.inicio.abrir_formulario_victoria()
            ctx.ir_a(PANTALLA_INICIO)

        def ir_semana(e):
            ctx.ir_a(PANTALLA_SEMANA, pestana=PANTALLA_VICTORIAS)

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
                    bool(t.get("completada", False)), True, acciones.cambiar_estado_victoria,
                    acciones.cambiar_prioridad, acciones.editar_victoria, numero=i)
                  for i, t in enumerate(principales, 1)),
                *([crear_estado_vacio("Todavía no hay prioridades para hoy.")] if not principales else []),
            ]),
            seccion_inicio("Victorias adicionales", ft.Icons.STAR_OUTLINE, Colores.PRIORIDAD, [
                *(fila_victoria(t["id"], str(t.get("titulo") or "(Sin título)"),
                    str(t.get("categoria") or "Personal"), bool(t.get("completada", False)), False,
                    acciones.cambiar_estado_victoria, acciones.cambiar_prioridad, acciones.editar_victoria)
                  for t in adicionales),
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
            color=Colores.TEXTO_SECUNDARIO, size=12,
        ))
        return contenido
