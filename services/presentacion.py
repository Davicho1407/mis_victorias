"""Recuerda en este dispositivo si ya se mostró la presentación previa al acceso."""

CLAVE = "presentacion.v1"


class Presentacion:
    def __init__(self, preferencias):
        self.preferencias = preferencias

    async def vista(self):
        return await self.preferencias.get(CLAVE) == "1"

    async def marcar(self):
        return await self.preferencias.set(CLAVE, "1")
