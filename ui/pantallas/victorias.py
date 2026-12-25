"""Pantalla Victorias: prioridades y victorias del día agrupadas por área."""

from collections import defaultdict

import flet as ft

from logica import contadores
from ui.componentes_estados import crear_estado_vacio
from ui.componentes_inicio import barra_tramos
from ui.diseno_premium import seccion_inicio
from ui.pantallas.comunes import cabecera_pantalla
from ui.pantallas.contexto import PANTALLA_SEMANA, PANTALLA_VICTORIAS
from ui.tema import Colores
from ui.victorias_premium import fila_victoria, resumen_victorias, tarjeta_area


class PantallaVictorias:
    def __init__(self, ctx, acciones):
        self.ctx = ctx
        self.acciones = acciones

    def boton_flotante(self):
        return ft.FloatingActionButton(icon=ft.Icons.ADD, tooltip="Nueva victoria",
                                       bgcolor=Colores.PROGRESO, foreground_color=Colores.FONDO,
                                       shape=ft.RoundedRectangleBorder(radius=20),
                                       on_click=self.acciones.crear_victoria)

    def construir(self):
        ctx, acciones, hoy = self.ctx, self.acciones, self.ctx.hoy()
        tareas = ctx.repo.consultar_victorias(ctx.usuario_id, hoy, hoy)
        principales = [t for t in tareas if t.get("es_prioridad")]
        adicionales = [t for t in tareas if not t.get("es_prioridad")]
        hechas, total = contadores(tareas)
        hechas_principales, total_principales = contadores(principales)
        ctx.registrar_progreso("prioridades", hechas_principales, 3)

        def ir_semana(e):
            ctx.ir_a(PANTALLA_SEMANA, pestana=PANTALLA_VICTORIAS)

        grupos = defaultdict(list)
        for tarea in tareas:
            grupos[tarea["categoria"]].append(tarea)
        contenido = [
            *cabecera_pantalla("Victorias", "Reconoce tus avances de hoy, un paso a la vez."),
            resumen_victorias(total, hechas, hechas_principales, total_principales, len(adicionales)),
            seccion_inicio("Tus prioridades", ft.Icons.TRACK_CHANGES, Colores.PRIORIDAD, [
                ft.Text(f"{hechas_principales}/{total_principales} prioridades completadas",
                        size=13, color=Colores.TEXTO_SECUNDARIO),
                barra_tramos(hechas_principales, max(total_principales, 3), Colores.PRIORIDAD),
                *(fila_victoria(t["id"], str(t.get("titulo") or "(Sin título)"), str(t.get("categoria") or "Personal"),
                    bool(t.get("completada", False)), True, acciones.cambiar_estado_victoria,
                    acciones.cambiar_prioridad, acciones.editar_victoria, numero=i,
                    al_eliminar=acciones.eliminar_victoria)
                  for i, t in enumerate(principales, 1)),
                *([crear_estado_vacio("Todavía no hay prioridades para hoy.")] if not principales else []),
            ]),
            seccion_inicio("Victorias adicionales", ft.Icons.STAR_OUTLINE, Colores.PRIORIDAD, [
                *(fila_victoria(t["id"], str(t.get("titulo") or "(Sin título)"),
                    str(t.get("categoria") or "Personal"), bool(t.get("completada", False)), False,
                    acciones.cambiar_estado_victoria, acciones.cambiar_prioridad, acciones.editar_victoria,
                    al_eliminar=acciones.eliminar_victoria)
                  for t in adicionales),
                *([crear_estado_vacio("Todavía no hay victorias adicionales.")] if not adicionales else []),
            ]),
        ]
        if not grupos:
            contenido.append(crear_estado_vacio("Toca + para crear tu primera victoria de hoy."))
        else:
            contenido.append(seccion_inicio("Por área", ft.Icons.GRID_VIEW, Colores.PROGRESO, [
                tarjeta_area(categoria, *contadores(grupos[categoria])) for categoria in sorted(grupos)]))
        contenido.append(ft.Row(alignment=ft.MainAxisAlignment.CENTER, controls=[
            ft.TextButton(content="Ver Semana", icon=ft.Icons.BAR_CHART, on_click=ir_semana)]))
        contenido.append(ft.Text(
            "Los hábitos recurrentes se configuran en la pestaña Hábitos.",
            color=Colores.TEXTO_SECUNDARIO, size=12,
        ))
        return contenido
