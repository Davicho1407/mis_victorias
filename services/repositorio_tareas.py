"""Acceso a tareas mediante el cliente autenticado compartido."""
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

from services.errores_datos import ErrorValidacionDatos, RegistroNoEncontradoOperacion


def validar_tarea(titulo, fecha, prioridad):
    titulo = (titulo or "").strip()
    if not titulo or len(titulo) > 160 or prioridad not in ("baja", "normal", "alta"):
        raise ErrorValidacionDatos("Datos de tarea inválidos")
    if fecha:
        try:
            fecha = date.fromisoformat(fecha).isoformat()
        except (ValueError, TypeError):
            raise ErrorValidacionDatos("Fecha inválida") from None
    return titulo, fecha or None


def fila_confirmada(respuesta, usuario, identificador=None):
    filas = respuesta.data
    if not isinstance(filas, list) or len(filas) != 1 or not isinstance(filas[0], dict):
        raise RegistroNoEncontradoOperacion("Operación no confirmada")
    fila = filas[0]
    if str(fila.get("user_id")) != str(usuario) or not fila.get("id") or (identificador is not None and str(fila["id"]) != str(identificador)):
        raise RegistroNoEncontradoOperacion("Operación no confirmada")
    return fila


class RepositorioTareas:
    def __init__(self, cliente):
        self.db = cliente

    def consultar(self, usuario, *, pagina=0, tamano=50, estado=None, fecha=None, antes=None, despues=None, sin_fecha=False):
        if pagina < 0 or not 1 <= tamano <= 100:
            raise ValueError("Paginación inválida")
        consulta = self.db.table("tareas").select("id,user_id,titulo,descripcion,fecha_objetivo,prioridad,completada,completada_en,created_at").eq("user_id", usuario)
        if estado is not None: consulta = consulta.eq("completada", estado)
        if fecha is not None: consulta = consulta.eq("fecha_objetivo", fecha.isoformat())
        if antes is not None: consulta = consulta.lt("fecha_objetivo", antes.isoformat())
        if despues is not None: consulta = consulta.gt("fecha_objetivo", despues.isoformat())
        if sin_fecha: consulta = consulta.is_("fecha_objetivo", "null")
        data = consulta.order("created_at").order("id").range(pagina * tamano, (pagina + 1) * tamano).execute().data
        if not isinstance(data, list):
            raise RuntimeError("Respuesta inválida")
        return data[:tamano], len(data) > tamano

    def del_dia(self, usuario, dia, pagina=0):
        return self.consultar(usuario, fecha=dia, pagina=pagina)

    def pendientes(self, usuario, pagina=0):
        return self.consultar(usuario, estado=False, pagina=pagina)

    def vencidas(self, usuario, hoy=None, pagina=0):
        hoy = hoy or datetime.now(ZoneInfo("America/Guayaquil")).date()
        return self.consultar(usuario, estado=False, antes=hoy, pagina=pagina)

    def crear(self, usuario, titulo, descripcion, fecha, prioridad):
        titulo, fecha = validar_tarea(titulo, fecha, prioridad)
        datos = dict(user_id=usuario, titulo=titulo, descripcion=descripcion or None, fecha_objetivo=fecha, prioridad=prioridad)
        return fila_confirmada(self.db.table("tareas").insert(datos).execute(), usuario)

    def editar(self, usuario, identificador, titulo, descripcion, fecha, prioridad):
        titulo, fecha = validar_tarea(titulo, fecha, prioridad)
        datos = dict(titulo=titulo, descripcion=descripcion or None, fecha_objetivo=fecha, prioridad=prioridad)
        fila = fila_confirmada(self.db.table("tareas").update(datos).eq("id", identificador).eq("user_id", usuario).execute(), usuario, identificador)
        if any(fila.get(k) != v for k, v in datos.items()):
            raise RuntimeError("Actualización no verificable")
        return fila

    def completar(self, usuario, identificador, completada):
        datos = dict(completada=bool(completada), completada_en=datetime.now(timezone.utc).isoformat() if completada else None)
        fila = fila_confirmada(self.db.table("tareas").update(datos).eq("id", identificador).eq("user_id", usuario).execute(), usuario, identificador)
        if fila.get("completada") is not bool(completada) or bool(fila.get("completada_en")) != bool(completada):
            raise RuntimeError("Actualización no verificable")
        return fila

    def eliminar(self, usuario, identificador):
        return fila_confirmada(self.db.table("tareas").delete().eq("id", identificador).eq("user_id", usuario).execute(), usuario, identificador)
