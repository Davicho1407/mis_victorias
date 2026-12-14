"""Presentación de Victorias, sin acceso a datos."""
import flet as ft
from ui.tema import Colores


def fila_victoria(item_id, titulo, categoria, completada, principal,
                   al_estado, al_prioridad, al_editar, numero=None):
    opciones = ft.PopupMenuButton(icon=ft.Icons.MORE_VERT, tooltip=f"Opciones de {titulo}", items=[
        ft.PopupMenuItem(content="Quitar prioridad" if principal else "Priorizar",
                         on_click=lambda e: al_prioridad(item_id, not principal)),
        ft.PopupMenuItem(content="Editar título", on_click=lambda e: al_editar(item_id, titulo)),
    ])
    controles = []
    if numero is not None:
        controles.append(ft.Text(f"{numero:02}", color=Colores.PRIORIDAD, size=12))
    controles.extend([
        ft.Checkbox(value=completada, tooltip=f"Cumplimiento de {titulo}",
                    semantics_label=f"{'Desmarcar' if completada else 'Completar'}: {titulo}",
                    on_change=lambda e: al_estado(item_id, bool(e.control.value))),
        ft.Column(expand=True, spacing=2, controls=[
            ft.Text(titulo, size=15, weight=ft.FontWeight.W_600),
            ft.Text(f"{categoria} · {'Completada' if completada else 'Pendiente'}",
                    size=12, color=Colores.TEXTO_SECUNDARIO),
        ]), opciones,
    ])
    return ft.Container(bgcolor=Colores.SUPERFICIE_ELEVADA, border_radius=12, padding=8,
                        content=ft.Row(spacing=4, vertical_alignment=ft.CrossAxisAlignment.CENTER,
                                       controls=controles))


def resumen_victorias(total, completadas, prioridades_hechas, prioridades_total, adicionales):
    def metrica(titulo, valor, icono, color):
        return ft.Container(col=4, bgcolor=Colores.SUPERFICIE_ELEVADA, border_radius=12, padding=10,
                            content=ft.Column(spacing=4, controls=[
                                ft.Icon(icono, color=color, size=19),
                                ft.Text(valor, size=18, weight=ft.FontWeight.BOLD),
                                ft.Text(titulo, size=11, color=Colores.TEXTO_SECUNDARIO),
                            ]))
    return ft.Container(bgcolor=Colores.SUPERFICIE, border_radius=16, padding=16,
        content=ft.Column(spacing=10, controls=[
            ft.Row(controls=[ft.Icon(ft.Icons.EMOJI_EVENTS_OUTLINED, color=Colores.PRIORIDAD),
                ft.Text("Cada avance cuenta", size=18, weight=ft.FontWeight.W_600, expand=True)]),
            ft.Text(f"{completadas} de {total} victorias completadas hoy", color=Colores.TEXTO_SECUNDARIO),
            ft.ResponsiveRow(spacing=6, run_spacing=6, controls=[
                metrica("Prioridades", f"{prioridades_hechas}/{prioridades_total}", ft.Icons.TRACK_CHANGES, Colores.PRIORIDAD),
                metrica("Adicionales", str(adicionales), ft.Icons.STAR_OUTLINE, Colores.PRIORIDAD),
                metrica("Completadas", str(completadas), ft.Icons.CHECK_CIRCLE_OUTLINE, Colores.PROGRESO),
            ]),
        ]))


def tarjeta_area(categoria, hechas, total):
    return ft.Container(bgcolor=Colores.SUPERFICIE, border_radius=12, padding=12,
        content=ft.Row(spacing=10, controls=[
            ft.Icon(ft.Icons.GRID_VIEW, color=Colores.PROGRESO, size=20),
            ft.Column(expand=True, spacing=2, controls=[
                ft.Text(f"{categoria} · {hechas}/{total}", weight=ft.FontWeight.W_600),
                ft.Text("Victorias completadas", size=12, color=Colores.TEXTO_SECUNDARIO),
            ]),
        ]))
