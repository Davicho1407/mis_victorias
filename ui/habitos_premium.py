"""Controles visuales de Hábitos; no realizan consultas ni escrituras."""
from datetime import timedelta

import flet as ft
from logica import DIAS, programado
from ui.diseno_premium import icono_suave
from ui.tema import Colores


def texto_racha(dias):
    return f"🔥 {dias} día{'s' if dias != 1 else ''}"


def chip_racha(dias):
    """Etiqueta dorada «🔥 N días»."""
    return ft.Container(bgcolor=Colores.PRIORIDAD_SUAVE, border_radius=10,
                        padding=ft.Padding.symmetric(vertical=3, horizontal=8),
                        tooltip=f"Racha: {dias} día{'s' if dias != 1 else ''} programado{'s' if dias != 1 else ''} seguidos",
                        content=ft.Text(texto_racha(dias), size=12, color=Colores.PRIORIDAD,
                                        weight=ft.FontWeight.W_600))


def tarjeta_progreso(completados, total, racha=0):
    """Anillo del día (como en Inicio) con el detalle de hábitos completados."""
    valor = completados / total if total else 0
    detalle = f"{completados} de {total} hábitos completados"
    porcentaje = f"{valor:.0%}" if total else "Sin datos"
    anillo = ft.Semantics(label="Progreso de hábitos", value=detalle, content=ft.Stack(
        width=96, height=96, alignment=ft.Alignment.CENTER, controls=[
            ft.ProgressRing(width=96, height=96, value=valor, stroke_width=11, color=Colores.PROGRESO,
                            bgcolor=Colores.SUPERFICIE_ELEVADA, stroke_cap=ft.StrokeCap.ROUND),
            ft.Text(porcentaje, size=16 if total else 12, weight=ft.FontWeight.W_700),
        ]))
    return ft.Container(bgcolor=Colores.SUPERFICIE, border_radius=28, padding=18,
        content=ft.Row(spacing=18, vertical_alignment=ft.CrossAxisAlignment.CENTER, controls=[
            anillo,
            ft.Column(expand=True, spacing=4, controls=[
                ft.Text("TU PROGRESO DE HOY", color=Colores.PROGRESO, size=12, weight=ft.FontWeight.W_600),
                ft.Text(detalle, size=18, weight=ft.FontWeight.W_600),
                ft.Text("Hábitos programados hoy" if total else "Sin hábitos programados hoy", size=12,
                        color=Colores.TEXTO_SECUNDARIO),
                *([ft.Row(spacing=6, controls=[chip_racha(racha),
                                               ft.Text("con todos tus hábitos", size=12,
                                                       color=Colores.TEXTO_SECUNDARIO)])] if racha else []),
            ]),
        ]))


def tarjeta_habito(habito, dias, hoy_programado, completado, al_cambiar, al_activo, racha=0,
                   al_editar=None, al_eliminar=None):
    activo = bool(habito["activo"])
    estado = "Pausado" if not activo else ("Completado hoy" if completado else "Pendiente hoy") if hoy_programado else "No programado hoy"
    nombre, identificador = habito["nombre"], habito["id"]
    color = Colores.PROGRESO if activo else Colores.TEXTO_SECUNDARIO
    gestion = ft.TextButton(content="Pausar" if activo else "Reactivar",
                            icon=ft.Icons.PAUSE if activo else ft.Icons.PLAY_ARROW,
                            style=ft.ButtonStyle(color=Colores.TEXTO_SECUNDARIO if activo else Colores.PROGRESO,
                                                 shape=ft.StadiumBorder()),
                            on_click=lambda e: al_activo(identificador, not activo))
    cabecera = [icono_suave(ft.Icons.SELF_IMPROVEMENT, color, 40),
        ft.Column(expand=True, spacing=2, controls=[
            ft.Text(nombre, size=16, weight=ft.FontWeight.W_600,
                    color=Colores.TEXTO if activo else Colores.TEXTO_SECUNDARIO),
            ft.Text(f"{habito.get('categoria') or 'Personal'} · {dias}", size=12, color=Colores.TEXTO_SECUNDARIO)])]
    if hoy_programado:
        cabecera.append(ft.Checkbox(value=completado, tooltip=f"Cumplimiento de {nombre}",
            shape=ft.CircleBorder(), fill_color=Colores.PROGRESO, check_color=Colores.FONDO,
            border_side=ft.BorderSide(2, Colores.PROGRESO),
            semantics_label=f"{'Desmarcar' if completado else 'Marcar como hecho'}: {nombre}",
            on_change=lambda e: al_cambiar(identificador, bool(e.control.value))))
    return ft.Container(bgcolor=Colores.SUPERFICIE, border_radius=24, padding=16,
        content=ft.Column(spacing=6, horizontal_alignment=ft.CrossAxisAlignment.STRETCH, controls=[
            ft.Row(spacing=12, controls=cabecera),
            ft.Row(spacing=4, controls=[ft.Text(estado, expand=True, size=12,
                color=Colores.PROGRESO if activo and completado else Colores.TEXTO_SECUNDARIO),
                *([chip_racha(racha)] if activo and racha else []), gestion,
                *([ft.PopupMenuButton(icon=ft.Icons.MORE_VERT, tooltip=f"Opciones de {nombre}", items=[
                    ft.PopupMenuItem(content="Editar", icon=ft.Icons.EDIT_OUTLINED,
                                     on_click=lambda e: al_editar(habito)),
                    ft.PopupMenuItem(content="Eliminar", icon=ft.Icons.DELETE_OUTLINE,
                                     on_click=lambda e: al_eliminar(habito)),
                ])] if al_editar and al_eliminar else [])]),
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
    return ft.Container(bgcolor=Colores.SUPERFICIE, border_radius=24, padding=16,
        content=ft.Column(spacing=10, controls=[ft.Row(controls=[
            ft.Text("Seguimiento semanal", expand=True, size=16, weight=ft.FontWeight.W_600),
            ft.TextButton(content="Ver Semana", on_click=al_semana)]),
            ft.Row(spacing=2, controls=columnas),
            ft.Text("Según la programación actual de hábitos activos.", size=12, color=Colores.TEXTO_SECUNDARIO),
        ]))
