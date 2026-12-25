"""Meta semanal de estudio (en minutos), por usuario y en este dispositivo."""
import hashlib

META_POR_DEFECTO = 300  # 5 h a la semana
META_MINIMA, META_MAXIMA = 30, 40 * 60


class MetaEstudio:
    def __init__(self, preferencias):
        self.preferencias = preferencias

    def _clave(self, usuario):
        return "aprender.meta.v1." + hashlib.sha256(str(usuario).encode()).hexdigest()

    async def leer(self, usuario):
        valor = await self.preferencias.get(self._clave(usuario))
        try:
            minutos = int(valor)
        except (TypeError, ValueError):
            return META_POR_DEFECTO
        return min(META_MAXIMA, max(META_MINIMA, minutos))

    async def guardar(self, usuario, minutos):
        minutos = min(META_MAXIMA, max(META_MINIMA, int(minutos)))
        await self.preferencias.set(self._clave(usuario), str(minutos))
        return minutos
