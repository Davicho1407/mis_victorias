"""Piezas visuales de Inicio (propuesta D): anillo del día, cifras, barra de
tramos, filas de prioridad, círculos de hábitos y tarjetas pequeñas.

Solo dibujan: los datos y las acciones llegan desde ui/pantallas/inicio.py.
"""

import flet as ft

from ui.tema import Colores

RADIO_TARJETA = 24


def tarjeta(controles, padding=16, radio=RADIO_TARJETA, **extra):
    return ft.Container(bgcolor=Colores.SUPERFICIE, border_radius=radio, padding=padding,
                        content=ft.Column(spacing=10, controls=controles), **extra)


def encabezado_seccion(titulo, detalle, color):
    return ft.Row(alignment=ft.MainAxisAlignment.SPACE_BETWEEN, controls=[
        ft.Text(titulo, size=16, weight=ft.FontWeight.W_600),
        ft.Text(detalle, size=13, color=color),
    ])


def _leyenda(color, etiqueta, valor):
    return ft.Column(spacing=2, controls=[
        ft.Row(spacing=6, controls=[
            ft.Container(width=8, height=8, border_radius=4, bgcolor=color),
            ft.Text(etiqueta, size=12, color=Colores.TEXTO_SECUNDARIO),
        ]),
        ft.Text(valor, size=18, weight=ft.FontWeight.W_600),
    ])


def anillo_dia(hab_hechos, hab_total, pri_hechas, pri_total=3):
    """Anillo doble: exterior verde = hábitos, interior dorado = prioridades."""
    def anillo(tamano, valor, color):
        return ft.ProgressRing(width=tamano, height=tamano, value=valor, stroke_width=12,
                               color=color, bgcolor=Colores.SUPERFICIE_ELEVADA, stroke_cap=ft.StrokeCap.ROUND)

    hechos, total = hab_hechos + pri_hechas, hab_total + pri_total
    centro = ft.Column(spacing=0, horizontal_alignment=ft.CrossAxisAlignment.CENTER, tight=True, controls=[
        ft.Text(f"{hechos}/{total}", size=24, weight=ft.FontWeight.W_700),
        ft.Text("hoy", size=11, color=Colores.TEXTO_SECUNDARIO),
    ])
    grafico = ft.Stack(width=124, height=124, alignment=ft.Alignment.CENTER, controls=[
        anillo(124, hab_hechos / hab_total if hab_total else 0, Colores.PROGRESO),
        anillo(88, pri_hechas / pri_total if pri_total else 0, Colores.PRIORIDAD),
        centro,
    ])
    return ft.Container(
        bgcolor=Colores.SUPERFICIE, border_radius=28, padding=18,
        content=ft.Row(spacing=18, vertical_alignment=ft.CrossAxisAlignment.CENTER, controls=[
            ft.Semantics(label=f"Hoy: {hab_hechos} de {hab_total} hábitos y {pri_hechas} de {pri_total} prioridades",
                         content=grafico),
            ft.Column(spacing=12, expand=True, controls=[
                _leyenda(Colores.PROGRESO, "Hábitos", f"{hab_hechos} de {hab_total}"),
                _leyenda(Colores.PRIORIDAD, "Prioridades", f"{pri_hechas} de {pri_total}"),
            ]),
        ]))


def tarjeta_cifra(icono, color, fondo_icono, valor, etiqueta):
    return ft.Container(
        expand=True, bgcolor=Colores.SUPERFICIE, border_radius=20, padding=ft.Padding.symmetric(vertical=14, horizontal=12),
        content=ft.Column(spacing=6, controls=[
            ft.Container(width=32, height=32, border_radius=10, bgcolor=fondo_icono,
                         alignment=ft.Alignment.CENTER, content=ft.Icon(icono, color=color, size=16)),
            ft.Text(valor, size=22, weight=ft.FontWeight.W_700),
            ft.Text(etiqueta, size=12, color=Colores.TEXTO_SECUNDARIO),
        ]))


def barra_tramos(hechas, total, color):
    """Un tramo por elemento; los hechos se pintan del color dado."""
    return ft.Row(spacing=6, controls=[
        ft.Container(expand=True, height=8, border_radius=4,
                     bgcolor=color if i < hechas else Colores.SUPERFICIE_ELEVADA)
        for i in range(max(total, 1))
    ])


def fila_prioridad(titulo, categoria, completada, al_estado, al_quitar, al_editar, al_eliminar=None):
    """Casilla redonda dorada, título (tachado si está hecha), área y menú."""
    return ft.Row(spacing=8, vertical_alignment=ft.CrossAxisAlignment.CENTER, controls=[
        ft.Checkbox(value=completada, on_change=al_estado, tooltip="Marcar como completada",
                    shape=ft.CircleBorder(), fill_color=Colores.PRIORIDAD, check_color=Colores.FONDO,
                    border_side=ft.BorderSide(2, Colores.PRIORIDAD)),
        ft.Text(titulo, size=15, expand=True,
                color=Colores.TEXTO_SECUNDARIO if completada else Colores.TEXTO,
                style=ft.TextStyle(decoration=ft.TextDecoration.LINE_THROUGH) if completada else None),
        ft.Container(bgcolor=Colores.SUPERFICIE_ELEVADA, border_radius=8, padding=ft.Padding.symmetric(vertical=4, horizontal=8),
                     content=ft.Text(categoria, size=11, color=Colores.TEXTO_SECUNDARIO)),
        ft.PopupMenuButton(icon=ft.Icons.MORE_VERT, tooltip=f"Opciones de {titulo}",
                           bgcolor=Colores.SUPERFICIE_ELEVADA, items=[
            ft.PopupMenuItem(content="Quitar de prioridades", icon=ft.Icons.STAR_BORDER, on_click=al_quitar),
            ft.PopupMenuItem(content="Editar", icon=ft.Icons.EDIT_OUTLINED, on_click=al_editar),
            *([ft.PopupMenuItem(content="Eliminar", icon=ft.Icons.DELETE_OUTLINE, on_click=al_eliminar)]
              if al_eliminar else []),
        ]),
    ])


def circulo_habito(habito_id, nombre, completado, al_cambiar, racha=0):
    """Círculo para tocar: lleno y con ✓ si está hecho, con borde si falta.
    Al tocarlo cambia en el acto; luego se guarda (si falla, el redibujo lo corrige)."""
    def estilo(hecho):
        return ft.ButtonStyle(shape=ft.CircleBorder(),
                              bgcolor=Colores.PROGRESO if hecho else ft.Colors.TRANSPARENT,
                              side=None if hecho else ft.BorderSide(2, Colores.PROGRESO))

    def tocar(e):
        nuevo = not completado
        boton.selected, boton.style = nuevo, estilo(nuevo)
        try:
            boton.update()
        except Exception:
            pass  # sin página montada (pruebas): el cambio se ve en el redibujo
        al_cambiar(habito_id, nuevo)

    boton = ft.IconButton(
        icon=ft.Icons.CHECK, selected_icon=ft.Icons.CHECK, selected=completado,
        icon_color="#4052C992", selected_icon_color=Colores.FONDO, icon_size=24,
        width=56, height=56, tooltip=nombre, style=estilo(completado), on_click=tocar,
    )
    return ft.Column(width=68, spacing=6, horizontal_alignment=ft.CrossAxisAlignment.CENTER, controls=[
        boton,
        ft.Text(nombre, size=11, color=Colores.TEXTO_SECUNDARIO, text_align=ft.TextAlign.CENTER,
                max_lines=2, overflow=ft.TextOverflow.ELLIPSIS),
        *([ft.Text(f"🔥 {racha}", size=11, color=Colores.PRIORIDAD, weight=ft.FontWeight.W_600,
                   tooltip=f"Racha de {racha} día{'s' if racha != 1 else ''}")] if racha else []),
    ])


def tarjeta_mini(etiqueta, controles, accion):
    """Tarjeta pequeña (siguiente tarea, próximo evento) con un enlace a otra pantalla."""
    return ft.Container(
        expand=True, bgcolor=Colores.SUPERFICIE, border_radius=20, padding=14,
        content=ft.Column(spacing=6, controls=[
            ft.Text(etiqueta, size=12, color=Colores.TEXTO_SECUNDARIO),
            *controles,
            accion,
        ]))
