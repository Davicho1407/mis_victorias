"""Acceso a la ruta de estudio y a las sesiones (tablas aprendizaje_* y sesiones_estudio).

Sigue el patrón de RepositorioTareas: valida antes de escribir, filtra
siempre por user_id y verifica cada escritura con fila_confirmada().
"""
from datetime import date, datetime, timezone

from logica_aprendizaje import (
    ESTADOS_TEMA, FACILIDAD_INICIAL, duracion_segundos, instante, programar_repaso,
)
from services.errores_datos import ErrorValidacionDatos
from services.repositorio_tareas import fila_confirmada

LIMITE_LISTA = 500  # Una ruta personal no se acerca a este tamaño.
LIMITE_HISTORIAL = 20000  # Sesiones y repasos de años de uso diario.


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

    def editar_fase(self, usuario, fase_id, nombre, descripcion=""):
        datos = dict(nombre=_texto(nombre, 1, 160, "El nombre debe tener entre 1 y 160 caracteres."),
                     descripcion=_texto(descripcion, 0, 2000, "La descripción no puede superar 2000 caracteres."))
        fila = fila_confirmada(self.db.table("aprendizaje_fases").update(datos)
                               .eq("id", fase_id).eq("user_id", usuario).execute(), usuario, fase_id)
        if fila.get("nombre") != datos["nombre"]:
            raise RuntimeError("Actualización no verificable")
        return fila

    def eliminar_fase(self, usuario, fase_id):
        """Borra la fase con sus semanas y temas (cascada en la base)."""
        return fila_confirmada(self.db.table("aprendizaje_fases").delete()
                               .eq("id", fase_id).eq("user_id", usuario).execute(), usuario, fase_id)

    # --------------------------------------------------------- semanas
    def listar_semanas(self, usuario, fase_ids=None):
        """Semanas de varias fases en una sola consulta; con None, todas las del usuario."""
        if fase_ids is not None and not fase_ids:
            return []
        consulta = (self.db.table("aprendizaje_semanas")
                    .select("id,user_id,fase_id,numero,objetivo,fecha_inicio,created_at")
                    .eq("user_id", usuario))
        if fase_ids is not None:
            consulta = consulta.in_("fase_id", list(fase_ids))
        return _lista(consulta.order("numero").limit(LIMITE_LISTA).execute())

    def crear_semana(self, usuario, fase_id, numero, objetivo="", fecha_inicio=None):
        if type(numero) is not int or not 1 <= numero <= 520:
            raise ErrorValidacionDatos("El número de semana debe estar entre 1 y 520.")
        if not fase_id:
            raise ErrorValidacionDatos("Falta la fase")
        datos = dict(user_id=usuario, fase_id=fase_id, numero=numero,
                     objetivo=_texto(objetivo, 0, 500, "El objetivo no puede superar 500 caracteres."),
                     fecha_inicio=_fecha(fecha_inicio))
        return fila_confirmada(self.db.table("aprendizaje_semanas").insert(datos).execute(), usuario)

    def editar_semana(self, usuario, semana_id, objetivo=""):
        datos = dict(objetivo=_texto(objetivo, 0, 500, "El objetivo no puede superar 500 caracteres."))
        fila = fila_confirmada(self.db.table("aprendizaje_semanas").update(datos)
                               .eq("id", semana_id).eq("user_id", usuario).execute(), usuario, semana_id)
        if (fila.get("objetivo") or "") != datos["objetivo"]:
            raise RuntimeError("Actualización no verificable")
        return fila

    def eliminar_semana(self, usuario, semana_id):
        """Borra la semana con sus temas (cascada en la base)."""
        return fila_confirmada(self.db.table("aprendizaje_semanas").delete()
                               .eq("id", semana_id).eq("user_id", usuario).execute(), usuario, semana_id)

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

    def editar_tema(self, usuario, tema_id, titulo):
        datos = dict(titulo=_texto(titulo, 1, 160, "El título debe tener entre 1 y 160 caracteres."))
        fila = fila_confirmada(self.db.table("aprendizaje_temas").update(datos)
                               .eq("id", tema_id).eq("user_id", usuario).execute(), usuario, tema_id)
        if fila.get("titulo") != datos["titulo"]:
            raise RuntimeError("Actualización no verificable")
        return fila

    def eliminar_tema(self, usuario, tema_id):
        """Borra el tema; sus sesiones, notas y tarjetas quedan sin tema (set null)."""
        return fila_confirmada(self.db.table("aprendizaje_temas").delete()
                               .eq("id", tema_id).eq("user_id", usuario).execute(), usuario, tema_id)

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

    def editar_sesion(self, usuario, sesion_id, nota="", tema_id=None):
        """Cambia la nota y el tema de una sesión terminada."""
        datos = dict(nota=_texto(nota, 0, 2000, "La nota no puede superar 2000 caracteres."), tema_id=tema_id or None)
        fila = fila_confirmada(self.db.table("sesiones_estudio").update(datos)
                               .eq("id", sesion_id).eq("user_id", usuario).not_.is_("fin", "null")
                               .execute(), usuario, sesion_id)
        if (fila.get("nota") or "") != datos["nota"]:
            raise RuntimeError("Actualización no verificable")
        return fila

    def eliminar_sesion(self, usuario, sesion_id):
        """Elimina una sesión terminada (las abiertas se descartan con descartar_sesion)."""
        return fila_confirmada(self.db.table("sesiones_estudio").delete()
                               .eq("id", sesion_id).eq("user_id", usuario).not_.is_("fin", "null")
                               .execute(), usuario, sesion_id)

    def sesiones_terminadas(self, usuario):
        """Todas las sesiones terminadas (inicio, fin y duración) para la XP y el ritmo."""
        return _lista(self.db.table("sesiones_estudio").select("inicio,fin,duracion_seg")
                      .eq("user_id", usuario).not_.is_("fin", "null")
                      .order("inicio").limit(LIMITE_HISTORIAL).execute())

    def contar_repasos(self, usuario):
        return len(_lista(self.db.table("repasos").select("id").eq("user_id", usuario)
                          .limit(LIMITE_HISTORIAL).execute()))

    def sesiones_entre(self, usuario, desde, hasta):
        """Sesiones cuyo inicio está en [desde, hasta)."""
        return _lista(self.db.table("sesiones_estudio").select(self._COLUMNAS_SESION)
                      .eq("user_id", usuario)
                      .gte("inicio", instante(desde).astimezone(timezone.utc).isoformat())
                      .lt("inicio", instante(hasta).astimezone(timezone.utc).isoformat())
                      .order("inicio").limit(LIMITE_LISTA).execute())

    # ----------------------------------------------------------- notas
    _COLUMNAS_NOTA = "id,user_id,tema_id,titulo,contenido,created_at,updated_at"

    @staticmethod
    def _datos_nota(titulo, contenido, tema_id):
        return dict(titulo=_texto(titulo, 1, 160, "El título debe tener entre 1 y 160 caracteres."),
                    contenido=_texto(contenido, 0, 20000, "La nota no puede superar 20000 caracteres."),
                    tema_id=tema_id or None)

    def listar_notas(self, usuario):
        """Notas más recientes primero (la búsqueda se hace en logica_aprendizaje.filtrar_notas)."""
        return _lista(self.db.table("notas").select(self._COLUMNAS_NOTA).eq("user_id", usuario)
                      .order("updated_at", desc=True).limit(LIMITE_LISTA).execute())

    def crear_nota(self, usuario, titulo, contenido="", tema_id=None):
        datos = dict(self._datos_nota(titulo, contenido, tema_id), user_id=usuario)
        return fila_confirmada(self.db.table("notas").insert(datos).execute(), usuario)

    def editar_nota(self, usuario, nota_id, titulo, contenido="", tema_id=None):
        datos = dict(self._datos_nota(titulo, contenido, tema_id),
                     updated_at=datetime.now(timezone.utc).isoformat())
        fila = fila_confirmada(self.db.table("notas").update(datos).eq("id", nota_id)
                               .eq("user_id", usuario).execute(), usuario, nota_id)
        if fila.get("titulo") != datos["titulo"] or fila.get("contenido") != datos["contenido"]:
            raise RuntimeError("Actualización no verificable")
        return fila

    def eliminar_nota(self, usuario, nota_id):
        return fila_confirmada(self.db.table("notas").delete().eq("id", nota_id)
                               .eq("user_id", usuario).execute(), usuario, nota_id)

    # -------------------------------------------------------- tarjetas
    _COLUMNAS_TARJETA = ("id,user_id,tema_id,nota_id,frente,reverso,facilidad,repeticiones,"
                         "intervalo_dias,proxima_revision,created_at")

    @staticmethod
    def _datos_tarjeta(frente, reverso, tema_id, nota_id):
        return dict(frente=_texto(frente, 1, 500, "La pregunta debe tener entre 1 y 500 caracteres."),
                    reverso=_texto(reverso, 1, 2000, "La respuesta debe tener entre 1 y 2000 caracteres."),
                    tema_id=tema_id or None, nota_id=nota_id or None)

    def listar_tarjetas(self, usuario):
        return _lista(self.db.table("tarjetas_repaso").select(self._COLUMNAS_TARJETA)
                      .eq("user_id", usuario).order("proxima_revision").order("created_at")
                      .limit(LIMITE_LISTA).execute())

    def tarjetas_pendientes(self, usuario, hoy):
        """Tarjetas cuya revisión toca hoy o antes, las más atrasadas primero."""
        return _lista(self.db.table("tarjetas_repaso").select(self._COLUMNAS_TARJETA)
                      .eq("user_id", usuario).lte("proxima_revision", _fecha(hoy))
                      .order("proxima_revision").order("created_at").limit(LIMITE_LISTA).execute())

    def crear_tarjeta(self, usuario, frente, reverso, hoy, tema_id=None, nota_id=None):
        datos = dict(self._datos_tarjeta(frente, reverso, tema_id, nota_id), user_id=usuario,
                     facilidad=FACILIDAD_INICIAL, repeticiones=0, intervalo_dias=0,
                     proxima_revision=_fecha(hoy))
        return fila_confirmada(self.db.table("tarjetas_repaso").insert(datos).execute(), usuario)

    def editar_tarjeta(self, usuario, tarjeta_id, frente, reverso, tema_id=None, nota_id=None):
        datos = self._datos_tarjeta(frente, reverso, tema_id, nota_id)
        fila = fila_confirmada(self.db.table("tarjetas_repaso").update(datos).eq("id", tarjeta_id)
                               .eq("user_id", usuario).execute(), usuario, tarjeta_id)
        if fila.get("frente") != datos["frente"] or fila.get("reverso") != datos["reverso"]:
            raise RuntimeError("Actualización no verificable")
        return fila

    def eliminar_tarjeta(self, usuario, tarjeta_id):
        return fila_confirmada(self.db.table("tarjetas_repaso").delete().eq("id", tarjeta_id)
                               .eq("user_id", usuario).execute(), usuario, tarjeta_id)

    def responder_tarjeta(self, usuario, tarjeta, calidad, hoy):
        """Guarda la respuesta en el historial y reprograma la tarjeta con SM-2.

        Primero el historial: si la reprogramación fallase, la tarjeta sigue
        pendiente y se puede volver a responder (como mucho queda un repaso extra).
        """
        facilidad, repeticiones, intervalo, proxima = programar_repaso(
            tarjeta["facilidad"], int(tarjeta["repeticiones"]), int(tarjeta["intervalo_dias"]), calidad, hoy)
        fila_confirmada(self.db.table("repasos").insert(
            dict(user_id=usuario, tarjeta_id=tarjeta["id"], calificacion=calidad)).execute(), usuario)
        datos = dict(facilidad=facilidad, repeticiones=repeticiones, intervalo_dias=intervalo,
                     proxima_revision=proxima.isoformat())
        fila = fila_confirmada(self.db.table("tarjetas_repaso").update(datos).eq("id", tarjeta["id"])
                               .eq("user_id", usuario).execute(), usuario, tarjeta["id"])
        if fila.get("proxima_revision") != datos["proxima_revision"]:
            raise RuntimeError("Actualización no verificable")
        return fila
