"""Presentación de Agenda; las operaciones se delegan en los repositorios."""
from datetime import date, datetime

import flet as ft

from services.errores_datos import mensaje_error_datos
from services.repositorio_eventos import ZONA, convertir_instante
from ui.tema import Colores


def abrir_formulario(page, usuario, repo, tipo, actualizar, registro=None):
    registro = registro or {}
    evento = tipo == "evento"
    local = convertir_instante(registro["inicio"]).astimezone(ZONA) if evento and registro.get("inicio") else None
    fin_local = convertir_instante(registro["fin"]).astimezone(ZONA) if evento and registro.get("fin") else None
    titulo = ft.TextField(label="Título", value=registro.get("titulo", ""), max_length=160, scroll_padding=80)
    descripcion = ft.TextField(label="Notas" if evento else "Descripción", value=registro.get("notas" if evento else "descripcion") or "", multiline=True, scroll_padding=80)
    fecha = ft.TextField(label="Fecha (AAAA-MM-DD)" if evento else "Fecha objetivo (AAAA-MM-DD, opcional)", value=local.date().isoformat() if local else registro.get("fecha_objetivo") or "", scroll_padding=80)
    prioridad = ft.Dropdown(label="Prioridad", value=registro.get("prioridad", "normal"), options=[ft.DropdownOption(key=x, text=x.capitalize()) for x in ("baja", "normal", "alta")])
    inicio = ft.TextField(label="Hora de inicio (HH:MM)", value=local.strftime("%H:%M") if local else "", scroll_padding=80)
    fin = ft.TextField(label="Hora de fin (HH:MM, opcional)", value=fin_local.strftime("%H:%M") if fin_local else "", scroll_padding=80)
    fecha_fin = ft.TextField(label="Fecha de fin (AAAA-MM-DD, opcional)", value=fin_local.date().isoformat() if fin_local else "", scroll_padding=80)
    ubicacion = ft.TextField(label="Ubicación", value=registro.get("ubicacion") or "", scroll_padding=80)
    error = ft.Text("", color=Colores.ERROR)
    def seleccionar_fecha(campo):
        def aplicar(e):
            if e.control.value:
                campo.value = e.control.value.strftime("%Y-%m-%d")
                page.update()
        page.show_dialog(ft.DatePicker(on_change=aplicar))

    def seleccionar_hora(campo):
        def aplicar(e):
            if e.control.value:
                campo.value = e.control.value.strftime("%H:%M")
                page.update()
        page.show_dialog(ft.TimePicker(on_change=aplicar))

    campos = ([titulo, fecha, ft.TextButton(content="Elegir fecha", on_click=lambda e: seleccionar_fecha(fecha)),
               inicio, ft.TextButton(content="Elegir hora de inicio", on_click=lambda e: seleccionar_hora(inicio)),
               fecha_fin, ft.TextButton(content="Elegir fecha de fin", on_click=lambda e: seleccionar_fecha(fecha_fin)),
               fin, ft.TextButton(content="Elegir hora de fin", on_click=lambda e: seleccionar_hora(fin)),
               ubicacion, descripcion] if evento else [titulo, descripcion, fecha,
               ft.TextButton(content="Elegir fecha", on_click=lambda e: seleccionar_fecha(fecha)), prioridad])

    def guardar(e):
        try:
            if evento:
                inicio_valor = f"{fecha.value}T{inicio.value}" if fecha.value and inicio.value else ""
                if fecha_fin.value and not fin.value:
                    raise ValueError("Falta la hora de fin")
                fin_valor = f"{fecha_fin.value or fecha.value}T{fin.value}" if fin.value else None
                args = (titulo.value, inicio_valor, fin_valor, ubicacion.value, descripcion.value)
            else:
                args = (titulo.value, descripcion.value, fecha.value, prioridad.value)
            if registro.get("id"):
                repo.editar(usuario, registro["id"], *args)
            else:
                repo.crear(usuario, *args)
        except Exception as ex:
            error.value = mensaje_error_datos(ex, "No se pudo guardar. Revisa los datos e inténtalo nuevamente.")
            page.update()
            return
        page.pop_dialog()
        actualizar("Guardado correctamente.")

    titulo_dialogo = ("Editar " if registro.get("id") else ("Nuevo " if evento else "Nueva ")) + ("evento" if evento else "tarea")
    dialogo = ft.AlertDialog(modal=True, scrollable=True, bgcolor=Colores.SUPERFICIE, title=ft.Text(titulo_dialogo),
        content=ft.Column(controls=[*campos, error], tight=True),
        actions=[ft.TextButton(content="Cancelar", on_click=lambda e: page.pop_dialog()), ft.Button(content="Guardar", on_click=guardar, bgcolor=Colores.PROGRESO, color=Colores.FONDO)])
    page.show_dialog(dialogo)


def confirmar_eliminacion(page, usuario, repo, tipo, registro, actualizar):
    error = ft.Text("", color=Colores.ERROR)

    def eliminar(e):
        try:
            repo.eliminar(usuario, registro["id"])
        except Exception as ex:
            error.value = mensaje_error_datos(ex, "No se pudo eliminar el registro.")
            page.update()
            return
        page.pop_dialog()
        actualizar("Registro eliminado correctamente.")

    page.show_dialog(ft.AlertDialog(modal=True, scrollable=True, bgcolor=Colores.SUPERFICIE, title=ft.Text("Confirmar eliminación"),
        content=ft.Column(controls=[ft.Text(f"¿Eliminar {tipo}: {registro['titulo']}?"), error], tight=True),
        actions=[ft.TextButton(content="Cancelar", on_click=lambda e: page.pop_dialog()), ft.Button(content="Eliminar", on_click=eliminar)]))


COLOR_PRIORIDAD = {"alta": Colores.ERROR, "normal": Colores.PRIORIDAD, "baja": Colores.TEXTO_SECUNDARIO}


def _menu(page, usuario, repo, tipo, registro, actualizar):
    return ft.PopupMenuButton(icon=ft.Icons.MORE_VERT, tooltip=f"Opciones de {registro['titulo']}",
                              bgcolor=Colores.SUPERFICIE_ELEVADA, items=[
        ft.PopupMenuItem(content="Editar", icon=ft.Icons.EDIT_OUTLINED,
                         on_click=lambda e: abrir_formulario(page, usuario, repo, tipo, actualizar, registro)),
        ft.PopupMenuItem(content="Eliminar", icon=ft.Icons.DELETE_OUTLINE,
                         on_click=lambda e: confirmar_eliminacion(page, usuario, repo, tipo, registro, actualizar)),
    ])


def _etiqueta(texto, color):
    return ft.Container(bgcolor=ft.Colors.with_opacity(0.14, color), border_radius=8,
                        padding=ft.Padding.symmetric(vertical=3, horizontal=8),
                        content=ft.Text(texto, size=11, color=color))


def tarjeta_tarea(page, usuario, repo, tarea, actualizar):
    def cambiar(e):
        try:
            repo.completar(usuario, tarea["id"], bool(e.control.value))
        except Exception as ex:
            actualizar(mensaje_error_datos(ex, "No se pudo actualizar la tarea."), True)
            return
        actualizar("Tarea actualizada correctamente.")
    completada = bool(tarea["completada"])
    prioridad = tarea.get("prioridad") or "normal"
    return ft.Container(bgcolor=Colores.SUPERFICIE_ELEVADA, border_radius=18,
        padding=ft.Padding.symmetric(vertical=8, horizontal=10),
        content=ft.Row(spacing=6, vertical_alignment=ft.CrossAxisAlignment.CENTER, controls=[
            ft.Checkbox(value=completada, on_change=cambiar, tooltip="Completada",
                        semantics_label=f"{'Desmarcar' if completada else 'Completar'}: {tarea['titulo']}",
                        shape=ft.CircleBorder(), fill_color=Colores.PROGRESO, check_color=Colores.FONDO,
                        border_side=ft.BorderSide(2, Colores.PROGRESO)),
            ft.Column(expand=True, spacing=4, controls=[
                ft.Text(tarea["titulo"], size=15, weight=ft.FontWeight.W_600,
                        color=Colores.TEXTO_SECUNDARIO if completada else Colores.TEXTO,
                        style=ft.TextStyle(decoration=ft.TextDecoration.LINE_THROUGH) if completada else None),
                ft.Row(spacing=6, wrap=True, controls=[
                    ft.Text(tarea.get("fecha_objetivo") or "Sin fecha", size=12, color=Colores.TEXTO_SECUNDARIO),
                    _etiqueta(f"Prioridad {prioridad}", COLOR_PRIORIDAD.get(prioridad, Colores.PRIORIDAD)),
                ]),
            ]),
            _menu(page, usuario, repo, "tarea", tarea, actualizar),
        ]))


def tarjeta_evento(page, usuario, repo, evento, actualizar):
    inicio = convertir_instante(evento["inicio"]).astimezone(ZONA)
    fin = convertir_instante(evento["fin"]).astimezone(ZONA) if evento.get("fin") else None
    horario = inicio.strftime("%d/%m/%Y %H:%M") + (" – " + fin.strftime("%d/%m/%Y %H:%M") if fin else "")
    return ft.Container(bgcolor=Colores.SUPERFICIE_ELEVADA, border_radius=18, padding=10,
        content=ft.Row(spacing=12, vertical_alignment=ft.CrossAxisAlignment.CENTER, controls=[
            ft.Container(bgcolor=Colores.PRIORIDAD_SUAVE, border_radius=14, width=56,
                         padding=ft.Padding.symmetric(vertical=8, horizontal=4),
                content=ft.Column(spacing=1, horizontal_alignment=ft.CrossAxisAlignment.CENTER, controls=[
                    ft.Text(inicio.strftime("%d/%m"), size=11, color=Colores.PRIORIDAD),
                    ft.Text(inicio.strftime("%H:%M"), size=14, weight=ft.FontWeight.W_700)])),
            ft.Column(expand=True, spacing=3, controls=[
                ft.Text(evento["titulo"], size=15, weight=ft.FontWeight.W_600),
                ft.Text(horario, size=12, color=Colores.TEXTO_SECUNDARIO),
                *([ft.Row(spacing=4, controls=[
                    ft.Icon(ft.Icons.PLACE_OUTLINED, size=14, color=Colores.TEXTO_SECUNDARIO),
                    ft.Text(evento["ubicacion"], size=12, color=Colores.TEXTO_SECUNDARIO, expand=True)])]
                  if evento.get("ubicacion") else []),
            ]),
            _menu(page, usuario, repo, "evento", evento, actualizar),
        ]))
