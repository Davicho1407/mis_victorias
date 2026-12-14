"""Controles visuales de Hábitos; no realizan consultas ni escrituras."""
from datetime import timedelta
from math import pi

import flet as ft
import flet.canvas as cv
from logica import DIAS, programado
from ui.tema import Colores


def tarjeta_progreso(completados, total):
    valor = completados / total if total else 0
    detalle = f"{completados} de {total} hábitos completados"
    porcentaje = f"{valor:.0%}" if total else "Sin datos"
    trazo = lambda color: ft.Paint(color=color, stroke_width=6, style=ft.PaintingStyle.STROKE,
                                    stroke_cap=ft.StrokeCap.ROUND)
    formas = [cv.Circle(36, 36, 30, paint=trazo(Colores.SUPERFICIE_ELEVADA))]
    if valor >= 1:
        formas.append(cv.Circle(36, 36, 30, paint=trazo(Colores.PROGRESO)))
    elif valor > 0:
        formas.append(cv.Arc(6, 6, 60, 60, start_angle=-pi / 2, sweep_angle=2 * pi * valor,
                             use_center=False, paint=trazo(Colores.PROGRESO)))
    anillo = ft.Semantics(label="Progreso de hábitos", value=detalle, content=
        cv.Canvas(width=72, height=72, shapes=formas,
            content=ft.Container(width=72, height=72, alignment=ft.Alignment.CENTER,
                content=ft.Text(porcentaje, size=13, weight=ft.FontWeight.BOLD))))
    return ft.Container(bgcolor="#12372F", border_radius=16, padding=16,
        content=ft.Row(spacing=8, controls=[ft.Column(expand=True, spacing=5, controls=[
            ft.Text("TU PROGRESO DE HOY", color=Colores.PROGRESO, size=12),
            ft.Text(detalle, size=20, weight=ft.FontWeight.W_600),
            ft.Text("Hábitos programados hoy" if total else "Sin hábitos programados hoy", size=12,
                    color=Colores.TEXTO_SECUNDARIO)]), anillo]))


def tarjeta_habito(habito, dias, hoy_programado, completado, al_cambiar, al_activo):
    activo = bool(habito["activo"])
    estado = "Pausado" if not activo else ("Completado hoy" if completado else "Pendiente hoy") if hoy_programado else "No programado hoy"
    nombre, identificador = habito["nombre"], habito["id"]
    gestion = ft.Button(content="Pausar" if activo else "Reactivar", height=44, elevation=0,
                        bgcolor=Colores.SUPERFICIE_ELEVADA, color=Colores.PROGRESO,
                        on_click=lambda e: al_activo(identificador, not activo))
    cabecera = [ft.Icon(ft.Icons.SELF_IMPROVEMENT, color=Colores.PROGRESO if activo else Colores.TEXTO_SECUNDARIO),
        ft.Column(expand=True, spacing=2, controls=[ft.Text(nombre, size=16, weight=ft.FontWeight.W_600),
            ft.Text(f"{habito.get('categoria') or 'Personal'} · {dias}", size=12, color=Colores.TEXTO_SECUNDARIO)])]
    if hoy_programado:
        cabecera.append(ft.Checkbox(value=completado, tooltip=f"Cumplimiento de {nombre}",
            semantics_label=f"{'Desmarcar' if completado else 'Marcar como hecho'}: {nombre}",
            on_change=lambda e: al_cambiar(identificador, bool(e.control.value))))
    return ft.Container(bgcolor=Colores.SUPERFICIE_ELEVADA, border_radius=14, padding=16,
        content=ft.Column(spacing=4, horizontal_alignment=ft.CrossAxisAlignment.STRETCH, controls=[
            ft.Row(spacing=8, controls=cabecera),
            ft.Row(spacing=4, controls=[ft.Text(estado, expand=True, size=12,
                color=Colores.PROGRESO if activo and completado else Colores.TEXTO_SECUNDARIO), gestion]),
        ]))


def resumen_dias(dias):
    elegidos = set(dias or [])
    if elegidos == {numero for numero, _ in DIAS}:
        return "Todos los días"
    return ", ".join(etiqueta for numero, etiqueta in DIAS if numero in elegidos)


def datos_semana(habitos, marcas, fecha):
    """Semana actual según programación actual; no interpreta días futuros."""
    lunes = fecha - timedelta(days=fecha.weekday())
    activos = [h for h in habitos if h.get("activo")]
    resultado = []
    for i, (_, nombre) in enumerate(DIAS):
        dia = lunes + timedelta(days=i)
        programados = [h for h in activos if programado(h, dia)]
        hechos = sum((h["id"], dia.isoformat()) in marcas for h in programados)
        estado = ("Futuro" if dia > fecha else "Sin programación" if not programados else
                  "Con registros" if hechos else "Sin registros")
        resultado.append((nombre, dia, estado, hechos, len(programados)))
    return resultado


def seguimiento_semana(datos, al_semana):
    columnas = []
    for nombre, dia, estado, hechos, total in datos:
        color = Colores.PROGRESO if estado == "Con registros" else Colores.SUPERFICIE_ELEVADA
        simbolo = {"Con registros": "✓", "Sin registros": "○", "Sin programación": "–", "Futuro": "·"}[estado]
        detalle = f"{nombre} {dia.day}: {estado}" + (f", {hechos} de {total}" if estado == "Con registros" else "")
        columnas.append(ft.Column(expand=True, spacing=6, horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[ft.Text(nombre, size=11, color=Colores.TEXTO_SECUNDARIO),
                ft.Container(width=30, height=30, border_radius=15, bgcolor=color, tooltip=detalle,
                    alignment=ft.Alignment.CENTER, content=ft.Text(simbolo, size=12,
                    color=Colores.FONDO if estado == "Con registros" else Colores.TEXTO_SECUNDARIO))]))
    return ft.Container(bgcolor=Colores.SUPERFICIE, border_radius=16, padding=12,
        content=ft.Column(spacing=10, controls=[ft.Row(controls=[
            ft.Text("Seguimiento semanal", expand=True, size=18, weight=ft.FontWeight.W_600),
            ft.TextButton(content="Ver Semana", on_click=al_semana)]),
            ft.Row(spacing=2, controls=columnas),
            ft.Text("Según la programación actual de hábitos activos.", size=12, color=Colores.TEXTO_SECUNDARIO),
        ]))
