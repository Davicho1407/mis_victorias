"""Recuerda, por usuario y en este dispositivo, si ya se mostró la bienvenida."""
import hashlib


class Bienvenida:
    def __init__(self, preferencias):
        self.preferencias = preferencias

    def _clave(self, usuario):
        return "bienvenida.v1." + hashlib.sha256(str(usuario).encode()).hexdigest()

    async def vista(self, usuario):
        return await self.preferencias.get(self._clave(usuario)) == "1"

    async def marcar(self, usuario):
        return await self.preferencias.set(self._clave(usuario), "1")
