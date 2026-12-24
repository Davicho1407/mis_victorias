"""Resumen de la mañana: un aviso diario con las tareas, eventos y hábitos del día.

El contenido se calcula en el teléfono cuando la app está abierta, así que se
programan los próximos 7 días con lo que se sabe en ese momento. Cada vez que
la app se abre o cambian los datos se vuelve a programar. Si pasas más de una
semana sin abrirla, los avisos se detienen hasta que la abras de nuevo.
"""
import asyncio
import hashlib
import json
from datetime import datetime, time, timedelta, timezone

import flet_notifications as ftn

from logica import ZONA, fecha_hoy
from services.atencion import componer_resumen

ID_BASE = 913100          # 913100…913106: un aviso por día
DIAS_PROGRAMADOS = 7
HORA_PREDETERMINADA = "07:30"
CARGA_AGENDA = "agenda"   # al tocar el aviso se abre la Agenda


def validar_hora(hora):
    try:
        elegido = datetime.strptime(hora, "%H:%M")
        if len(hora) != 5:
            raise ValueError
    except (ValueError, TypeError):
        raise ValueError("Introduce la hora con formato HH:MM") from None
    return elegido.time()


class ResumenManana:
    def __init__(self, preferencias, notificaciones, android=True, ahora=None):
        self.preferencias = preferencias
        self.notificaciones = notificaciones
        self.android = android
        self.ahora = ahora or (lambda: datetime.now(ZONA))
        self._lock = asyncio.Lock()
        self._ultima_firma = None

    def _clave(self, usuario):
        return "resumen_manana.v1." + hashlib.sha256(str(usuario).encode()).hexdigest()

    async def leer(self, usuario):
        valor = await self.preferencias.get(self._clave(usuario))
        try:
            datos = json.loads(valor) if valor else {}
            hora = datos.get("hora", HORA_PREDETERMINADA)
            validar_hora(hora)
            return {"activo": datos.get("activo") is True, "hora": hora}
        except (ValueError, TypeError, AttributeError):
            return {"activo": False, "hora": HORA_PREDETERMINADA}

    async def _guardar(self, usuario, activo, hora):
        if not await self.preferencias.set(self._clave(usuario), json.dumps({"activo": activo, "hora": hora})):
            raise RuntimeError("No se pudo guardar la preferencia")

    async def _cancelar_todos(self):
        for i in range(DIAS_PROGRAMADOS):
            await self.notificaciones.cancel(ID_BASE + i)
        self._ultima_firma = None

    async def cancelar(self):
        async with self._lock:
            await self._cancelar_todos()

    def _avisos(self, hora, datos):
        """Lista de (id, cuándo, título, cuerpo, líneas) para los próximos días."""
        tareas, eventos, habitos = datos
        ahora = self.ahora()
        hoy = fecha_hoy()
        avisos = []
        for i in range(DIAS_PROGRAMADOS + 1):
            dia = hoy + timedelta(days=i)
            cuando = datetime.combine(dia, hora, ZONA)
            if cuando <= ahora:
                continue
            titulo, cuerpo, lineas = componer_resumen(dia, hoy, tareas, eventos, habitos)
            avisos.append((ID_BASE + len(avisos), cuando, titulo, cuerpo, lineas))
            if len(avisos) == DIAS_PROGRAMADOS:
                break
        return avisos

    @staticmethod
    def recopilar(ctx):
        """Datos para los próximos días. Lanza excepción si alguna consulta falla."""
        hoy = fecha_hoy()
        hasta = hoy + timedelta(days=DIAS_PROGRAMADOS + 1)
        tareas, _ = ctx.repo_tareas.consultar(ctx.usuario_id, estado=False, antes=hasta, pagina=0, tamano=100)
        desde = datetime.combine(hoy, time.min, ZONA).astimezone(timezone.utc)
        fin = datetime.combine(hasta, time.min, ZONA).astimezone(timezone.utc)
        eventos, _ = ctx.repo_eventos.consultar(ctx.usuario_id, desde=desde, hasta=fin, tamano=100)
        habitos = ctx.repo.consultar_habitos(ctx.usuario_id, solo_activos=True)
        if not all(isinstance(x, list) for x in (tareas, eventos, habitos)):
            raise TypeError("Respuesta inválida")
        return tareas, eventos, habitos

    async def programar(self, hora, datos):
        """Programa los avisos de los próximos días. No hace nada si el contenido no cambió."""
        avisos = self._avisos(validar_hora(hora), datos)
        firma = json.dumps([(i, c.isoformat(), t, b, l) for i, c, t, b, l in avisos], ensure_ascii=False)
        async with self._lock:
            if firma == self._ultima_firma:
                return False
            await self._cancelar_todos()
            for identificador, cuando, titulo, cuerpo, lineas in avisos:
                estilo = ftn.AndroidInboxStyle(lines=lineas, summary_text="Mis Victorias") if lineas else None
                # PRIVATE: con la pantalla bloqueada no se ven los títulos de tus tareas.
                opciones = ftn.NotificationOptions(android=ftn.AndroidOptions(
                    style=estilo, visibility=ftn.AndroidVisibility.PRIVATE))
                await self.notificaciones.schedule(
                    identificador, when=cuando, title=titulo, body=cuerpo, payload=CARGA_AGENDA,
                    options=opciones)
            self._ultima_firma = firma
            return True

    async def configurar(self, ctx, activo, hora, solicitar_permiso=True):
        """Guarda la preferencia y programa (o cancela) los avisos. Devuelve si quedó activo."""
        usuario = ctx.usuario_id
        validar_hora(hora)
        if not activo:
            await self.cancelar()
            await self._guardar(usuario, False, hora)
            return False
        if not self.android:
            raise RuntimeError("El resumen de la mañana solo está disponible en Android")
        permitido = (await self.notificaciones.request_permissions() if solicitar_permiso
                     else await self.notificaciones.are_notifications_enabled())
        if not permitido:
            await self.cancelar()
            await self._guardar(usuario, False, hora)
            return False
        datos = self.recopilar(ctx)
        self._ultima_firma = None
        await self.programar(hora, datos)
        try:
            await self._guardar(usuario, True, hora)
        except Exception:
            await self.cancelar()
            raise
        return True

    async def actualizar(self, ctx):
        """Reprograma con los datos actuales si el resumen está activo (al abrir la app o
        cuando cambian los datos). Silencioso: si algo falla, quedan los avisos anteriores."""
        if not self.android or ctx.usuario_id is None:
            return False
        usuario = ctx.usuario_id
        preferencia = await self.leer(usuario)
        if not preferencia["activo"] or not await self.notificaciones.are_notifications_enabled():
            return False
        datos = self.recopilar(ctx)
        if ctx.usuario_id != usuario:
            return False
        return await self.programar(preferencia["hora"], datos)
