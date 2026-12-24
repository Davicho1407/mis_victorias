"""Reglas puras de Mis Victorias: fáciles de probar sin Supabase ni Flet."""

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

# Zona horaria única de la aplicación: todo "hoy" se calcula aquí.
ZONA = ZoneInfo("America/Guayaquil")


def fecha_hoy() -> date:
    """Fecha actual en la zona de la aplicación, sin depender del dispositivo."""
    return datetime.now(ZONA).date()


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
    fin = fin or fecha_hoy()
    return [fin - timedelta(days=6 - i) for i in range(7)]


def contadores(tareas: list[dict]) -> tuple[int, int]:
    return sum(bool(t.get("completada")) for t in tareas), len(tareas)


def resumen_habitos(habitos: list[dict], completados: set[tuple[str, str]], dia: date) -> tuple[int, int]:
    """Recibe {(habito_id, 'YYYY-MM-DD')} para los hábitos marcados."""
    activos = [h for h in habitos if h.get("activo") and programado(h, dia)]
    hechos = sum((h["id"], dia.isoformat()) in completados for h in activos)
    return hechos, len(activos)


# ------------------------------------------------------------------ rachas
DIAS_RACHA = 120  # cuántos días hacia atrás se consultan las marcas para las rachas


def _creado(habito: dict) -> date | None:
    """Fecha local en que se creó el hábito (None si no se conoce)."""
    valor = habito.get("created_at")
    if not valor:
        return None
    try:
        instante = datetime.fromisoformat(str(valor).replace("Z", "+00:00"))
    except ValueError:
        return None
    return instante.astimezone(ZONA).date() if instante.tzinfo else instante.date()


def racha_habito(habito: dict, marcas: set[tuple[str, str]], hoy: date, limite: int = DIAS_RACHA) -> int:
    """Días programados seguidos en que se cumplió el hábito, contando hacia atrás.

    Los días no programados no cortan la racha. Hoy, si aún no está hecho, no la
    corta (todavía hay tiempo): se empieza a contar desde ayer.
    """
    creado = _creado(habito)
    racha = 0
    for atras in range(limite):
        dia = hoy - timedelta(days=atras)
        if creado and dia < creado:
            break
        if not programado(habito, dia):
            continue
        if (habito["id"], dia.isoformat()) in marcas:
            racha += 1
        elif dia != hoy:
            break
    return racha


def racha_general(habitos: list[dict], marcas: set[tuple[str, str]], hoy: date, limite: int = DIAS_RACHA) -> int:
    """Días seguidos en que se cumplieron todos los hábitos programados.

    Solo cuentan los hábitos activos que ya existían ese día. Los días sin nada
    programado no cortan la racha, y hoy incompleto tampoco.
    """
    activos = [h for h in habitos if h.get("activo")]
    racha = 0
    for atras in range(limite):
        dia = hoy - timedelta(days=atras)
        del_dia = [h for h in activos if programado(h, dia) and not ((c := _creado(h)) and dia < c)]
        if not del_dia:
            if all((c := _creado(h)) and dia < c for h in activos):
                break  # antes de crear el primer hábito no hay más que contar
            continue
        if all((h["id"], dia.isoformat()) in marcas for h in del_dia):
            racha += 1
        elif dia != hoy:
            break
    return racha
