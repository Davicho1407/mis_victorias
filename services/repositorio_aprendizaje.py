"""Acceso a la ruta de estudio y a las sesiones (tablas aprendizaje_* y sesiones_estudio).

Sigue el patrón de RepositorioTareas: valida antes de escribir, filtra
siempre por user_id y verifica cada escritura con fila_confirmada().
"""
from datetime import date, datetime, timezone

from logica_aprendizaje import ESTADOS_TEMA, duracion_segundos, instante
from services.errores_datos import ErrorValidacionDatos
from services.repositorio_tareas import fila_confirmada

LIMITE_LISTA = 500  # Una ruta personal no se acerca a este tamaño.


def _texto(valor, minimo, maximo, mensaje):
    valor = (valor or "").strip()
    if not minimo <= len(valor) <= maximo:
        raise ErrorValidacionDatos(mensaje)
    return valor


def _fecha(valor):
    if valor in (None, ""):
        return None
    try:
        return date.fromisoformat(valor if isinstance(valor, str) else valor.isoformat()).isoformat()
    except (ValueError, TypeError, AttributeError):
        raise ErrorValidacionDatos("Fecha inválida") from None


def _lista(respuesta):
    data = respuesta.data
    if not isinstance(data, list):
        raise RuntimeError("Respuesta inválida")
    return data


class RepositorioAprendizaje:
    def __init__(self, cliente):
        self.db = cliente

    # ----------------------------------------------------------- fases
    def listar_fases(self, usuario):
        return _lista(self.db.table("aprendizaje_fases")
                      .select("id,user_id,nombre,descripcion,orden,fecha_inicio,activa,created_at")
                      .eq("user_id", usuario).order("orden").order("created_at")
                      .limit(LIMITE_LISTA).execute())

    def crear_fase(self, usuario, nombre, descripcion="", orden=0, fecha_inicio=None):
        if type(orden) is not int or orden < 0:
            raise ErrorValidacionDatos("Orden inválido")
        datos = dict(user_id=usuario,
                     nombre=_texto(nombre, 1, 160, "El nombre debe tener entre 1 y 160 caracteres."),
                     descripcion=_texto(descripcion, 0, 2000, "La descripción no puede superar 2000 caracteres."),
                     orden=orden, fecha_inicio=_fecha(fecha_inicio))
        return fila_confirmada(self.db.table("aprendizaje_fases").insert(datos).execute(), usuario)

    # --------------------------------------------------------- semanas
    def listar_semanas(self, usuario, fase_ids):
        """Semanas de varias fases en una sola consulta."""
        if not fase_ids:
            return []
        return _lista(self.db.table("aprendizaje_semanas")
                      .select("id,user_id,fase_id,numero,objetivo,fecha_inicio,created_at")
                      .eq("user_id", usuario).in_("fase_id", list(fase_ids)).order("numero")
                      .limit(LIMITE_LISTA).execute())

    def crear_semana(self, usuario, fase_id, numero, objetivo="", fecha_inicio=None):
        if type(numero) is not int or not 1 <= numero <= 520:
            raise ErrorValidacionDatos("El número de semana debe estar entre 1 y 520.")
        if not fase_id:
            raise ErrorValidacionDatos("Falta la fase")
        datos = dict(user_id=usuario, fase_id=fase_id, numero=numero,
                     objetivo=_texto(objetivo, 0, 500, "El objetivo no puede superar 500 caracteres."),
                     fecha_inicio=_fecha(fecha_inicio))
        return fila_confirmada(self.db.table("aprendizaje_semanas").insert(datos).execute(), usuario)

    # ----------------------------------------------------------- temas
    def listar_temas(self, usuario, semana_ids=None):
        """Temas de las semanas indicadas; con None, todos los temas del usuario."""
        if semana_ids is not None and not semana_ids:
            return []
        consulta = (self.db.table("aprendizaje_temas")
                    .select("id,user_id,semana_id,titulo,estado,orden,created_at")
                    .eq("user_id", usuario))
        if semana_ids is not None:
            consulta = consulta.in_("semana_id", list(semana_ids))
        return _lista(consulta.order("orden").order("created_at").limit(LIMITE_LISTA).execute())

    def crear_tema(self, usuario, semana_id, titulo, orden=0):
        if type(orden) is not int or orden < 0:
            raise ErrorValidacionDatos("Orden inválido")
        if not semana_id:
            raise ErrorValidacionDatos("Falta la semana")
        datos = dict(user_id=usuario, semana_id=semana_id, orden=orden,
                     titulo=_texto(titulo, 1, 160, "El título debe tener entre 1 y 160 caracteres."))
        return fila_confirmada(self.db.table("aprendizaje_temas").insert(datos).execute(), usuario)

    def cambiar_estado_tema(self, usuario, tema_id, estado):
        if estado not in ESTADOS_TEMA:
            raise ErrorValidacionDatos("Estado de tema inválido")
        fila = fila_confirmada(self.db.table("aprendizaje_temas").update({"estado": estado})
                               .eq("id", tema_id).eq("user_id", usuario).execute(), usuario, tema_id)
        if fila.get("estado") != estado:
            raise RuntimeError("Actualización no verificable")
        return fila

    # -------------------------------------------------------- sesiones
    _COLUMNAS_SESION = "id,user_id,tema_id,inicio,fin,duracion_seg,nota,created_at"

    def sesion_abierta(self, usuario):
        """La sesión en curso (fin = null) o None. La base garantiza que hay como mucho una."""
        filas = _lista(self.db.table("sesiones_estudio").select(self._COLUMNAS_SESION)
                       .eq("user_id", usuario).is_("fin", "null").limit(1).execute())
        return filas[0] if filas else None

    def iniciar_sesion(self, usuario, tema_id=None, ahora=None):
        ahora = ahora or datetime.now(timezone.utc)
        datos = dict(user_id=usuario, tema_id=tema_id or None, inicio=instante(ahora).astimezone(timezone.utc).isoformat())
        return fila_confirmada(self.db.table("sesiones_estudio").insert(datos).execute(), usuario)

    def terminar_sesion(self, usuario, sesion, nota="", ahora=None):
        """Cierra la sesión recibida (dict con id e inicio) y guarda su duración."""
        ahora = instante(ahora or datetime.now(timezone.utc)).astimezone(timezone.utc)
        datos = dict(fin=ahora.isoformat(),
                     duracion_seg=duracion_segundos(instante(sesion["inicio"]), ahora),
                     nota=_texto(nota, 0, 2000, "La nota no puede superar 2000 caracteres."))
        fila = fila_confirmada(self.db.table("sesiones_estudio").update(datos)
                               .eq("id", sesion["id"]).eq("user_id", usuario).is_("fin", "null")
                               .execute(), usuario, sesion["id"])
        if fila.get("duracion_seg") != datos["duracion_seg"] or not fila.get("fin"):
            raise RuntimeError("Actualización no verificable")
        return fila

    def descartar_sesion(self, usuario, sesion_id):
        """Elimina una sesión abierta iniciada por error."""
        return fila_confirmada(self.db.table("sesiones_estudio").delete()
                               .eq("id", sesion_id).eq("user_id", usuario).is_("fin", "null")
                               .execute(), usuario, sesion_id)

    def sesiones_entre(self, usuario, desde, hasta):
        """Sesiones cuyo inicio está en [desde, hasta)."""
        return _lista(self.db.table("sesiones_estudio").select(self._COLUMNAS_SESION)
                      .eq("user_id", usuario)
                      .gte("inicio", instante(desde).astimezone(timezone.utc).isoformat())
                      .lt("inicio", instante(hasta).astimezone(timezone.utc).isoformat())
                      .order("inicio").limit(LIMITE_LISTA).execute())
