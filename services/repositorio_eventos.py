"""Eventos con instantes UTC y presentación en America/Guayaquil."""
from datetime import datetime, time, timedelta, timezone

from services.errores_datos import ErrorValidacionDatos
from services.repositorio_tareas import fila_confirmada

from logica import ZONA  # zona única de la aplicación; se reexporta


def convertir_instante(valor):
    try:
        dt = datetime.fromisoformat(valor) if isinstance(valor, str) else valor
        if not isinstance(dt, datetime):
            raise ValueError
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=ZONA)
        return dt.astimezone(timezone.utc)
    except (ValueError, TypeError, OverflowError):
        raise ErrorValidacionDatos("Fecha y hora inválidas") from None


def datos_evento(titulo, inicio, fin, ubicacion, notas):
    titulo = (titulo or "").strip()
    if not titulo or len(titulo) > 160 or not inicio:
        raise ErrorValidacionDatos("Evento inválido")
    ini = convertir_instante(inicio)
    final = convertir_instante(fin) if fin else None
    if final and final <= ini:
        raise ErrorValidacionDatos("El final debe ser posterior al inicio")
    return dict(titulo=titulo, inicio=ini.isoformat(), fin=final.isoformat() if final else None,
                ubicacion=ubicacion or None, notas=notas or None)


class RepositorioEventos:
    def __init__(self, cliente):
        self.db = cliente

    def consultar(self, usuario, *, desde=None, hasta=None, fin_despues=None, pagina=0, tamano=50):
        if pagina < 0 or not 1 <= tamano <= 100:
            raise ValueError("Paginación inválida")
        consulta = self.db.table("eventos").select("id,user_id,titulo,inicio,fin,ubicacion,notas,created_at").eq("user_id", usuario)
        if desde is not None: consulta = consulta.gte("inicio", convertir_instante(desde).isoformat())
        if hasta is not None: consulta = consulta.lt("inicio", convertir_instante(hasta).isoformat())
        if fin_despues is not None: consulta = consulta.gt("fin", convertir_instante(fin_despues).isoformat())
        data = consulta.order("inicio").order("id").range(pagina * tamano, (pagina + 1) * tamano).execute().data
        if not isinstance(data, list):
            raise RuntimeError("Respuesta inválida")
        return data[:tamano], len(data) > tamano

    def del_dia(self, usuario, dia, pagina=0):
        inicio = datetime.combine(dia, time.min, ZONA).astimezone(timezone.utc)
        fin = datetime.combine(dia + timedelta(days=1), time.min, ZONA).astimezone(timezone.utc)
        return self.consultar(usuario, desde=inicio, hasta=fin, pagina=pagina)

    def proximos(self, usuario, ahora=None, pagina=0):
        ahora = ahora or datetime.now(timezone.utc)
        return self.consultar(usuario, desde=ahora, pagina=pagina)

    def en_curso(self, usuario, ahora=None, pagina=0):
        ahora = ahora or datetime.now(timezone.utc)
        return self.consultar(usuario, hasta=ahora, fin_despues=ahora, pagina=pagina)

    def crear(self, usuario, titulo, inicio, fin, ubicacion, notas):
        datos = datos_evento(titulo, inicio, fin, ubicacion, notas)
        return fila_confirmada(self.db.table("eventos").insert(dict(datos, user_id=usuario)).execute(), usuario)

    def editar(self, usuario, identificador, titulo, inicio, fin, ubicacion, notas):
        datos = datos_evento(titulo, inicio, fin, ubicacion, notas)
        fila = fila_confirmada(self.db.table("eventos").update(datos).eq("id", identificador).eq("user_id", usuario).execute(), usuario, identificador)
        fin_correcto = (not datos["fin"] and fila.get("fin") is None) or (
            bool(datos["fin"]) and bool(fila.get("fin"))
            and convertir_instante(fila["fin"]) == convertir_instante(datos["fin"])
        )
        if (fila.get("titulo") != datos["titulo"]
                or convertir_instante(fila.get("inicio")) != convertir_instante(datos["inicio"])
                or not fin_correcto or fila.get("ubicacion") != datos["ubicacion"]
                or fila.get("notas") != datos["notas"]):
            raise RuntimeError("Actualización no verificable")
        return fila

    def eliminar(self, usuario, identificador):
        return fila_confirmada(self.db.table("eventos").delete().eq("id", identificador).eq("user_id", usuario).execute(), usuario, identificador)
