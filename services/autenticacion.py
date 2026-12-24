"""Servicio de inicio de sesión para Mis Victorias."""
import asyncio
import time
from supabase import Client
from supabase_auth.errors import AuthApiError, AuthInvalidCredentialsError, AuthRetryableError
from supabase_auth._sync.gotrue_client import decode_jwt
from supabase_auth.types import Session
from httpx import RequestError, ConnectError, ConnectTimeout
from services.almacen_sesion import ErrorAlmacenSesion, SesionAlmacenadaInvalida


class ErrorAutenticacion(Exception):
    """Error recuperable identificado por una categoría segura."""

    def __init__(self, categoria: str):
        self.categoria = categoria
        super().__init__(categoria)


async def _esperar_operacion_critica(corutina):
    """Retiene la operación hasta su finalización real incluso si se cancela el llamador."""
    tarea = asyncio.create_task(corutina)
    cancelada = False
    while True:
        try:
            resultado = await asyncio.shield(tarea)
            break
        except asyncio.CancelledError:
            if tarea.cancelled():
                raise
            cancelada = True
        except Exception:
            if cancelada:
                raise asyncio.CancelledError() from None
            raise
    if cancelada:
        raise asyncio.CancelledError()
    return resultado


class ServicioAutenticacion:
    def __init__(self, cliente: Client):
        self.db = cliente
        self._bloqueo = asyncio.Lock()
        self._generacion = 0
        self._limpieza_pendiente = False
        self._cerrando = False
        self._sesion = None
        self._usuario = None
        self._version = 0
        self.persistencia_actualizada = False
        self._renovacion_incierta = False
        self._restauracion = None

    def _autenticar(self, correo: str, clave: str):
        correo = correo.strip()
        if not correo or not clave:
            raise ErrorAutenticacion("campos_vacios")

        try:
            respuesta = self.db.auth.sign_in_with_password({
                "email": correo,
                "password": clave,
            })
        except (AuthRetryableError, RequestError) as error:
            raise ErrorAutenticacion("conexion") from error
        except AuthInvalidCredentialsError as error:
            raise ErrorAutenticacion("credenciales") from error
        except AuthApiError as error:
            if error.code == "invalid_credentials":
                raise ErrorAutenticacion("credenciales") from error
            raise
        if not respuesta.user:
            raise RuntimeError("Supabase no devolvió un usuario autenticado.")
        return respuesta

    def iniciar_sesion(self, correo: str, clave: str) -> str:
        return self._autenticar(correo, clave).user.id

    async def iniciar_y_guardar(self, correo: str, clave: str, almacen):
        """Autentica sin bloquear el bucle y espera la escritura segura.

        Devuelve el identificador y si se confirmó la escritura. La sesión
        del cliente sigue disponible en memoria si falla el almacenamiento.
        """
        if self._cerrando or self._limpieza_pendiente:
            raise ErrorAutenticacion("cancelada")
        self._generacion += 1
        generacion = self._generacion
        return await _esperar_operacion_critica(
            self._iniciar_y_guardar(correo, clave, almacen, generacion))

    async def _iniciar_y_guardar(self, correo, clave, almacen, generacion):
        async with self._bloqueo:
            if generacion != self._generacion or self._cerrando or self._limpieza_pendiente:
                raise ErrorAutenticacion("cancelada")
            try:
                respuesta = await asyncio.to_thread(self._autenticar, correo, clave)
            except Exception:
                if generacion != self._generacion:
                    raise ErrorAutenticacion("cancelada") from None
                raise
            if generacion != self._generacion:
                raise ErrorAutenticacion("cancelada")
            sesion = getattr(respuesta, "session", None)
            acceso = getattr(sesion, "access_token", None)
            renovacion = getattr(sesion, "refresh_token", None)
            if not all(isinstance(token, str) and token for token in (acceso, renovacion)):
                raise ErrorAutenticacion("sesion_incompleta")
            self._sesion = sesion
            self._usuario = respuesta.user.id
            self._renovacion_incierta = False
            self._version += 1
            try:
                await almacen.guardar(acceso, renovacion)
                guardada = True
            except ErrorAlmacenSesion:
                guardada = False
            if generacion != self._generacion:
                raise ErrorAutenticacion("cancelada")
            self.persistencia_actualizada = guardada
            return respuesta.user.id, guardada

    def segundos_hasta_renovar(self):
        expiracion = getattr(self._sesion, "expires_at", None)
        if not isinstance(expiracion, (int, float)):
            return None
        return max(0, expiracion - time.time() - 60)

    async def restaurar(self, almacen):
        """Recupera una sesión validada usando el cliente compartido."""
        if self._cerrando or self._limpieza_pendiente:
            raise ErrorAutenticacion("cancelada")
        if self._restauracion is None or self._restauracion.done():
            generacion = self._generacion
            self._restauracion = asyncio.create_task(self._restaurar(almacen, generacion))
        return await _esperar_operacion_critica(self._esperar_restauracion(self._restauracion))

    @staticmethod
    async def _esperar_restauracion(tarea):
        return await asyncio.shield(tarea)

    def _instalar_sesion_vigente(self, datos, exp):
        respuesta = self.db.auth.get_user(datos["access_token"])
        usuario = getattr(respuesta, "user", None)
        if usuario is None:
            raise ErrorAutenticacion("sesion_invalida")
        sesion = Session(access_token=datos["access_token"], refresh_token=datos["refresh_token"],
                         expires_at=exp, expires_in=max(0, exp - int(time.time())),
                         token_type="bearer", user=usuario)
        # set_session podría renovar si el reloj cruza el vencimiento mientras
        # se valida. Estas llamadas no renuevan y actualizan el cliente compartido.
        self.db.auth._save_session(sesion)
        self.db.auth._notify_all_subscribers("SIGNED_IN", sesion)
        return sesion, usuario

    async def _restaurar(self, almacen, generacion):
        async with self._bloqueo:
            if generacion != self._generacion or self._cerrando:
                raise ErrorAutenticacion("cancelada")
            try:
                estado, datos = await almacen.leer_estado()
            except SesionAlmacenadaInvalida:
                return "corrupta", None, False
            except ErrorAlmacenSesion:
                return "almacen", None, False
            if estado != "sesion":
                return estado, None, False
            try:
                exp = int(decode_jwt(datos["access_token"])["payload"].get("exp", 0))
            except Exception:
                return "corrupta", None, False
            rota = exp <= round(time.time())
            if rota:
                try:
                    await almacen.marcar_renovacion()
                except ErrorAlmacenSesion:
                    return "almacen", None, False
            try:
                if rota:
                    respuesta = await asyncio.to_thread(self.db.auth.set_session, datos["access_token"], datos["refresh_token"])
                    sesion, usuario = getattr(respuesta, "session", None), getattr(respuesta, "user", None)
                else:
                    sesion, usuario = await asyncio.to_thread(self._instalar_sesion_vigente, datos, exp)
            except (AuthRetryableError, RequestError) as error:
                causa = error.__cause__ or error
                if rota and isinstance(causa, (ConnectError, ConnectTimeout)):
                    # No llegó a establecerse la conexión; no se envió la
                    # petición de rotación y la pareja anterior sigue usable.
                    if generacion != self._generacion:
                        raise ErrorAutenticacion("cancelada") from error
                    try:
                        await almacen.guardar(datos["access_token"], datos["refresh_token"])
                        return "conexion", None, False
                    except ErrorAlmacenSesion:
                        return "incierta", None, False
                return ("incierta" if rota else "conexion"), None, False
            except AuthApiError as error:
                if getattr(error, "status", 0) >= 500 or getattr(error, "status", 0) == 429:
                    return ("incierta" if rota else "conexion"), None, False
                return "revocada", None, False
            except ErrorAutenticacion:
                return "revocada", None, False
            if generacion != self._generacion:
                raise ErrorAutenticacion("cancelada")
            if (not sesion or not getattr(usuario, "id", None)
                    or not all(isinstance(getattr(sesion, k, None), str) and getattr(sesion, k).strip()
                               for k in ("access_token", "refresh_token"))):
                return "revocada", None, False
            self._sesion, self._usuario = sesion, usuario.id
            self._renovacion_incierta = False
            self._version += 1
            guardada = True
            if rota:
                try:
                    await almacen.guardar(sesion.access_token, sesion.refresh_token)
                except ErrorAlmacenSesion:
                    guardada = False
            if generacion != self._generacion:
                raise ErrorAutenticacion("cancelada")
            self.persistencia_actualizada = guardada
            return "activa", usuario.id, guardada

    async def renovar(self, almacen):
        """Renueva una vez la versión observada y guarda la pareja rotada."""
        generacion, version = self._generacion, self._version
        return await _esperar_operacion_critica(self._renovar(almacen, generacion, version))

    async def _renovar(self, almacen, generacion, version):
        async with self._bloqueo:
            if generacion != self._generacion or self._cerrando or not self._sesion:
                raise ErrorAutenticacion("cancelada")
            if self._renovacion_incierta:
                raise ErrorAutenticacion("renovacion_incierta")
            if version != self._version:
                return self.persistencia_actualizada
            self.persistencia_actualizada = False
            try:
                await almacen.marcar_renovacion()
            except ErrorAlmacenSesion:
                # Sin poder invalidar la pareja antigua no se solicita rotación.
                return False
            if generacion != self._generacion:
                raise ErrorAutenticacion("cancelada")
            try:
                respuesta = await asyncio.to_thread(
                    self.db.auth.refresh_session, self._sesion.refresh_token)
            except (AuthRetryableError, RequestError) as error:
                self._renovacion_incierta = True
                raise ErrorAutenticacion("conexion") from error
            except AuthApiError as error:
                categoria = "conexion" if getattr(error, "status", 0) >= 500 else "sesion_invalida"
                if categoria == "conexion":
                    self._renovacion_incierta = True
                raise ErrorAutenticacion(categoria) from error
            if generacion != self._generacion:
                raise ErrorAutenticacion("cancelada")
            sesion = getattr(respuesta, "session", None)
            usuario = getattr(respuesta, "user", None)
            acceso = getattr(sesion, "access_token", None)
            renovacion = getattr(sesion, "refresh_token", None)
            if (getattr(usuario, "id", None) != self._usuario
                    or not all(isinstance(t, str) and t for t in (acceso, renovacion))):
                self.persistencia_actualizada = False
                raise ErrorAutenticacion("sesion_invalida")
            self._sesion = sesion
            self._version += 1
            self.persistencia_actualizada = False
            try:
                await almacen.guardar(acceso, renovacion)
                self.persistencia_actualizada = True
            except ErrorAlmacenSesion:
                # El token anterior puede haber sido rotado. No afirmar que
                # la pareja antigua permite recuperar la sesión.
                pass
            if generacion != self._generacion:
                raise ErrorAutenticacion("cancelada")
            return self.persistencia_actualizada

    async def verificar_persistencia(self, almacen):
        async with self._bloqueo:
            if not self.persistencia_actualizada or self._sesion is None:
                return False
            try:
                datos = await almacen.leer()
            except Exception:
                return False
            return bool(datos and datos["access_token"] == self._sesion.access_token
                        and datos["refresh_token"] == self._sesion.refresh_token)

    async def cerrar_y_limpiar(self, almacen):
        """Invalida el login, serializa la limpieza y cierra el SDK."""
        if self._cerrando:
            return None
        self._cerrando = True
        self._generacion += 1
        self._sesion = None
        self._usuario = None
        self.persistencia_actualizada = False
        self._renovacion_incierta = False
        self._limpieza_pendiente = True
        return await _esperar_operacion_critica(self._cerrar_y_limpiar(almacen))

    async def _cerrar_y_limpiar(self, almacen):
        try:
            async with self._bloqueo:
                try:
                    await almacen.marcar_cierre()
                except ErrorAlmacenSesion:
                    # Si la marca y la eliminación fallan no hay garantía
                    # duradera: la restauración permanece deshabilitada.
                    pass
                try:
                    await almacen.eliminar()
                    self._limpieza_pendiente = False
                except ErrorAlmacenSesion:
                    pass
                remoto = True
                sdk_limpio = True
                try:
                    await asyncio.to_thread(self.cerrar_sesion)
                except Exception:
                    remoto = False
                    # sign_out global conserva la sesión si falla. El SDK instalado
                    # no expone un cierre solo local sin una segunda petición.
                    try:
                        await asyncio.to_thread(self._descartar_sesion_sdk)
                    except Exception:
                        sdk_limpio = False
                return not self._limpieza_pendiente, remoto, sdk_limpio
        finally:
            self._cerrando = False

    def _descartar_sesion_sdk(self):
        self.db.auth._remove_session()
        self.db.auth._notify_all_subscribers("SIGNED_OUT", None)

    async def reintentar_limpieza(self, almacen):
        return await _esperar_operacion_critica(self._reintentar_limpieza(almacen))

    async def _reintentar_limpieza(self, almacen):
        async with self._bloqueo:
            try:
                await almacen.eliminar()
            except ErrorAlmacenSesion:
                return False
            self._limpieza_pendiente = False
            return True

    def cerrar_sesion(self) -> None:
        try:
            self.db.auth.sign_out()
        except (AuthRetryableError, RequestError) as error:
            raise ErrorAutenticacion("conexion") from error
