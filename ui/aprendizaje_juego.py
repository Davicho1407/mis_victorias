"""Aprender como juego: tarjeta de nivel y XP, subida de nivel, meta semanal y simulador.

Solo presentación: los datos llegan ya calculados desde ControladorAprendizaje.
Los controles deslizantes actualizan sus textos en el acto, sin redibujar la pantalla.
"""
from datetime import timedelta

import flet as ft

from logica_aprendizaje import (
    XP_POR_MINUTO, XP_REPASO, XP_TEMA_DOMINADO, formato_duracion, nivel_de, proyectar_fin,
)
from ui.diseno_premium import progreso_inicio
from ui.tema import Colores, Tipografia

MESES = ("ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic")


def fecha_corta(dia):
    return f"{dia.day} {MESES[dia.month - 1]} {dia.year}"


def _refrescar(*controles):
    for control in controles:
        try:
            control.update()
        except Exception:
            pass  # sin página montada (pruebas)


def _chip(texto, color):
    return ft.Container(bgcolor=ft.Colors.with_opacity(0.14, color), border_radius=20,
                        padding=ft.Padding.symmetric(vertical=4, horizontal=10),
                        content=ft.Text(texto, size=12, color=color, weight=ft.FontWeight.W_600))


def insignia_nivel(nivel, tamano=64):
    return ft.Container(
        width=tamano, height=tamano, border_radius=tamano / 2, alignment=ft.Alignment.CENTER,
        gradient=ft.LinearGradient(begin=ft.Alignment.TOP_LEFT, end=ft.Alignment.BOTTOM_RIGHT,
                                   colors=[Colores.PRIORIDAD, "#9C7A3C"]),
        border=ft.Border.all(3, ft.Colors.with_opacity(0.35, Colores.TEXTO)),
        content=ft.Text(str(nivel), size=tamano * 0.42, weight=ft.FontWeight.W_800, color=Colores.FONDO),
        tooltip=f"Nivel {nivel}")


def tarjeta_nivel(info, xp_semana, victorias, insignias=None, al_ver_insignias=None, racha=0):
    """Cabecera de Aprender: nivel, barra de XP y logros.

    insignias: (ganadas, total); al tocar su chip se llama a al_ver_insignias()."""
    return ft.Container(
        border_radius=24, padding=16,
        gradient=ft.LinearGradient(begin=ft.Alignment.TOP_LEFT, end=ft.Alignment.BOTTOM_RIGHT,
                                   colors=[Colores.PRIORIDAD_SUAVE, Colores.SUPERFICIE]),
        border=ft.Border.all(1, ft.Colors.with_opacity(0.25, Colores.PRIORIDAD)),
        content=ft.Column(spacing=10, controls=[
            ft.Row(spacing=14, vertical_alignment=ft.CrossAxisAlignment.CENTER, controls=[
                insignia_nivel(info["nivel"]),
                ft.Column(expand=True, spacing=4, controls=[
                    ft.Text(f"NIVEL {info['nivel']}", size=12, color=Colores.PRIORIDAD,
                            weight=Tipografia.PESO_TITULO),
                    ft.Text(info["nombre"], size=20, weight=ft.FontWeight.W_700),
                    progreso_inicio(info["proporcion"], Colores.PRIORIDAD, "Progreso de nivel",
                                    f"{info['en_nivel']} de {info['necesaria']} XP"),
                    ft.Text(f"{info['en_nivel']} / {info['necesaria']} XP · faltan {info['faltan']} "
                            f"para el nivel {info['nivel'] + 1}", size=12, color=Colores.TEXTO_SECUNDARIO),
                ]),
            ]),
            ft.Row(wrap=True, spacing=6, run_spacing=6, controls=[
                _chip(f"⚡ +{xp_semana} XP esta semana", Colores.PROGRESO),
                _chip(f"⭐ {info['xp']} XP en total", Colores.PRIORIDAD),
                *([_chip(f"🏆 {victorias} victoria{'s' if victorias != 1 else ''} de estudio", Colores.PRIORIDAD)]
                  if victorias is not None else []),
                *([_chip(f"🔥 {racha} día{'s' if racha != 1 else ''} estudiando", Colores.PRIORIDAD)] if racha else []),
                *([ft.Container(content=_chip(f"🏅 {insignias[0]}/{insignias[1]} insignias", Colores.PROGRESO),
                                tooltip="Ver tus insignias", border_radius=20,
                                on_click=(lambda e: al_ver_insignias()) if al_ver_insignias else None)]
                  if insignias else []),
            ]),
            ft.Text(f"Ganas XP así: 1 min de estudio = {XP_POR_MINUTO} · tema dominado = {XP_TEMA_DOMINADO} "
                    f"· tarjeta repasada = {XP_REPASO}", size=11, color=Colores.TEXTO_SECUNDARIO),
        ]))


def mostrar_subida_nivel(page, info):
    mostrar_logros(page, info, [])


def mostrar_logros(page, info=None, nuevas=()):
    """Festejo de una subida de nivel (info) y/o de insignias recién ganadas."""
    if info is not None:
        protagonista = insignia_nivel(info["nivel"], 96)
        titulo = f"¡Subiste al nivel {info['nivel']}!"
        texto = f"Ahora eres {info['nombre']}. Cada minuto de estudio te acerca al siguiente."
    else:
        protagonista = ft.Text(nuevas[0]["emoji"], size=64)
        titulo = "¡Nueva insignia!" if len(nuevas) == 1 else f"¡{len(nuevas)} insignias nuevas!"
        texto = nuevas[0]["descripcion"] if len(nuevas) == 1 else "Sigue así: cada logro cuenta."
    animado = ft.Container(content=protagonista, scale=0.6,
                           animate_scale=ft.Animation(500, ft.AnimationCurve.ELASTIC_OUT))
    filas = [ft.Container(bgcolor=Colores.SUPERFICIE_ELEVADA, border_radius=14,
                          padding=ft.Padding.symmetric(vertical=6, horizontal=12),
                          content=ft.Row(tight=True, spacing=8, controls=[
                              ft.Text(i["emoji"], size=20), ft.Text(i["nombre"], weight=Tipografia.PESO_TITULO)]))
             for i in nuevas]
    page.show_dialog(ft.AlertDialog(
        modal=False, bgcolor=Colores.SUPERFICIE, shape=ft.RoundedRectangleBorder(radius=28),
        content=ft.Column(tight=True, spacing=12, horizontal_alignment=ft.CrossAxisAlignment.CENTER, controls=[
            ft.Text("🎉", size=32),
            animado,
            ft.Text(titulo, size=20, weight=ft.FontWeight.W_700, text_align=ft.TextAlign.CENTER),
            ft.Text(texto, color=Colores.TEXTO_SECUNDARIO, text_align=ft.TextAlign.CENTER),
            *([ft.Text("Insignias ganadas:" if info is not None else "", size=12,
                       color=Colores.TEXTO_SECUNDARIO)] if info is not None and filas else []),
            *filas,
        ]),
        actions_alignment=ft.MainAxisAlignment.CENTER,
        actions=[ft.Button(content="¡A por el siguiente!", bgcolor=Colores.PRIORIDAD, color=Colores.FONDO,
                           on_click=lambda e: page.pop_dialog())]))
    animado.scale = 1
    _refrescar(animado)


def vitrina_insignias(insignias):
    """Cuadrícula de insignias: las ganadas a todo color, las demás con su avance."""
    def ficha(i):
        ganada = i["ganada"]
        return ft.Container(
            col={"xs": 4, "md": 3}, bgcolor=Colores.SUPERFICIE_ELEVADA if ganada else Colores.SUPERFICIE,
            border_radius=16, padding=10, tooltip=i["descripcion"],
            border=ft.Border.all(1, ft.Colors.with_opacity(0.5 if ganada else 0.1, Colores.PRIORIDAD)),
            content=ft.Column(spacing=4, horizontal_alignment=ft.CrossAxisAlignment.CENTER, controls=[
                ft.Text(i["emoji"], size=30, opacity=1 if ganada else 0.3),
                ft.Text(i["nombre"], size=12, weight=Tipografia.PESO_TITULO, text_align=ft.TextAlign.CENTER,
                        color=Colores.TEXTO if ganada else Colores.TEXTO_SECUNDARIO, max_lines=2),
                ft.Text("✓ Ganada" if ganada else f"{i['actual']}/{i['meta']}", size=11,
                        color=Colores.PROGRESO if ganada else Colores.TEXTO_SECUNDARIO),
            ]))
    ganadas = sum(1 for i in insignias if i["ganada"])
    return ft.Column(spacing=8, controls=[
        ft.Text(f"{ganadas} de {len(insignias)} ganadas · mantén pulsada una para ver cómo conseguirla.",
                size=12, color=Colores.TEXTO_SECUNDARIO),
        ft.ResponsiveRow(spacing=8, run_spacing=8, controls=[ficha(i) for i in insignias]),
    ])


def meta_semanal(segundos_semana, meta_minutos, dias_restantes, al_cambiar_meta):
    """Anillo de la meta de horas de la semana y control para cambiarla."""
    proporcion = min(1.0, segundos_semana / 60 / meta_minutos) if meta_minutos else 0
    faltan = max(0, meta_minutos * 60 - segundos_semana)
    if faltan == 0:
        detalle = "🎉 ¡Meta de la semana cumplida!"
    elif dias_restantes > 0:
        detalle = (f"Te faltan {formato_duracion(faltan)}: unos "
                   f"{formato_duracion(-(-faltan // dias_restantes))} al día hasta el domingo.")
    else:
        detalle = f"Te faltaron {formato_duracion(faltan)}."
    etiqueta = ft.Text(f"Meta: {meta_minutos / 60:g} h por semana", weight=Tipografia.PESO_TITULO)

    def mover(e):
        etiqueta.value = f"Meta: {float(e.control.value):g} h por semana"
        _refrescar(etiqueta)

    return ft.Column(spacing=8, controls=[
        ft.Row(spacing=16, vertical_alignment=ft.CrossAxisAlignment.CENTER, controls=[
            ft.Stack(width=96, height=96, alignment=ft.Alignment.CENTER, controls=[
                ft.ProgressRing(value=proporcion, width=96, height=96, stroke_width=10,
                                color=Colores.PROGRESO, bgcolor=Colores.SUPERFICIE_ELEVADA,
                                semantics_label="Avance de la meta semanal"),
                ft.Text(f"{round(proporcion * 100)}%", size=20, weight=ft.FontWeight.W_700),
            ]),
            ft.Column(expand=True, spacing=4, controls=[
                etiqueta,
                ft.Text(f"{formato_duracion(segundos_semana)} de {formato_duracion(meta_minutos * 60)}",
                        color=Colores.TEXTO_SECUNDARIO),
                ft.Text(detalle, size=12, color=Colores.PROGRESO if faltan == 0 else Colores.TEXTO_SECUNDARIO),
            ]),
        ]),
        ft.Slider(min=0.5, max=40, divisions=79, value=meta_minutos / 60, label="{value} h",
                  active_color=Colores.PROGRESO, on_change=mover,
                  on_change_end=lambda e: al_cambiar_meta(round(float(e.control.value) * 60))),
    ])


def simulador(fases, xp_actual, min_por_tema, ritmo, hoy, minutos_iniciales, al_mover):
    """«¿Y si estudio X minutos al día?»: fecha de fin, días ganados, XP y nivel.

    fases: lista de (id, nombre, temas pendientes) con al menos un tema pendiente.
    al_mover(minutos, fase_id): recuerda la elección para el próximo redibujo.
    """
    if not fases:
        return [ft.Text("Crea temas en Ruta para simular cuándo terminarás cada fase.",
                        color=Colores.TEXTO_SECUNDARIO)]
    estado = {"fase": fases[0][0], "minutos": minutos_iniciales}
    selector = ft.Dropdown(label="Fase a simular", value=estado["fase"],
                           options=[ft.DropdownOption(key=i, text=n) for i, n, _ in fases])
    a_tu_ritmo = ft.Text("", color=Colores.TEXTO_SECUNDARIO)
    etiqueta = ft.Text("", weight=Tipografia.PESO_TITULO)
    resultado = ft.Text("", size=18, weight=ft.FontWeight.W_700, color=Colores.PRIORIDAD)
    extra = ft.Text("", color=Colores.TEXTO_SECUNDARIO)

    def calcular():
        nombre, pendientes = next((n, p) for i, n, p in fases if i == estado["fase"])
        minutos = estado["minutos"]
        actual = proyectar_fin(pendientes, min_por_tema, ritmo, hoy)
        a_tu_ritmo.value = (f"A tu ritmo actual ({ritmo:.0f} min/día) terminas «{nombre}» el {fecha_corta(actual)}."
                            if actual else "Aún no tienes ritmo: estudia unos días y aquí verás tu fecha real.")
        etiqueta.value = f"Si estudio {minutos} min al día…"
        fin = proyectar_fin(pendientes, min_por_tema, minutos, hoy)
        dias = (fin - hoy).days
        comparacion = ""
        if actual:
            diferencia = (actual - fin).days
            comparacion = (f" · {diferencia} días antes" if diferencia > 0
                           else f" · {-diferencia} días después" if diferencia < 0 else " · igual que ahora")
        resultado.value = f"🏁 Terminarías el {fecha_corta(fin)}{comparacion}"
        xp_extra = pendientes * (min_por_tema * XP_POR_MINUTO + XP_TEMA_DOMINADO)
        futuro = nivel_de(xp_actual + xp_extra)
        victorias = dias if minutos >= 5 else 0
        extra.value = (f"En {dias} días: ≈ {victorias} victorias de estudio, +{xp_extra} XP y llegarías al "
                       f"nivel {futuro['nivel']} · {futuro['nombre']}.")

    def mover(e):
        estado["minutos"] = int(float(e.control.value))
        calcular()
        al_mover(estado["minutos"], estado["fase"])
        _refrescar(etiqueta, resultado, extra)

    def elegir(e):
        estado["fase"] = e.control.value
        calcular()
        al_mover(estado["minutos"], estado["fase"])
        _refrescar(a_tu_ritmo, resultado, extra)

    selector.on_select = elegir
    calcular()
    return [
        selector,
        a_tu_ritmo,
        ft.Text(f"Según tu historial, dominar un tema te lleva ≈ {formato_duracion(min_por_tema * 60)}.",
                size=12, color=Colores.TEXTO_SECUNDARIO),
        etiqueta,
        ft.Slider(min=5, max=240, divisions=47, value=estado["minutos"], label="{value} min",
                  active_color=Colores.PRIORIDAD, on_change=mover),
        ft.Container(bgcolor=Colores.SUPERFICIE_ELEVADA, border_radius=16, padding=12,
                     content=ft.Column(spacing=4, controls=[resultado, extra])),
    ]


def dias_restantes_semana(hoy, lunes):
    """Días que quedan de la semana mostrada, contando hoy (0 si ya pasó)."""
    domingo = lunes + timedelta(days=6)
    if hoy > domingo:
        return 0
    return (domingo - max(hoy, lunes)).days + 1
