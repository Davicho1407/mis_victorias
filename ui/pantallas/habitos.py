"""Pantalla Hábitos: progreso de hoy, crear, editar, pausar, eliminar y seguimiento semanal."""

from datetime import timedelta

import flet as ft

from logica import CATEGORIAS, DIAS, DIAS_RACHA, fecha_hoy, programado, racha_general, racha_habito
from services.errores_datos import mensaje_error_datos
from services.paralelo import en_paralelo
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
        # Lo escrito en la ventana "Nuevo hábito" si se canceló: (nombre, área, días).
        self.borrador = None

    def boton_flotante(self):
        return ft.FloatingActionButton(icon=ft.Icons.ADD, tooltip="Nuevo hábito",
                                       bgcolor=Colores.PROGRESO, foreground_color=Colores.FONDO,
                                       shape=ft.RoundedRectangleBorder(radius=20),
                                       on_click=self.crear_habito)

    def crear_habito(self, e=None):
        self.formulario_habito()

    def formulario_habito(self, habito=None):
        """Ventana "Nuevo hábito" o, con ``habito``, "Editar hábito". Si algo falla,
        sigue abierta con lo escrito y el motivo; al cancelar una creación, lo
        escrito se recupera al volver a abrirla."""
        ctx, page = self.ctx, self.ctx.page
        if habito:
            borrador = (habito["nombre"], habito.get("categoria") or "Personal", list(habito.get("dias_semana") or []))
        else:
            borrador = self.borrador
        nombre = ft.TextField(label="Nombre del hábito" if habito else "Nuevo hábito recurrente", hint_text="Ej. Estudiar Python 25 minutos",
                              max_length=160, value=borrador[0] if borrador else "", scroll_padding=80,
                              autofocus=True)
        categoria = ft.Dropdown(label="Área", value=borrador[1] if borrador else "Estudio",
                                options=[ft.DropdownOption(key=c, text=c) for c in CATEGORIAS])
        casillas_dias = [ft.Checkbox(label=etiqueta, value=(numero in borrador[2]) if borrador else True)
                         for numero, etiqueta in DIAS]
        error_texto = ft.Text("", color=Colores.ERROR)

        def dias_elegidos():
            return [numero for (numero, _), control in zip(DIAS, casillas_dias, strict=True) if control.value]

        def fallar(mensaje):
            error_texto.value = mensaje
            page.update()

        def cancelar(e):
            if not habito:
                self.borrador = (nombre.value or "", categoria.value or "Estudio", dias_elegidos())
            page.pop_dialog()

        def guardar(e):
            titulo = (nombre.value or "").strip()
            dias = dias_elegidos()
            if not titulo:
                fallar("Escribe un nombre para el hábito.")
                return
            if not dias:
                fallar("Marca al menos un día de la semana.")
                return
            try:
                if habito:
                    fila = ctx.repo.editar_habito(ctx.usuario_id, habito["id"], titulo,
                                                  categoria.value or "Personal", dias)
                else:
                    fila = ctx.repo.crear_habito(usuario_id=ctx.usuario_id, nombre=titulo,
                                                 categoria=categoria.value or "Personal", dias_semana=dias)
            except Exception as error:
                fallar(mensaje_error_datos(error, "No se pudo guardar el hábito." if habito
                                           else "No se pudo crear el hábito."))
                return
            page.pop_dialog()
            if habito:
                ctx.notificar(f"Hábito '{fila['nombre']}' actualizado.")
            else:
                self.borrador = None
                ctx.notificar(f"Hábito '{fila['nombre']}' creado correctamente.")
            ctx.renderizar()

        page.show_dialog(ft.AlertDialog(
            modal=True, scrollable=True, bgcolor=Colores.SUPERFICIE,
            title=ft.Text("Editar hábito" if habito else "Nuevo hábito"),
            content=ft.Column(tight=True, controls=[nombre, categoria, ft.Text("Repetir los días:"),
                                                    ft.Row(controls=casillas_dias, wrap=True), error_texto]),
            actions=[ft.TextButton(content="Cancelar", on_click=cancelar),
                     ft.Button(content="Guardar hábito", on_click=guardar,
                               bgcolor=Colores.PROGRESO, color=Colores.FONDO)],
        ))

    def eliminar_habito(self, habito):
        ctx, page = self.ctx, self.ctx.page

        def eliminar(e):
            page.pop_dialog()
            try:
                ctx.repo.eliminar_habito(ctx.usuario_id, habito["id"])
                ctx.notificar(f"Hábito '{habito['nombre']}' eliminado.")
            except Exception as error:
                ctx.notificar(mensaje_error_datos(error, "No se pudo eliminar el hábito."), True)
            ctx.renderizar()

        page.show_dialog(ft.AlertDialog(
            modal=True, bgcolor=Colores.SUPERFICIE, title=ft.Text("Eliminar hábito"),
            content=ft.Text(f"¿Eliminar «{habito['nombre']}» y todo su historial y racha? "
                            "Si solo quieres descansar de él, usa «Pausar»: conserva el historial."),
            actions=[ft.TextButton(content="Cancelar", on_click=lambda e: page.pop_dialog()),
                     ft.Button(content="Eliminar", on_click=eliminar)]))

    def construir(self):
        ctx, acciones = self.ctx, self.acciones
        repo, usuario_id, hoy = ctx.repo, ctx.usuario_id, ctx.hoy()
        # Marcas de los últimos DIAS_RACHA días: sirven para la semana y para las rachas.
        desde = fecha_hoy() - timedelta(days=DIAS_RACHA - 1)
        datos = en_paralelo(habitos=lambda: repo.consultar_habitos(usuario_id, solo_activos=False),
                            marcas=lambda: repo.consultar_marcas(usuario_id, desde.isoformat(), hoy))
        habitos, marcas_hoy = datos["habitos"].valor(), datos["marcas"].valor()
        programados_hoy = [h for h in habitos if h.get("activo") and programado(h, fecha_hoy())]
        completados_hoy = sum((h["id"], hoy) in marcas_hoy for h in programados_hoy)
        racha = racha_general(habitos, marcas_hoy, fecha_hoy())
        ctx.registrar_progreso("habitos", completados_hoy, len(programados_hoy), racha)

        def ir_semana(e):
            ctx.ir_a(PANTALLA_SEMANA, pestana=PANTALLA_HABITOS)

        def cambiar_activo(habito_id, nuevo):
            try:
                habito_actualizado = repo.actualizar_activo_habito(
                    usuario_id=usuario_id, habito_id=habito_id, activo=nuevo)
                estado = "reactivado" if habito_actualizado["activo"] else "pausado"
                ctx.notificar(f"Hábito {estado} correctamente.")
            except Exception as error:
                ctx.notificar(mensaje_error_datos(error, "No se pudo cambiar el hábito."), True)
            ctx.renderizar()

        activos = sum(1 for h in habitos if h.get("activo"))
        contenido = [
            *cabecera_pantalla("Hábitos", "La constancia transforma tus días."),
            tarjeta_progreso(completados_hoy, len(programados_hoy), racha),
            ft.Row(alignment=ft.MainAxisAlignment.SPACE_BETWEEN, controls=[
                ft.Text("Mis hábitos", size=16, weight=ft.FontWeight.W_600),
                ft.Text(f"{activos} activo{'s' if activos != 1 else ''}", size=13, color=Colores.PROGRESO),
            ]),
        ]

        for habito in habitos:
            activo = bool(habito["activo"])
            dias = resumen_dias(habito["dias_semana"])
            programado_hoy = activo and programado(habito, fecha_hoy())
            contenido.append(tarjeta_habito(habito, dias, programado_hoy,
                (habito["id"], hoy) in marcas_hoy, acciones.cambiar_estado_habito, cambiar_activo,
                racha_habito(habito, marcas_hoy, fecha_hoy()),
                al_editar=self.formulario_habito, al_eliminar=self.eliminar_habito))
        if not habitos:
            contenido.append(crear_estado_vacio("Todavía no hay hábitos. Toca + para crear el primero."))
        elif not any(h.get("activo") for h in habitos):
            contenido.append(crear_estado_vacio("No hay hábitos activos. Puedes reactivar uno."))
        contenido.append(seguimiento_semana(datos_semana(habitos, marcas_hoy, fecha_hoy()), ir_semana))
        return contenido
