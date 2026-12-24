"""«Lo que necesita tu atención»: reúne lo pendiente de hoy para la campana de
la barra superior y compone el texto del resumen de la mañana.

Solo lee datos. Cada consulta va por separado: si una falla, el resto se
muestra igual y se marca la lista como incompleta (nunca se inventan datos).
"""

import time as reloj
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from logica import ZONA, fecha_hoy, programado
from services.paralelo import en_paralelo
from services.repositorio_eventos import convertir_instante

# Pantallas a las que lleva cada fila (mismos números que ui/pantallas/contexto.py).
INICIO, AGENDA, HABITOS, VICTORIAS, APRENDER = range(5)
MAXIMO_TAREAS = 5          # filas por grupo de tareas; el resto se resume en «y N más»
VIGENCIA_SEGUNDOS = 120    # la campana reutiliza los datos durante 2 minutos


@dataclass(frozen=True)
class Elemento:
    tipo: str        # vencida, tarea, evento, habitos, repaso, sesion, mas
    titulo: str
    detalle: str
    pantalla: int
    urgente: bool = False


def _filas(resultado):
    """Los repositorios devuelven (filas, hay_mas); valida la forma."""
    filas, mas = resultado
    if not isinstance(filas, list):
        raise TypeError("Respuesta inválida")
    return filas, bool(mas)


def _hora_local(valor):
    return convertir_instante(valor).astimezone(ZONA)


def _grupo_tareas(filas, mas, tipo, detalle, urgente):
    elementos = [Elemento(tipo, str(t.get("titulo") or "(Sin título)"), detalle(t), AGENDA, urgente)
                 for t in filas[:MAXIMO_TAREAS]]
    restantes = len(filas) - MAXIMO_TAREAS
    if restantes > 0 or mas:
        texto = f"y {restantes}{'+' if mas else ''} más" if restantes > 0 else "y más"
        elementos.append(Elemento("mas", texto, "Ver todas en Agenda", AGENDA, urgente))
    return elementos


def recopilar(ctx, ahora=None):
    """Devuelve (elementos, completo). ``completo`` es False si alguna consulta falló."""
    usuario, hoy = ctx.usuario_id, fecha_hoy()
    ahora = ahora or datetime.now(timezone.utc)
    elementos, completo = [], True
    repo_aprendizaje = getattr(ctx, "repo_aprendizaje", None)
    consultas = dict(
        vencidas=lambda: ctx.repo_tareas.consultar(usuario, estado=False, antes=hoy, pagina=0),
        tareas=lambda: ctx.repo_tareas.consultar(usuario, estado=False, fecha=hoy, pagina=0),
        eventos=lambda: ctx.repo_eventos.del_dia(usuario, hoy, pagina=0),
        habitos=lambda: ctx.repo.consultar_habitos(usuario, solo_activos=True),
        marcas=lambda: ctx.repo.consultar_marcas(usuario, hoy.isoformat(), hoy.isoformat()),
    )
    if repo_aprendizaje is not None:
        consultas.update(tarjetas=lambda: repo_aprendizaje.tarjetas_pendientes(usuario, hoy),
                         sesion=lambda: repo_aprendizaje.sesion_abierta(usuario))
    r = en_paralelo(**consultas)  # todas a la vez; cada bloque trata su propio error

    try:
        filas, mas = _filas(r["vencidas"].valor())
        elementos += _grupo_tareas(filas, mas, "vencida",
                                   lambda t: f"Vencida · {t.get('fecha_objetivo')}", True)
    except Exception:
        completo = False

    try:
        filas, mas = _filas(r["tareas"].valor())
        elementos += _grupo_tareas(filas, mas, "tarea", lambda t: "Para hoy", False)
    except Exception:
        completo = False

    try:
        filas, _ = _filas(r["eventos"].valor())
        for evento in filas:
            inicio = convertir_instante(evento["inicio"])
            fin = convertir_instante(evento["fin"]) if evento.get("fin") else inicio
            if fin < ahora:
                continue  # ya pasó
            en_curso = inicio <= ahora
            lugar = f" · {evento['ubicacion']}" if evento.get("ubicacion") else ""
            elementos.append(Elemento("evento", str(evento.get("titulo") or "(Sin título)"),
                                      ("En curso" if en_curso else f"Hoy a las {_hora_local(evento['inicio']):%H:%M}") + lugar,
                                      AGENDA, en_curso))
    except Exception:
        completo = False

    try:
        habitos = [h for h in r["habitos"].valor() if programado(h, hoy)]
        marcas = r["marcas"].valor()
        faltan = [h["nombre"] for h in habitos if (h["id"], hoy.isoformat()) not in marcas]
        if faltan:
            elementos.append(Elemento("habitos", f"Te faltan {len(faltan)} hábito{'s' if len(faltan) != 1 else ''}",
                                      ", ".join(faltan[:4]) + ("…" if len(faltan) > 4 else ""), HABITOS))
    except Exception:
        completo = False

    if repo_aprendizaje is not None:
        try:
            tarjetas = r["tarjetas"].valor()
            if not isinstance(tarjetas, list):
                raise TypeError("Respuesta inválida")
            if tarjetas:
                elementos.append(Elemento("repaso", f"{len(tarjetas)} tarjeta{'s' if len(tarjetas) != 1 else ''} para repasar",
                                          "Repaso espaciado de hoy", APRENDER))
        except Exception:
            completo = False
        try:
            sesion = r["sesion"].valor()
            if isinstance(sesion, dict):
                desde = _hora_local(sesion["inicio"])
                elementos.append(Elemento("sesion", "Sesión de estudio en curso",
                                          f"Empezó a las {desde:%H:%M}. Termínala para guardarla.", APRENDER, True))
        except Exception:
            completo = False

    return elementos, completo


def cantidad(elementos):
    """Número de la campana: cada fila cuenta una vez; «y N más» suma N."""
    total = 0
    for e in elementos:
        if e.tipo == "mas":
            digitos = "".join(c for c in e.titulo if c.isdigit())
            total += int(digitos) if digitos else 1
        else:
            total += 1
    return total


class Atencion:
    """Guarda lo recopilado unos minutos para no consultar en cada redibujo."""

    def __init__(self, vigencia=VIGENCIA_SEGUNDOS, reloj_segundos=reloj.monotonic):
        self.vigencia = vigencia
        self.reloj = reloj_segundos
        self._datos = None
        self._momento = 0.0
        self._usuario = None

    def invalidar(self):
        self._datos = None

    def obtener(self, ctx):
        """Devuelve (elementos, completo, recien_calculado)."""
        vigente = (self._datos is not None and self._usuario == ctx.usuario_id
                   and self.reloj() - self._momento < self.vigencia)
        if vigente:
            return (*self._datos, False)
        self._datos = recopilar(ctx)
        self._momento, self._usuario = self.reloj(), ctx.usuario_id
        return (*self._datos, True)


# ------------------------------------------------------------ resumen de la mañana
def componer_resumen(dia, hoy, tareas_pendientes, eventos, habitos):
    """Texto del resumen de la mañana de ``dia``.

    ``tareas_pendientes``: tareas sin completar (con fecha) conocidas al programar.
    Las vencidas solo se cuentan para el día de hoy o el siguiente aviso, porque
    más adelante pueden haberse completado. Devuelve (titulo, cuerpo, lineas).
    """
    del_dia = [t for t in tareas_pendientes if t.get("fecha_objetivo") == dia.isoformat()]
    es_proximo = dia <= hoy + timedelta(days=1)
    vencidas = [t for t in tareas_pendientes
                if es_proximo and t.get("fecha_objetivo") and t["fecha_objetivo"] < dia.isoformat()]
    eventos_dia = sorted((e for e in eventos if _hora_local(e["inicio"]).date() == dia),
                         key=lambda e: convertir_instante(e["inicio"]))
    programados = [h for h in habitos if programado(h, dia)]

    partes = []
    if del_dia:
        partes.append(f"{len(del_dia)} tarea{'s' if len(del_dia) != 1 else ''}")
    if vencidas:
        partes.append(f"{len(vencidas)} vencida{'s' if len(vencidas) != 1 else ''}")
    if eventos_dia:
        primero = eventos_dia[0]
        partes.append(f"{primero.get('titulo') or 'Evento'} {_hora_local(primero['inicio']):%H:%M}"
                      + (f" (+{len(eventos_dia) - 1})" if len(eventos_dia) > 1 else ""))
    if programados:
        partes.append(f"{len(programados)} hábito{'s' if len(programados) != 1 else ''}")

    lineas = [f"{_hora_local(e['inicio']):%H:%M} · {e.get('titulo') or 'Evento'}" for e in eventos_dia]
    lineas += [f"Vencida: {t.get('titulo') or '(Sin título)'}" for t in vencidas]
    lineas += [f"Tarea: {t.get('titulo') or '(Sin título)'}" for t in del_dia]
    if programados:
        lineas.append("Hábitos: " + ", ".join(h["nombre"] for h in programados))

    titulo = "Buenos días · tu plan de hoy"
    cuerpo = " · ".join(partes) if partes else "Día libre de pendientes. Elige tus 3 prioridades."
    return titulo, cuerpo, lineas[:7]
