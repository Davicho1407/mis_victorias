"""Componentes de presentación para el resumen semanal."""
import flet as ft
from ui.tema import Colores


def barra_semanal(hechas, total, color, etiqueta):
    """Barra proporcional de altura acotada; los conteos originales no se alteran."""
    proporcion = max(0.0, min(1.0, hechas / total)) if total else 0
    completas = round(proporcion * 1000)
    segmentos = []
    if completas:
        segmentos.append(ft.Container(expand=completas, height=6, bgcolor=color))
    if completas < 1000:
        segmentos.append(ft.Container(expand=1000 - completas, height=6, bgcolor=Colores.SUPERFICIE_ELEVADA))
    return ft.Semantics(label=etiqueta, value=f"{hechas} de {total}", content=ft.Container(
        height=6, border_radius=3, clip_behavior=ft.ClipBehavior.HARD_EDGE,
        content=ft.Row(height=6, spacing=0, controls=segmentos)))


def tarjeta_semanal(titulo, icono, hechas, total, color, detalle):
    porcentaje = f"{hechas / total:.0%}" if total else "Sin datos"
    return ft.Container(bgcolor=Colores.SUPERFICIE, border_radius=16, padding=12,
        content=ft.Column(spacing=7, controls=[
            ft.Row(spacing=6, controls=[ft.Icon(icono, color=color, size=20),
                ft.Text(titulo, expand=True, size=13, weight=ft.FontWeight.W_600)]),
            ft.Text(porcentaje, size=22, color=color, weight=ft.FontWeight.BOLD),
            ft.Text(f"{hechas} de {total} {detalle}", size=12, color=Colores.TEXTO_SECUNDARIO),
            barra_semanal(hechas, total, color, titulo),
        ]))


def tarjeta_estudio(duracion, sesiones):
    """Tiempo de estudio de la semana; duracion=None si no se pudo consultar."""
    return ft.Container(bgcolor=Colores.SUPERFICIE, border_radius=16, padding=12,
        content=ft.Column(spacing=7, controls=[
            ft.Row(spacing=6, controls=[ft.Icon(ft.Icons.SCHOOL_OUTLINED, color=Colores.PROGRESO, size=20),
                ft.Text("Estudio de la semana", expand=True, size=13, weight=ft.FontWeight.W_600)]),
            ft.Text(duracion if duracion is not None else "Sin datos", size=22, color=Colores.PROGRESO,
                    weight=ft.FontWeight.BOLD),
            ft.Text(sesiones if duracion is not None else "No se pudieron consultar las sesiones",
                    size=12, color=Colores.TEXTO_SECUNDARIO),
        ]))


def fila_dia(dia, victorias, habitos, estudio=None):
    """estudio: texto con el tiempo estudiado ese día, o None para no mostrar la columna."""
    nombres = ("Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom")
    columna_estudio = [] if estudio is None else [ft.Column(expand=2, spacing=1, controls=[
        ft.Text("Estudio", size=11, color=Colores.TEXTO_SECUNDARIO),
        ft.Text(estudio)])]
    return ft.Container(padding=ft.Padding.symmetric(vertical=8, horizontal=4),
        content=ft.Row(spacing=6, controls=[
            ft.Column(expand=2, spacing=1, controls=[
                ft.Text(nombres[dia.weekday()], weight=ft.FontWeight.W_600),
                ft.Text(dia.strftime("%d/%m/%Y"), size=11, color=Colores.TEXTO_SECUNDARIO)]),
            ft.Column(expand=2, spacing=1, controls=[
                ft.Text("Victorias", size=11, color=Colores.TEXTO_SECUNDARIO),
                ft.Text(f"{victorias[0]}/{victorias[1]}")]),
            ft.Column(expand=2, spacing=1, controls=[
                ft.Text("Hábitos", size=11, color=Colores.TEXTO_SECUNDARIO),
                ft.Text(f"{habitos[0]}/{habitos[1]}")]),
            *columna_estudio,
        ]))
