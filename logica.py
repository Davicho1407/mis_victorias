"""Reglas puras de Mis Victorias: fáciles de probar sin Supabase ni Flet."""

from datetime import date, timedelta

DIAS = [
    (1, "Lun"), (2, "Mar"), (3, "Mié"), (4, "Jue"),
    (5, "Vie"), (6, "Sáb"), (7, "Dom"),
]

CATEGORIAS = [
    "DIIA", "Shorts", "Estudio", "Portafolio",
    "HolaVeci", "Entrenamiento", "Personal",
]


def programado(habito: dict, dia: date) -> bool:
    """¿Un hábito corresponde al día? ISO: lunes=1, domingo=7."""
    return dia.isoweekday() in (habito.get("dias_semana") or [])


def periodo_semana(fin: date | None = None) -> list[date]:
    """Últimos siete días, incluido hoy."""
    fin = fin or date.today()
    return [fin - timedelta(days=6 - i) for i in range(7)]


def contadores(tareas: list[dict]) -> tuple[int, int]:
    return sum(bool(t.get("completada")) for t in tareas), len(tareas)


def resumen_habitos(habitos: list[dict], completados: set[tuple[str, str]], dia: date) -> tuple[int, int]:
    """Recibe {(habito_id, 'YYYY-MM-DD')} para los hábitos marcados."""
    activos = [h for h in habitos if h.get("activo") and programado(h, dia)]
    hechos = sum((h["id"], dia.isoformat()) in completados for h in activos)
    return hechos, len(activos)
