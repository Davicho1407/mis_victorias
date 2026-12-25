"""Presentación de Victorias, sin acceso a datos."""
import flet as ft

from ui.diseno_premium import icono_suave, progreso_inicio
from ui.tema import Colores


def fila_victoria(item_id, titulo, categoria, completada, principal,
                   al_estado, al_prioridad, al_editar, numero=None, al_eliminar=None):
    color = Colores.PRIORIDAD if principal else Colores.PROGRESO
    opciones = ft.PopupMenuButton(icon=ft.Icons.MORE_VERT, tooltip=f"Opciones de {titulo}",
                                  bgcolor=Colores.SUPERFICIE_ELEVADA, items=[
        ft.PopupMenuItem(content="Quitar prioridad" if principal else "Priorizar",
                         icon=ft.Icons.STAR_BORDER if principal else ft.Icons.STAR,
                         on_click=lambda e: al_prioridad(item_id, not principal)),
        ft.PopupMenuItem(content="Editar título", icon=ft.Icons.EDIT_OUTLINED,
                         on_click=lambda e: al_editar(item_id, titulo)),
        *([ft.PopupMenuItem(content="Eliminar", icon=ft.Icons.DELETE_OUTLINE,
                            on_click=lambda e: al_eliminar(item_id, titulo))] if al_eliminar else []),
    ])
    controles = []
    if numero is not None:
        controles.append(ft.Text(f"{numero:02}", color=Colores.PRIORIDAD, size=12, weight=ft.FontWeight.W_600))
    controles.extend([
        ft.Checkbox(value=completada, tooltip=f"Cumplimiento de {titulo}",
                    shape=ft.CircleBorder(), fill_color=color, check_color=Colores.FONDO,
                    border_side=ft.BorderSide(2, color),
                    semantics_label=f"{'Desmarcar' if completada else 'Completar'}: {titulo}",
                    on_change=lambda e: al_estado(item_id, bool(e.control.value))),
        ft.Column(expand=True, spacing=2, controls=[
            ft.Text(titulo, size=15, weight=ft.FontWeight.W_600,
                    color=Colores.TEXTO_SECUNDARIO if completada else Colores.TEXTO,
                    style=ft.TextStyle(decoration=ft.TextDecoration.LINE_THROUGH) if completada else None),
            ft.Text(f"{categoria} · {'Completada' if completada else 'Pendiente'}",
                    size=12, color=Colores.TEXTO_SECUNDARIO),
        ]), opciones,
    ])
    return ft.Container(bgcolor=Colores.SUPERFICIE_ELEVADA, border_radius=16,
                        padding=ft.Padding.symmetric(vertical=6, horizontal=10),
                        content=ft.Row(spacing=4, vertical_alignment=ft.CrossAxisAlignment.CENTER,
                                       controls=controles))


def resumen_victorias(total, completadas, prioridades_hechas, prioridades_total, adicionales):
    def metrica(titulo, valor, icono, color):
        return ft.Container(col=4, bgcolor=Colores.SUPERFICIE_ELEVADA, border_radius=18, padding=12,
                            content=ft.Column(spacing=6, controls=[
                                icono_suave(icono, color, 28),
                                ft.Text(valor, size=20, weight=ft.FontWeight.W_700),
                                ft.Text(titulo, size=11, color=Colores.TEXTO_SECUNDARIO),
                            ]))
    return ft.Container(bgcolor=Colores.SUPERFICIE, border_radius=28, padding=18,
        content=ft.Column(spacing=12, controls=[
            ft.Row(spacing=10, controls=[icono_suave(ft.Icons.EMOJI_EVENTS_OUTLINED, Colores.PRIORIDAD, 40),
                ft.Column(expand=True, spacing=2, controls=[
                    ft.Text("Cada avance cuenta", size=18, weight=ft.FontWeight.W_600),
                    ft.Text(f"{completadas} de {total} victorias completadas hoy",
                            size=12, color=Colores.TEXTO_SECUNDARIO)])]),
            progreso_inicio(completadas / total if total else 0, Colores.PROGRESO,
                            "Victorias completadas hoy", f"{completadas} de {total}"),
            ft.ResponsiveRow(spacing=8, run_spacing=8, controls=[
                metrica("Prioridades", f"{prioridades_hechas}/{prioridades_total}", ft.Icons.TRACK_CHANGES, Colores.PRIORIDAD),
                metrica("Adicionales", str(adicionales), ft.Icons.STAR_OUTLINE, Colores.PRIORIDAD),
                metrica("Completadas", str(completadas), ft.Icons.CHECK_CIRCLE_OUTLINE, Colores.PROGRESO),
            ]),
        ]))


def tarjeta_area(categoria, hechas, total):
    """Fila de un área con su barra de avance (va dentro de la sección "Por área")."""
    return ft.Column(spacing=6, controls=[
        ft.Row(spacing=10, controls=[
            icono_suave(ft.Icons.GRID_VIEW, Colores.PROGRESO, 28),
            ft.Text(f"{categoria} · {hechas}/{total}", weight=ft.FontWeight.W_600, expand=True),
        ]),
        progreso_inicio(hechas / total if total else 0, Colores.PROGRESO,
                        f"Victorias completadas en {categoria}", f"{hechas} de {total}"),
    ])
