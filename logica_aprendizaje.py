"""Reglas puras del módulo Aprendizaje: sin Supabase ni Flet, fáciles de probar."""

import math
import unicodedata
from datetime import date, datetime, time, timedelta

from logica import ZONA

ESTADOS_TEMA = ("pendiente", "en_curso", "dominado")
ETIQUETAS_ESTADO = {"pendiente": "Pendiente", "en_curso": "En curso", "dominado": "Dominado"}

# Igual que el CHECK de sesiones_estudio: una sesión dura entre 1 s y 24 h.
DURACION_MAXIMA = 24 * 60 * 60


def duracion_segundos(inicio: datetime, fin: datetime) -> int:
    """Segundos entre dos instantes con zona, acotados a 1 s … 24 h."""
    if inicio.tzinfo is None or fin.tzinfo is None:
        raise ValueError("Los instantes deben tener zona horaria")
    segundos = int((fin - inicio).total_seconds())
    if segundos < 1:
        raise ValueError("El final debe ser posterior al inicio")
    return min(segundos, DURACION_MAXIMA)


def formato_reloj(segundos: int) -> str:
    """Temporizador en marcha: 0:04:09, 1:25:00."""
    segundos = max(0, int(segundos))
    horas, resto = divmod(segundos, 3600)
    minutos, seg = divmod(resto, 60)
    return f"{horas}:{minutos:02}:{seg:02}"


def formato_duracion(segundos: int) -> str:
    """Totales legibles: '45 min', '2 h', '1 h 05 min'."""
    minutos = max(0, int(segundos)) // 60
    if minutos == 0:
        return "0 min" if not segundos else "menos de 1 min"
    horas, minutos = divmod(minutos, 60)
    if not horas:
        return f"{minutos} min"
    return f"{horas} h" if not minutos else f"{horas} h {minutos:02} min"


def lunes_de(fecha: date) -> date:
    return fecha - timedelta(days=fecha.weekday())


def rango_semana(lunes: date) -> tuple[datetime, datetime]:
    """Instantes [lunes 00:00, lunes siguiente 00:00) en la zona de la app."""
    desde = datetime.combine(lunes, time.min, ZONA)
    return desde, datetime.combine(lunes + timedelta(days=7), time.min, ZONA)


def instante(valor) -> datetime:
    """Acepta el texto ISO que devuelve Supabase o un datetime con zona."""
    dt = datetime.fromisoformat(valor) if isinstance(valor, str) else valor
    if not isinstance(dt, datetime) or dt.tzinfo is None:
        raise ValueError("Instante inválido")
    return dt


def segundos_por_dia(sesiones: list[dict], lunes: date) -> list[int]:
    """Siete totales desde `lunes` (sirve cualquier primer día, p. ej. los
    últimos 7 días de Semana). Cada sesión cerrada cuenta entera en el día
    local en que empezó; las abiertas no cuentan todavía."""
    totales = [0] * 7
    for sesion in sesiones:
        if not sesion.get("fin") or not sesion.get("duracion_seg"):
            continue
        dia = instante(sesion["inicio"]).astimezone(ZONA).date()
        indice = (dia - lunes).days
        if 0 <= indice < 7:
            totales[indice] += int(sesion["duracion_seg"])
    return totales


# ------------------------------------------------- integración con la app
CATEGORIA_VICTORIA_ESTUDIO = "Estudio"
SEGUNDOS_MINIMOS_VICTORIA = 5 * 60  # sesiones más cortas no crean victoria
LIMITE_TITULO_VICTORIA = 160


def merece_victoria(duracion_seg) -> bool:
    return int(duracion_seg or 0) >= SEGUNDOS_MINIMOS_VICTORIA


def titulo_victoria_estudio(tema: str | None, duracion_seg: int) -> str:
    """'Estudié «Listas» · 25 min' (o 'Sesión de estudio · 25 min'), máx. 160 caracteres."""
    sufijo = f" · {formato_duracion(duracion_seg)}"
    tema = (tema or "").strip()
    if not tema:
        return f"Sesión de estudio{sufijo}"
    disponible = LIMITE_TITULO_VICTORIA - len(sufijo) - len("Estudié «»")
    if len(tema) > disponible:
        tema = tema[:disponible - 1].rstrip() + "…"
    return f"Estudié «{tema}»{sufijo}"


def progreso_temas(temas: list[dict]) -> tuple[int, int]:
    """(temas dominados, total)."""
    return sum(t.get("estado") == "dominado" for t in temas), len(temas)


# ------------------------------------------------------------ repaso SM-2
# (etiqueta del botón, calificación SM-2 de 0 a 5)
CALIFICACIONES = (("Otra vez", 1), ("Difícil", 3), ("Bien", 4), ("Fácil", 5))
FACILIDAD_INICIAL = 2.5
FACILIDAD_MINIMA = 1.3
INTERVALO_MAXIMO = 36500  # ~100 años, igual que el CHECK de la tabla


def programar_repaso(facilidad, repeticiones, intervalo, calidad, hoy: date):
    """Algoritmo SM-2. Devuelve (facilidad, repeticiones, intervalo_dias, proxima_revision).

    Con calidad < 3 la tarjeta vuelve a empezar (mañana) y su facilidad no cambia;
    con calidad >= 3 avanza 1 día, 6 días y luego intervalo × facilidad.
    """
    if type(calidad) is not int or not 0 <= calidad <= 5:
        raise ValueError("Calificación inválida")
    facilidad = float(facilidad)
    if calidad < 3:
        repeticiones, intervalo = 0, 1
    else:
        if repeticiones == 0:
            intervalo = 1
        elif repeticiones == 1:
            intervalo = 6
        else:
            intervalo = round(max(1, intervalo) * facilidad)
        repeticiones += 1
        facilidad += 0.1 - (5 - calidad) * (0.08 + (5 - calidad) * 0.02)
    facilidad = round(min(5.0, max(FACILIDAD_MINIMA, facilidad)), 2)
    intervalo = min(INTERVALO_MAXIMO, intervalo)
    return facilidad, repeticiones, intervalo, hoy + timedelta(days=intervalo)


def formato_intervalo(dias: int) -> str:
    """Texto corto para los botones de repaso: 'mañana', '6 d', '2 meses', '1 año'."""
    if dias <= 1:
        return "mañana"
    if dias < 30:
        return f"{dias} d"
    if dias < 365:
        meses = round(dias / 30)
        return "1 mes" if meses == 1 else f"{meses} meses"
    anios = round(dias / 365)
    return "1 año" if anios == 1 else f"{anios} años"


# ----------------------------------------------------------------- notas
def normalizar(texto: str) -> str:
    """Minúsculas y sin tildes, para buscar «programación» escribiendo «programacion»."""
    descompuesto = unicodedata.normalize("NFD", texto or "")
    return "".join(c for c in descompuesto if unicodedata.category(c) != "Mn").casefold()


def filtrar_notas(notas: list[dict], texto: str = "", tema_id=None) -> list[dict]:
    """Filtra por tema (None = todos, "" = sin tema) y por palabras en título o contenido."""
    palabras = normalizar(texto).split()
    resultado = []
    for nota in notas:
        if tema_id is not None and (nota.get("tema_id") or "") != tema_id:
            continue
        donde = normalizar(f"{nota.get('titulo', '')} {nota.get('contenido', '')}")
        if all(p in donde for p in palabras):
            resultado.append(nota)
    return resultado


# ------------------------------------------------------------------ XP y niveles
# La XP no se guarda: se calcula a partir de lo que ya está en la base, así que
# editar o borrar una sesión ajusta la XP sin datos que mantener sincronizados.
XP_POR_MINUTO = 1
XP_TEMA_DOMINADO = 50
XP_REPASO = 5
# (nivel desde el que aplica, nombre)
NOMBRES_NIVEL = ((1, "Aprendiz"), (3, "Explorador"), (5, "Constante"), (8, "Experto"),
                 (12, "Maestro"), (20, "Sabio"))


def calcular_xp(segundos_estudio: int, temas_dominados: int, repasos: int) -> int:
    return (max(0, int(segundos_estudio)) // 60 * XP_POR_MINUTO
            + max(0, temas_dominados) * XP_TEMA_DOMINADO + max(0, repasos) * XP_REPASO)


def xp_para_nivel(nivel: int) -> int:
    """XP total necesaria para llegar a ``nivel``: cada nivel cuesta 50 XP más que el anterior
    (nivel 2 = 100, nivel 3 = 250, nivel 4 = 450…)."""
    n = max(1, nivel) - 1
    return 100 * n + 25 * n * (n - 1)


def nombre_nivel(nivel: int) -> str:
    return next(nombre for desde, nombre in reversed(NOMBRES_NIVEL) if nivel >= desde)


def nivel_de(xp: int) -> dict:
    """Nivel alcanzado con ``xp`` y el avance hacia el siguiente."""
    xp = max(0, int(xp))
    nivel = 1
    while xp >= xp_para_nivel(nivel + 1):
        nivel += 1
    desde, hasta = xp_para_nivel(nivel), xp_para_nivel(nivel + 1)
    return {"nivel": nivel, "nombre": nombre_nivel(nivel), "xp": xp, "en_nivel": xp - desde,
            "necesaria": hasta - desde, "faltan": hasta - xp, "proporcion": (xp - desde) / (hasta - desde)}


# ------------------------------------------------------------- simulador de meta
MINUTOS_POR_TEMA_INICIAL = 120  # estimación mientras no haya temas dominados
DIAS_RITMO = 28


def minutos_por_tema(segundos_estudio: int, temas_dominados: int) -> int:
    """Lo que te cuesta dominar un tema, según tu historial (redondeado a 5 min)."""
    if temas_dominados <= 0 or segundos_estudio <= 0:
        return MINUTOS_POR_TEMA_INICIAL
    return max(15, round(segundos_estudio / 60 / temas_dominados / 5) * 5)


def ritmo_diario(sesiones: list[dict], hoy: date, dias: int = DIAS_RITMO) -> float:
    """Minutos de estudio por día en los últimos ``dias`` (incluido hoy)."""
    desde = hoy - timedelta(days=dias - 1)
    total = sum(int(s.get("duracion_seg") or 0) for s in sesiones
                if s.get("fin") and desde <= instante(s["inicio"]).astimezone(ZONA).date() <= hoy)
    return total / 60 / dias


def proyectar_fin(temas_pendientes: int, min_por_tema: int, min_por_dia: float, hoy: date):
    """Fecha estimada para terminar los temas pendientes; None si no hay ritmo."""
    if temas_pendientes <= 0:
        return hoy
    if min_por_dia <= 0:
        return None
    return hoy + timedelta(days=math.ceil(temas_pendientes * min_por_tema / min_por_dia))


# ------------------------------------------------------------- insignias
# (clave, emoji, nombre, descripción, estadística, meta). Se calculan de los
# datos: no hay nada que guardar. Las rachas usan la mejor racha histórica para
# que una insignia ganada no se pierda al cortar la racha.
INSIGNIAS = (
    ("primer_paso", "🌱", "Primer paso", "Termina tu primera sesión de estudio.", "sesiones", 1),
    ("horas_10", "⏱️", "10 horas", "Acumula 10 horas de estudio.", "minutos", 600),
    ("horas_50", "🏔️", "Medio centenar", "Acumula 50 horas de estudio.", "minutos", 3000),
    ("racha_7", "🔥", "Semana imparable", "Estudia 7 días seguidos.", "mejor_racha", 7),
    ("racha_30", "💎", "Mes de hierro", "Estudia 30 días seguidos.", "mejor_racha", 30),
    ("tema_1", "🎯", "Primer dominio", "Domina tu primer tema.", "dominados", 1),
    ("temas_10", "🧠", "Diez temas", "Domina 10 temas.", "dominados", 10),
    ("fase_1", "🏁", "Fase completa", "Domina todos los temas de una fase.", "fases_completas", 1),
    ("repasos_50", "🐘", "Memoria de elefante", "Repasa 50 tarjetas.", "repasos", 50),
    ("madrugador", "🌅", "Madrugador", "Empieza una sesión antes de las 7:00.", "madrugadas", 1),
    ("maraton", "🏃", "Maratón", "Estudia 2 horas en una sola sesión.", "sesion_mas_larga", 120),
)


def dias_de_estudio(sesiones: list[dict]) -> set[date]:
    return {instante(s["inicio"]).astimezone(ZONA).date() for s in sesiones
            if s.get("fin") and int(s.get("duracion_seg") or 0) > 0}


def racha_estudio(sesiones: list[dict], hoy: date) -> int:
    """Días seguidos con estudio hasta hoy; si hoy aún no estudiaste, cuenta hasta ayer."""
    dias = dias_de_estudio(sesiones)
    dia = hoy if hoy in dias else hoy - timedelta(days=1)
    racha = 0
    while dia in dias:
        racha += 1
        dia -= timedelta(days=1)
    return racha


def mejor_racha_estudio(sesiones: list[dict]) -> int:
    dias, mejor = dias_de_estudio(sesiones), 0
    for dia in dias:
        if dia - timedelta(days=1) not in dias:  # inicio de un tramo
            largo = 1
            while dia + timedelta(days=largo) in dias:
                largo += 1
            mejor = max(mejor, largo)
    return mejor


def fases_completas(temas: list[dict], semanas: list[dict]) -> int:
    fase_de_semana = {s["id"]: s["fase_id"] for s in semanas}
    por_fase = {}
    for tema in temas:
        fase = fase_de_semana.get(tema.get("semana_id"))
        if fase:
            por_fase.setdefault(fase, []).append(tema.get("estado") == "dominado")
    return sum(1 for estados in por_fase.values() if estados and all(estados))


def estadisticas_logros(sesiones, temas, semanas, repasos) -> dict:
    terminadas = [s for s in sesiones if s.get("fin") and int(s.get("duracion_seg") or 0) > 0]
    return {
        "sesiones": len(terminadas),
        "minutos": sum(int(s["duracion_seg"]) for s in terminadas) // 60,
        "mejor_racha": mejor_racha_estudio(terminadas),
        "dominados": sum(1 for t in temas if t.get("estado") == "dominado"),
        "fases_completas": fases_completas(temas, semanas),
        "repasos": repasos,
        "madrugadas": sum(1 for s in terminadas if instante(s["inicio"]).astimezone(ZONA).hour < 7),
        "sesion_mas_larga": max((int(s["duracion_seg"]) for s in terminadas), default=0) // 60,
    }


def evaluar_insignias(estadisticas: dict) -> list[dict]:
    resultado = []
    for clave, emoji, nombre, descripcion, dato, meta in INSIGNIAS:
        actual = int(estadisticas.get(dato, 0))
        resultado.append({"clave": clave, "emoji": emoji, "nombre": nombre, "descripcion": descripcion,
                          "actual": min(actual, meta), "meta": meta, "ganada": actual >= meta})
    return resultado
