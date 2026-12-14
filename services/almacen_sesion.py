"""Persistencia de credenciales de sesión en el servicio seguro de Flet."""
import json
import os


class ErrorAlmacenSesion(Exception):
    """No se pudo acceder al almacenamiento seguro."""


class SesionAlmacenadaInvalida(Exception):
    """Los datos guardados no tienen el formato esperado."""


class AlmacenSesion:
    CLAVE = "mis_victorias.sesion.v1"
    INVALIDADA = '{"estado":"cerrada"}'
    RENOVACION_PENDIENTE = '{"estado":"renovacion_pendiente"}'

    def __init__(self, servicio):
        # La referencia al servicio debe permanecer viva mientras la página lo use.
        self.servicio = servicio

    async def leer(self):
        estado, datos = await self.leer_estado()
        return datos if estado == "sesion" else None

    async def leer_estado(self):
        """Distingue ausencia, cierre, rotación pendiente y pareja completa."""
        try:
            valor = await self.servicio.get(self.CLAVE)
        except Exception as error:
            raise ErrorAlmacenSesion() from error
        if valor is None:
            return "ausente", None
        if valor == self.INVALIDADA:
            return "cerrada", None
        if valor == self.RENOVACION_PENDIENTE:
            return "renovacion_pendiente", None
        try:
            def sin_duplicados(pares):
                resultado = {}
                for clave, valor in pares:
                    if clave in resultado:
                        raise ValueError()
                    resultado[clave] = valor
                return resultado
            datos = json.loads(valor, object_pairs_hook=sin_duplicados)
            if (not isinstance(datos, dict)
                    or set(datos) != {"access_token", "refresh_token"}
                    or any(not isinstance(datos[k], str) or not datos[k].strip()
                           for k in ("access_token", "refresh_token"))):
                raise ValueError()
            return "sesion", datos
        except (ValueError, TypeError):
            raise SesionAlmacenadaInvalida() from None

    async def guardar(self, access_token, refresh_token):
        if not all(isinstance(v, str) and v.strip() for v in (access_token, refresh_token)):
            raise ValueError("Sesión incompleta")
        valor = json.dumps({"access_token": access_token, "refresh_token": refresh_token})
        try:
            await self.servicio.set(self.CLAVE, valor)
            if os.getenv("MIS_VICTORIAS_DIAGNOSTICO_ALMACEN") == "1":
                existe = await self.servicio.contains_key(self.CLAVE)
                print(f"AUTH_ALMACEN tras_guardar_existe={existe is True}", flush=True)
        except Exception as error:
            raise ErrorAlmacenSesion() from error

    async def marcar_cierre(self):
        """Sobrescribe la credencial con una marca sin secretos y la verifica."""
        try:
            await self.servicio.set(self.CLAVE, self.INVALIDADA)
            if await self.servicio.get(self.CLAVE) != self.INVALIDADA:
                raise ErrorAlmacenSesion()
        except Exception as error:
            raise ErrorAlmacenSesion() from error

    async def marcar_renovacion(self):
        """Invalida la pareja anterior antes de solicitar su rotación."""
        try:
            await self.servicio.set(self.CLAVE, self.RENOVACION_PENDIENTE)
            if await self.servicio.get(self.CLAVE) != self.RENOVACION_PENDIENTE:
                raise ErrorAlmacenSesion()
        except Exception as error:
            raise ErrorAlmacenSesion() from error

    async def eliminar(self):
        try:
            await self.servicio.remove(self.CLAVE)
            existe = await self.servicio.contains_key(self.CLAVE)
            if os.getenv("MIS_VICTORIAS_DIAGNOSTICO_ALMACEN") == "1":
                print(f"AUTH_ALMACEN tras_eliminar_existe={existe is not False}", flush=True)
            if existe is not False:
                raise ErrorAlmacenSesion()
        except Exception as error:
            raise ErrorAlmacenSesion() from error
