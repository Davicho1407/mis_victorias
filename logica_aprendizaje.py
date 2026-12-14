"""Reglas puras del módulo Aprendizaje: sin Supabase ni Flet, fáciles de probar."""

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
    """Siete totales (lunes→domingo). Cada sesión cerrada cuenta entera en el
    día local en que empezó; las abiertas no cuentan todavía."""
    totales = [0] * 7
    for sesion in sesiones:
        if not sesion.get("fin") or not sesion.get("duracion_seg"):
            continue
        dia = instante(sesion["inicio"]).astimezone(ZONA).date()
        indice = (dia - lunes).days
        if 0 <= indice < 7:
            totales[indice] += int(sesion["duracion_seg"])
    return totales


def progreso_temas(temas: list[dict]) -> tuple[int, int]:
    """(temas dominados, total)."""
    return sum(t.get("estado") == "dominado" for t in temas), len(temas)
