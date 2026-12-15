"""Pantalla Inicio: resumen del día, prioridades, hábitos, victorias y cierre diario."""

from datetime import datetime

import flet as ft

from logica import CATEGORIAS, ZONA, contadores, fecha_hoy, programado
from services.errores_datos import mensaje_error_datos
from services.repositorio_eventos import convertir_instante
from ui.carrusel_frases import CarruselFrases
from ui.componentes import crear_caja
from ui.componentes_avisos import crear_aviso
from ui.componentes_estados import crear_estado_vacio
from ui.diseno_premium import (cuadricula_metricas, dos_columnas, fecha_legible, fila_prioridad,
                               pareja_inicio, progreso_inicio, saludo_por_hora, seccion_inicio)
from ui.pantallas.contexto import PANTALLA_AGENDA
from ui.tema import Colores, Tipografia


class PantallaInicio:
    def __init__(self, ctx, acciones):
        self.ctx = ctx
        self.acciones = acciones
        self.reiniciar()

    def reiniciar(self):
        """Olvida borradores y formularios abiertos (al cerrar sesión)."""
        self.carrusel = None
        self.borrador_cierre = None
        self.campos_cierre = None
        self.borrador_victoria = None
        self.campos_victoria = None
        self.formularios = {"victoria": False, "cierre": False}

    def abrir_formulario_victoria(self):
        self.formularios["victoria"] = True

    def guardar_borradores(self):
        """Antes de redibujar, conserva lo que el usuario estaba escribiendo."""
        if self.campos_cierre is not None:
            valores = (self.campos_cierre[0].value or "", self.campos_cierre[1].value or "")
            if valores != self.campos_cierre[2]:
                self.borrador_cierre = valores
            self.campos_cierre = None
        if self.campos_victoria is not None:
            titulo, categoria, principal = self.campos_victoria
            self.borrador_victoria = (titulo.value or "", categoria.value or "DIIA", bool(principal.value))
            self.campos_victoria = None

    def construir(self):
        ctx, acciones = self.ctx, self.acciones
        repo, usuario_id, hoy = ctx.repo, ctx.usuario_id, ctx.hoy()
        if self.carrusel is None or self.carrusel.usuario != usuario_id:
            self.carrusel = CarruselFrases(ctx.page, usuario_id, ctx.renderizar)

        def alternar_formulario(nombre, e):
            self.formularios[nombre] = bool(e.control.expanded)

        def ir_agenda(e):
            ctx.ir_a(PANTALLA_AGENDA)

        def completar_tarea(item_id, valor):
            try:
                ctx.repo_tareas.completar(usuario_id, item_id, valor)
                ctx.notificar("Tarea actualizada correctamente.")
            except Exception as error:
                ctx.notificar(mensaje_error_datos(error, "No se pudo actualizar la tarea."), True)
            ctx.renderizar()

        tareas = repo.consultar_victorias(usuario_id, hoy, hoy)
        principales = [t for t in tareas if t["es_prioridad"]]
        extras = [t for t in tareas if not t["es_prioridad"]]
        pri_hechas, _ = contadores(principales)
        extras_hechas, _ = contadores(extras)

        rutinas = [
            h for h in repo.consultar_habitos(usuario_id, solo_activos=True)
            if programado(h, fecha_hoy())
        ]
        marcas = repo.consultar_marcas(usuario_id, hoy, hoy)
        hab_hechos = sum((h["id"], hoy) in marcas for h in rutinas)
        cierre = repo.consultar_cierre(usuario_id, hoy)
        valor_tareas = "Error"
        valor_eventos = "Error"
        try:
            tareas_hoy, tareas_hay_mas = ctx.repo_tareas.consultar(usuario_id, fecha=fecha_hoy(), estado=False)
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
            eventos_proximos, eventos_hay_mas = ctx.repo_eventos.proximos(usuario_id)
            valor_eventos = str(len(eventos_proximos)) + ("+" if eventos_hay_mas else "")
            if eventos_proximos:
                ev = eventos_proximos[0]
                contenido_evento = [ft.Text(ev["titulo"]), ft.Text(convertir_instante(ev["inicio"]).astimezone(ZONA).strftime("%d/%m/%Y %H:%M")), *([ft.Text(ev["ubicacion"])] if ev.get("ubicacion") else [])]
            else:
                contenido_evento = [crear_estado_vacio("No hay próximos eventos.")]
        except Exception as error:
            contenido_evento = [crear_aviso(mensaje_error_datos(error, "No se pudieron consultar los eventos."), tipo="error")]

        borrador_victoria = self.borrador_victoria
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
        self.campos_victoria = (nueva_tarea, area, principal)

        def crear_victoria(e):
            nombre = (nueva_tarea.value or "").strip()
            if not nombre:
                ctx.notificar("Escribe un resultado concreto.", True)
                ctx.renderizar()
                return
            if principal.value and len(principales) >= 3:
                ctx.notificar("Ya tienes 3 prioridades; agrégala como adicional.", True)
                ctx.renderizar()
                return
            try:
                nueva_victoria = repo.crear_victoria(
                    usuario_id=usuario_id,
                    fecha=ctx.hoy(),
                    titulo=nombre,
                    categoria=area.value or "Personal",
                    es_prioridad=bool(principal.value),
                )
                ctx.notificar(f"Victoria '{nueva_victoria['titulo']}' guardada.")
                self.borrador_victoria = None
                self.campos_victoria = None
            except Exception as error:
                ctx.notificar(mensaje_error_datos(error, "No se pudo guardar la victoria."), True)
            ctx.renderizar()

        borrador_cierre = self.borrador_cierre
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
        self.campos_cierre = (logros, siguiente, (logros.value or "", siguiente.value or ""))

        def guardar_cierre(e):
            try:
                repo.guardar_cierre(
                    usuario_id=usuario_id,
                    fecha=ctx.hoy(),
                    logros=logros.value,
                    siguiente_paso=siguiente.value,
                )
                self.borrador_cierre = None
                self.campos_cierre = None
                ctx.notificar("Cierre diario guardado correctamente.")
            except Exception as error:
                self.borrador_cierre = (logros.value, siguiente.value)
                ctx.notificar(mensaje_error_datos(error, "No se pudo guardar el cierre diario."), True)
            ctx.renderizar()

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
            dos_columnas(self.carrusel.construir(),
            crear_caja("Resumen del día", [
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
                    lambda e, item=t: acciones.cambiar_estado_victoria(item["id"], bool(e.control.value)),
                    lambda e, item=t: acciones.cambiar_prioridad(item["id"], False),
                    lambda e, item=t: acciones.editar_victoria(item["id"], str(item.get("titulo") or "(Sin título)")))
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
                *(acciones.tarjeta_habito(h, (h["id"], hoy) in marcas) for h in rutinas),
                *([crear_estado_vacio("Crea tus hábitos recurrentes en la pestaña Hábitos.")]
                  if not rutinas else []),
            ]),
            seccion_inicio(f"Victorias adicionales · {extras_hechas}/{len(extras)}", ft.Icons.STAR_OUTLINE, Colores.PRIORIDAD, [
                *(acciones.tarjeta_victoria(t) for t in extras),
                *([crear_estado_vacio("Aún no agregaste victorias adicionales.")]
                  if not extras else []),
            ]),
            dos_columnas(
                ft.ExpansionTile(title="Crear una victoria para hoy", subtitle="Registra un logro de hoy",
                    leading=ft.Icons.ADD_CIRCLE_OUTLINE, bgcolor=Colores.SUPERFICIE,
                    collapsed_bgcolor=Colores.SUPERFICIE, icon_color=Colores.PROGRESO,
                    collapsed_icon_color=Colores.PROGRESO, maintain_state=True,
                    expanded=self.formularios["victoria"],
                    on_change=lambda e: alternar_formulario("victoria", e), controls_padding=16,
                    controls=[nueva_tarea, area, principal, ft.Button(content="Añadir victoria", on_click=crear_victoria)]),
                ft.ExpansionTile(title="Cierre diario · 2 minutos", subtitle="Reflexiona y planifica mañana",
                    leading=ft.Icons.EDIT_NOTE, bgcolor=Colores.SUPERFICIE,
                    collapsed_bgcolor=Colores.SUPERFICIE, icon_color=Colores.PROGRESO,
                    collapsed_icon_color=Colores.PROGRESO, maintain_state=True,
                    expanded=self.formularios["cierre"],
                    on_change=lambda e: alternar_formulario("cierre", e), controls_padding=16,
                    controls=[logros, siguiente, ft.Button(content="Guardar reflexión", on_click=guardar_cierre)])),
        ]
