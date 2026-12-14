"""Configuración local y programación de un único recordatorio diario."""
import asyncio
import hashlib
import json
from datetime import datetime, timedelta

import flet_notifications as ftn

ID_RECORDATORIO = 913001
TITULO = "Tu momento de cierre"
MENSAJE = "Un pequeño avance también cuenta. Dedica unos minutos a registrar tus victorias de hoy."


class RecordatorioDiario:
    def __init__(self, preferencias, notificaciones, android=True):
        self.preferencias = preferencias
        self.notificaciones = notificaciones
        self.android = android
        self._lock = asyncio.Lock()

    def _clave(self, usuario):
        return "recordatorio.v1." + hashlib.sha256(str(usuario).encode()).hexdigest()

    async def leer(self, usuario):
        valor = await self.preferencias.get(self._clave(usuario))
        try:
            datos = json.loads(valor) if valor else {}
            hora = datos.get("hora", "20:30")
            datetime.strptime(hora, "%H:%M")
            return {"activo": datos.get("activo") is True, "hora": hora}
        except (ValueError, TypeError, AttributeError):
            return {"activo": False, "hora": "20:30"}

    async def _guardar(self, usuario, activo, hora):
        valor = json.dumps({"activo": activo, "hora": hora})
        if not await self.preferencias.set(self._clave(usuario), valor):
            raise RuntimeError("No se pudo guardar la preferencia")

    async def configurar(self, usuario, activo, hora, solicitar_permiso=True):
        async with self._lock:
            try:
                elegido = datetime.strptime(hora, "%H:%M")
                if len(hora) != 5:
                    raise ValueError
            except (ValueError, TypeError):
                raise ValueError("Introduce la hora con formato HH:MM") from None
            if not activo:
                await self.notificaciones.cancel(ID_RECORDATORIO)
                await self._guardar(usuario, False, hora)
                return False
            if not self.android:
                raise RuntimeError("El recordatorio diario solo está disponible en Android")
            permitido = (await self.notificaciones.request_permissions() if solicitar_permiso
                         else await self.notificaciones.are_notifications_enabled())
            if not permitido:
                await self.notificaciones.cancel(ID_RECORDATORIO)
                await self._guardar(usuario, False, hora)
                return False
            ahora = datetime.now()
            fecha = ahora.replace(hour=elegido.hour, minute=elegido.minute, second=0, microsecond=0)
            if fecha <= ahora:
                fecha += timedelta(days=1)
            await self.notificaciones.schedule(ID_RECORDATORIO, when=fecha, title=TITULO,
                body=MENSAJE, match_components=ftn.DateTimeComponents.TIME)
            try:
                await self._guardar(usuario, True, hora)
            except Exception:
                await self.notificaciones.cancel(ID_RECORDATORIO)
                raise
            return True

    async def cancelar(self):
        async with self._lock:
            await self.notificaciones.cancel(ID_RECORDATORIO)
