import asyncio
import contextlib
import io
import threading
import time
import tempfile
import unittest
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import Mock, patch
from pathlib import Path

import flet as ft
import httpx
import jwt
import main
from supabase import create_client, ClientOptions
from supabase_auth.errors import AuthApiError
from supabase_auth.types import User
from services.almacen_sesion import AlmacenSesion
from services.autenticacion import ServicioAutenticacion, ErrorAutenticacion
from test_coordinador_sesiones import SeguroFalso, respuesta
from test_errores_datos import Pagina, recorrer


def token(exp):
    return jwt.encode({"exp": int(exp), "sub": "usuario-falso"}, "clave-prueba-ficticia-solo-para-tests-0000", algorithm="HS256")


class RestauracionTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.db = Mock()
        self.secure = SeguroFalso()
        self.almacen = AlmacenSesion(self.secure)
        self.auth = ServicioAutenticacion(self.db)
        self.usuario = User(id="usuario-falso", app_metadata={}, user_metadata={}, aud="authenticated", created_at=datetime.now(timezone.utc))
        self.db.auth.get_user.return_value = SimpleNamespace(user=self.usuario)

    async def guardar(self, expirado=False):
        acceso = token(time.time() + (-60 if expirado else 3600))
        await self.almacen.guardar(acceso, "refresh-falso")
        return acceso

    async def test_ausencia_cierre_y_estados_no_recuperables(self):
        self.assertEqual((await self.auth.restaurar(self.almacen))[0], "ausente")
        await self.almacen.marcar_cierre()
        self.assertEqual((await self.auth.restaurar(self.almacen))[0], "cerrada")
        await self.almacen.marcar_renovacion()
        self.assertEqual((await self.auth.restaurar(self.almacen))[0], "renovacion_pendiente")
        self.secure.datos[AlmacenSesion.CLAVE] = '{"access_token":"incompleto"}'
        self.assertEqual((await self.auth.restaurar(self.almacen))[0], "corrupta")
        self.db.auth.set_session.assert_not_called()

    async def test_vigente_verifica_usuario_sin_renovar_y_actualiza_cliente(self):
        acceso = await self.guardar()
        self.assertEqual(await self.auth.restaurar(self.almacen), ("activa", "usuario-falso", True))
        self.db.auth.get_user.assert_called_once_with(acceso)
        self.db.auth._save_session.assert_called_once()
        self.db.auth._notify_all_subscribers.assert_called_once()
        self.db.auth.set_session.assert_not_called()
        self.assertIs(self.auth.db, self.db)
        self.assertEqual((await self.almacen.leer())["access_token"], acceso)

    async def test_sdk_real_sin_red_recibe_cabecera_de_usuario_restaurado(self):
        acceso = await self.guardar()
        cliente = create_client("https://ejemplo.invalid", "clave-publica-ficticia", options=ClientOptions(auto_refresh_token=False))
        coordinador = ServicioAutenticacion(cliente)
        with patch.object(cliente.auth, "get_user", return_value=SimpleNamespace(user=self.usuario)):
            self.assertEqual((await coordinador.restaurar(self.almacen))[0], "activa")
        self.assertEqual(cliente.options.headers["Authorization"], f"Bearer {acceso}")
        self.assertEqual(cliente.auth.get_session().user.id, "usuario-falso")

    async def test_expirada_rota_una_vez_y_guarda_la_nueva_pareja(self):
        acceso = await self.guardar(True)
        self.db.auth.set_session.return_value = respuesta("nuevo-acceso", "nuevo-refresh", "usuario-falso")
        self.assertEqual(await self.auth.restaurar(self.almacen), ("activa", "usuario-falso", True))
        self.db.auth.set_session.assert_called_once_with(acceso, "refresh-falso")
        self.assertEqual(await self.almacen.leer(), {"access_token": "nuevo-acceso", "refresh_token": "nuevo-refresh"})
        self.db.auth.refresh_session.assert_not_called()

    async def test_fallo_escritura_tras_rotacion_deja_marca(self):
        await self.guardar(True)
        self.db.auth.set_session.return_value = respuesta("nuevo-acceso", "nuevo-refresh", "usuario-falso")
        original = self.secure.set
        async def set_parcial(clave, valor):
            if "nuevo-refresh" in valor:
                raise RuntimeError("secreto")
            await original(clave, valor)
        self.secure.set = set_parcial
        self.assertEqual(await self.auth.restaurar(self.almacen), ("activa", "usuario-falso", False))
        self.assertEqual((await self.almacen.leer_estado())[0], "renovacion_pendiente")

    async def test_red_vigente_conserva_credenciales_y_no_accede(self):
        acceso = await self.guardar()
        self.db.auth.get_user.side_effect = httpx.ConnectError("secreto")
        self.assertEqual((await self.auth.restaurar(self.almacen))[0], "conexion")
        self.assertEqual((await self.almacen.leer())["access_token"], acceso)
        self.db.auth._save_session.assert_not_called()

    async def test_red_expirada_no_repite_token_incierto(self):
        await self.guardar(True)
        self.db.auth.set_session.side_effect = httpx.ReadTimeout("secreto")
        self.assertEqual((await self.auth.restaurar(self.almacen))[0], "incierta")
        self.assertEqual((await self.auth.restaurar(self.almacen))[0], "renovacion_pendiente")
        self.db.auth.set_session.assert_called_once()

    async def test_expirada_sin_conexion_conserva_credenciales(self):
        acceso = await self.guardar(True)
        self.db.auth.set_session.side_effect = httpx.ConnectError("secreto")
        self.assertEqual((await self.auth.restaurar(self.almacen))[0], "conexion")
        self.assertEqual((await self.almacen.leer())["access_token"], acceso)

    async def test_revocada_y_error_de_lectura(self):
        await self.guardar()
        self.db.auth.get_user.side_effect = AuthApiError("secreto", 401, "bad_jwt")
        self.assertEqual((await self.auth.restaurar(self.almacen))[0], "revocada")
        async def fallar(_):
            raise RuntimeError("secreto")
        self.secure.get = fallar
        self.assertEqual((await self.auth.restaurar(self.almacen))[0], "almacen")

    async def test_cierre_durante_restauracion_y_sin_fuga(self):
        await self.guardar()
        inicio, fin = threading.Event(), threading.Event()
        def get_user(_):
            inicio.set()
            fin.wait(5)
            return SimpleNamespace(user=self.usuario)
        self.db.auth.get_user.side_effect = get_user
        with contextlib.redirect_stdout(io.StringIO()) as salida:
            tarea = asyncio.create_task(self.auth.restaurar(self.almacen))
            self.assertTrue(await asyncio.to_thread(inicio.wait, 5))
            cierre = asyncio.create_task(self.auth.cerrar_y_limpiar(self.almacen))
            await asyncio.sleep(0)
            fin.set()
            with self.assertRaises(ErrorAutenticacion):
                await tarea
            self.assertEqual(await cierre, (True, True, True))
            self.assertEqual((await self.auth.restaurar(self.almacen))[0], "ausente")
        self.assertNotIn("refresh-falso", salida.getvalue())

    async def test_dos_restauraciones_comparten_operacion(self):
        await self.guardar()
        inicio, fin = threading.Event(), threading.Event()
        def get_user(_):
            inicio.set()
            fin.wait(5)
            return SimpleNamespace(user=self.usuario)
        self.db.auth.get_user.side_effect = get_user
        primera = asyncio.create_task(self.auth.restaurar(self.almacen))
        self.assertTrue(await asyncio.to_thread(inicio.wait, 5))
        segunda = asyncio.create_task(self.auth.restaurar(self.almacen))
        await asyncio.sleep(0)
        fin.set()
        self.assertEqual([r[0] for r in await asyncio.gather(primera, segunda)], ["activa", "activa"])
        self.db.auth.get_user.assert_called_once()

    async def test_arranque_interfaz_muestra_carga_y_luego_inicio(self):
        await self.guardar()
        pagina, repo = Pagina(), Mock()
        repo.consultar_victorias.return_value = []
        repo.consultar_habitos.return_value = []
        repo.consultar_marcas.return_value = set()
        repo.consultar_cierre.return_value = {}
        with patch.object(main, "crear_cliente", return_value=self.db), patch.object(main, "Repositorio", return_value=repo), patch.object(main, "AlmacenSesion", return_value=self.almacen):
            main.main(pagina)
            textos = " ".join(str(c.value) for c in recorrer(pagina.controls[0]) if isinstance(c, ft.Text))
            self.assertIn("Preparando tu espacio", textos)
            self.assertFalse(any(isinstance(c, ft.TextField) for c in recorrer(pagina.controls[0])))
            await pagina.pending
            self.assertTrue(any(isinstance(c, ft.Button) and c.content == "Cerrar sesión" for c in recorrer(pagina.controls[0])))
            boton = next(c for c in recorrer(pagina.controls[0]) if isinstance(c, ft.Button) and c.content == "Cerrar sesión")
            await boton.on_click(SimpleNamespace(control=boton))

    async def test_timeout_interfaz_reintenta_misma_operacion(self):
        pagina = Pagina()
        liberar = asyncio.Event()
        llamadas = 0
        async def restaurar(*_):
            nonlocal llamadas
            llamadas += 1
            await liberar.wait()
            return "ausente", None, False
        with patch.object(main, "crear_cliente", return_value=self.db), patch.object(main.ServicioAutenticacion, "restaurar", restaurar), patch.object(main, "TIEMPO_LIMITE_RESTAURACION", 0.01):
            main.main(pagina)
            await pagina.pending
            boton = next(c for c in recorrer(pagina.controls[0]) if isinstance(c, ft.Button) and c.content == "Reintentar")
            liberar.set()
            await asyncio.sleep(0)
            await boton.on_click(SimpleNamespace(control=boton))
            self.assertEqual(llamadas, 1)
            self.assertTrue(any(isinstance(c, ft.Button) and c.content == "Iniciar sesión" for c in recorrer(pagina.controls[0])))

    async def test_fallo_conexion_interfaz_ofrece_reintento_sin_login(self):
        await self.guardar()
        self.db.auth.get_user.side_effect = httpx.ConnectError("secreto")
        pagina = Pagina()
        with patch.object(main, "crear_cliente", return_value=self.db), patch.object(main, "AlmacenSesion", return_value=self.almacen):
            main.main(pagina)
            await pagina.pending
            controles = list(recorrer(pagina.controls[0]))
            self.assertTrue(any(isinstance(c, ft.Button) and c.content == "Reintentar" for c in controles))
            self.assertFalse(any(isinstance(c, ft.TextField) for c in controles))
            self.assertEqual((await self.almacen.leer_estado())[0], "sesion")

    async def test_cambio_cuenta_y_archivos_personales(self):
        await self.guardar()
        with tempfile.TemporaryDirectory() as carpeta:
            archivo = Path(carpeta) / "frase.txt"
            archivo.write_text("personal", encoding="utf8")
            await self.auth.restaurar(self.almacen)
            await self.auth.cerrar_y_limpiar(self.almacen)
            self.db.auth.sign_in_with_password.return_value = respuesta("otro-acceso", "otro-refresh", "otra-identidad")
            self.assertEqual(await self.auth.iniciar_y_guardar("cuenta@example.invalid", "clave-falsa", self.almacen), ("otra-identidad", True))
            self.assertEqual((await self.almacen.leer())["refresh_token"], "otro-refresh")
            self.assertEqual(archivo.read_text(encoding="utf8"), "personal")
