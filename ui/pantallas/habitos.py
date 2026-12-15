"""Pantalla Hábitos: progreso de hoy, creación, pausa y seguimiento semanal."""

from datetime import timedelta

import flet as ft

from logica import CATEGORIAS, DIAS, fecha_hoy, programado
from services.errores_datos import mensaje_error_datos
from ui.componentes_estados import crear_estado_vacio
from ui.habitos_premium import datos_semana, resumen_dias, seguimiento_semana, tarjeta_habito, tarjeta_progreso
from ui.pantallas.comunes import cabecera_pantalla
from ui.pantallas.contexto import PANTALLA_HABITOS, PANTALLA_SEMANA
from ui.tema import Colores


class PantallaHabitos:
    def __init__(self, ctx, acciones):
        self.ctx = ctx
        self.acciones = acciones
        self.reiniciar()

    def reiniciar(self):
        self.borrador = None
        self.campos = None
        self.formulario_abierto = False

    def guardar_borradores(self):
        """Antes de redibujar, conserva lo que el usuario estaba escribiendo."""
        if self.campos is not None:
            nombre, categoria, dias = self.campos
            self.borrador = (nombre.value or "", categoria.value or "Estudio",
                             [numero for (numero, _), control in zip(DIAS, dias) if control.value])
            self.campos = None

    def construir(self):
        ctx, acciones = self.ctx, self.acciones
        repo, usuario_id, hoy = ctx.repo, ctx.usuario_id, ctx.hoy()
        habitos = repo.consultar_habitos(usuario_id, solo_activos=False)
        inicio_semana = fecha_hoy() - timedelta(days=fecha_hoy().weekday())
        marcas_hoy = repo.consultar_marcas(usuario_id, inicio_semana.isoformat(), hoy)
        programados_hoy = [h for h in habitos if h.get("activo") and programado(h, fecha_hoy())]
        completados_hoy = sum((h["id"], hoy) in marcas_hoy for h in programados_hoy)

        def abrir_creacion(e):
            self.formulario_abierto = bool(e.control.expanded)

        def ir_semana(e):
            ctx.ir_a(PANTALLA_SEMANA, pestana=PANTALLA_HABITOS)

        borrador = self.borrador
        nombre = ft.TextField(
            label="Nuevo hábito recurrente",
            hint_text="Ej. Estudiar Python 25 minutos",
            max_length=160,
            value=borrador[0] if borrador else "",
            scroll_padding=80,
        )
        categoria = ft.Dropdown(
            label="Área",
            value=borrador[1] if borrador else "Estudio",
            options=[ft.DropdownOption(key=c, text=c) for c in CATEGORIAS],
        )
        casillas_dias = [ft.Checkbox(label=etiqueta, value=(numero in borrador[2]) if borrador else True)
                         for numero, etiqueta in DIAS]
        self.campos = (nombre, categoria, casillas_dias)

        def crear(e):
            titulo = (nombre.value or "").strip()
            dias = [numero for (numero, _), control in zip(DIAS, casillas_dias) if control.value]
            if not titulo:
                ctx.notificar("Escribe un nombre para el hábito.", True)
                ctx.renderizar()
                return
            if not dias:
                ctx.notificar("Marca al menos un día de la semana.", True)
                ctx.renderizar()
                return
            try:
                nuevo_habito = repo.crear_habito(
                    usuario_id=usuario_id,
                    nombre=titulo,
                    categoria=categoria.value or "Personal",
                    dias_semana=dias,
                )
                ctx.notificar(f"Hábito '{nuevo_habito['nombre']}' creado correctamente.")
                self.borrador = None
                self.campos = None
            except Exception as error:
                ctx.notificar(mensaje_error_datos(error, "No se pudo crear el hábito."), True)
            ctx.renderizar()

        def cambiar_activo(habito_id, nuevo):
            try:
                habito_actualizado = repo.actualizar_activo_habito(
                    usuario_id=usuario_id, habito_id=habito_id, activo=nuevo)
                estado = "reactivado" if habito_actualizado["activo"] else "pausado"
                ctx.notificar(f"Hábito {estado} correctamente.")
            except Exception as error:
                ctx.notificar(mensaje_error_datos(error, "No se pudo cambiar el hábito."), True)
            ctx.renderizar()

        contenido = [
            *cabecera_pantalla("Hábitos", "La constancia transforma tus días."),
            tarjeta_progreso(completados_hoy, len(programados_hoy)),
            ft.ExpansionTile(title="Mis hábitos", trailing=ft.Text("+ Nuevo", color=Colores.PROGRESO),
                bgcolor=Colores.SUPERFICIE,
                collapsed_bgcolor=Colores.SUPERFICIE, maintain_state=True,
                expanded=self.formulario_abierto, on_change=abrir_creacion, controls_padding=16,
                controls=[nombre, categoria, ft.Text("Repetir los días:"),
                    ft.Row(controls=casillas_dias, wrap=True), ft.Button(content="Guardar hábito", on_click=crear)]),
        ]

        for habito in habitos:
            activo = bool(habito["activo"])
            dias = resumen_dias(habito["dias_semana"])
            programado_hoy = activo and programado(habito, fecha_hoy())
            contenido.append(tarjeta_habito(habito, dias, programado_hoy,
                (habito["id"], hoy) in marcas_hoy, acciones.cambiar_estado_habito, cambiar_activo))
        if not habitos:
            contenido.append(crear_estado_vacio("Todavía no hay hábitos. Crea el primero arriba."))
        elif not any(h.get("activo") for h in habitos):
            contenido.append(crear_estado_vacio("No hay hábitos activos. Puedes reactivar uno."))
        contenido.append(seguimiento_semana(datos_semana(habitos, marcas_hoy, fecha_hoy()), ir_semana))
        return contenido
