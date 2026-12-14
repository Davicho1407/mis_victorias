"""Presentación de Agenda; las operaciones se delegan en los repositorios."""
from datetime import date, datetime

import flet as ft

from services.errores_datos import mensaje_error_datos
from services.repositorio_eventos import ZONA, convertir_instante
from ui.componentes import crear_caja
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
        actions=[ft.TextButton(content="Cancelar", on_click=lambda e: page.pop_dialog()), ft.Button(content="Guardar", on_click=guardar)])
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


def tarjeta_tarea(page, usuario, repo, tarea, actualizar):
    def cambiar(e):
        try:
            repo.completar(usuario, tarea["id"], bool(e.control.value))
        except Exception as ex:
            actualizar(mensaje_error_datos(ex, "No se pudo actualizar la tarea."), True)
            return
        actualizar("Tarea actualizada correctamente.")
    return ft.Container(bgcolor=Colores.SUPERFICIE_ELEVADA, border_radius=12, padding=12,
      content=ft.Column(spacing=4, controls=[
        ft.Row(controls=[ft.Icon(ft.Icons.CHECK_CIRCLE_OUTLINE, size=20, color=Colores.PROGRESO),
                         ft.Text(tarea["titulo"], size=16, weight=ft.FontWeight.W_600, expand=True)]),
        ft.Text(f"{tarea.get('fecha_objetivo') or 'Sin fecha'} · Prioridad {tarea.get('prioridad', 'normal')}", size=12, color=Colores.TEXTO_SECUNDARIO),
        ft.Checkbox(label="Completada", value=tarea["completada"], on_change=cambiar),
        ft.Row(wrap=True, controls=[ft.TextButton(content="Editar", on_click=lambda e: abrir_formulario(page, usuario, repo, "tarea", actualizar, tarea)),
                                   ft.TextButton(content="Eliminar", on_click=lambda e: confirmar_eliminacion(page, usuario, repo, "tarea", tarea, actualizar))]),
    ]))


def tarjeta_evento(page, usuario, repo, evento, actualizar):
    inicio = convertir_instante(evento["inicio"]).astimezone(ZONA)
    fin = convertir_instante(evento["fin"]).astimezone(ZONA) if evento.get("fin") else None
    horario = inicio.strftime("%d/%m/%Y %H:%M") + (" – " + fin.strftime("%d/%m/%Y %H:%M") if fin else "")
    return ft.Container(bgcolor=Colores.SUPERFICIE_ELEVADA, border_radius=12, padding=12,
      content=ft.Column(spacing=4, controls=[
        ft.Row(controls=[ft.Container(bgcolor=Colores.SUPERFICIE, border_radius=10, padding=8,
            content=ft.Column(spacing=1, horizontal_alignment=ft.CrossAxisAlignment.CENTER, controls=[
                ft.Text(inicio.strftime("%d/%m"), size=12, color=Colores.PRIORIDAD),
                ft.Text(inicio.strftime("%H:%M"), size=13, weight=ft.FontWeight.W_600)])),
            ft.Column(expand=True, spacing=3, controls=[
                ft.Text(evento["titulo"], size=16, weight=ft.FontWeight.W_600),
                ft.Text(horario, size=12, color=Colores.TEXTO_SECUNDARIO)])]),
        *([ft.Text(evento["ubicacion"])] if evento.get("ubicacion") else []),
        ft.Row(wrap=True, controls=[ft.TextButton(content="Editar", on_click=lambda e: abrir_formulario(page, usuario, repo, "evento", actualizar, evento)),
                                   ft.TextButton(content="Eliminar", on_click=lambda e: confirmar_eliminacion(page, usuario, repo, "evento", evento, actualizar))]),
    ]))
