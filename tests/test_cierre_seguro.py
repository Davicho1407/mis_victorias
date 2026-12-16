import asyncio
import contextlib
import io
import os
import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import flet as ft
import httpx
import main
from services.almacen_sesion import AlmacenSesion, ErrorAlmacenSesion
from services.autenticacion import ErrorAutenticacion, ServicioAutenticacion
from test_errores_datos import Pagina, accion, recorrer


class CierreSeguroTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.db = Mock()
        self.db.auth.sign_in_with_password.return_value = SimpleNamespace(
            user=SimpleNamespace(id="usuario"),
            session=SimpleNamespace(access_token="token-falso", refresh_token="refresh-falso"))
        self.secure = AsyncMock()
        self.secure.contains_key.return_value = False
        self.almacen = AlmacenSesion(self.secure)
        self.auth = ServicioAutenticacion(self.db)

    async def test_cierre_normal_y_login_posterior(self):
        await self.auth.iniciar_y_guardar("test@example.invalid", "clave-falsa", self.almacen)
        self.assertEqual(await self.auth.cerrar_y_limpiar(self.almacen), (True, True, True))
        self.secure.remove.assert_awaited_once_with(AlmacenSesion.CLAVE)
        self.secure.contains_key.assert_awaited_once_with(AlmacenSesion.CLAVE)
        self.secure.clear.assert_not_called()
        self.db.auth.sign_out.assert_called_once_with()
        self.assertEqual(await self.auth.iniciar_y_guardar("test@example.invalid", "clave-falsa", self.almacen), ("usuario", True))

    async def test_error_remoto_descarta_sesion_local(self):
        self.db.auth.sign_out.side_effect = httpx.ConnectError("token-falso")
        with contextlib.redirect_stdout(io.StringIO()) as salida:
            self.assertEqual(await self.auth.cerrar_y_limpiar(self.almacen), (True, False, True))
        self.assertNotIn("token-falso", salida.getvalue())
        self.db.auth._remove_session.assert_called_once()
        self.db.auth._notify_all_subscribers.assert_called_once_with("SIGNED_OUT", None)

    async def test_fallo_limpieza_bloquea_login_hasta_reintento(self):
        self.secure.remove.side_effect = RuntimeError("token-falso")
        self.assertEqual(await self.auth.cerrar_y_limpiar(self.almacen), (False, True, True))
        with self.assertRaises(ErrorAutenticacion):
            await self.auth.iniciar_y_guardar("test@example.invalid", "clave-falsa", self.almacen)
        self.db.auth.sign_in_with_password.assert_not_called()
        self.secure.remove.side_effect = None
        self.assertTrue(await self.auth.reintentar_limpieza(self.almacen))
        self.assertEqual(await self.auth.iniciar_y_guardar("test@example.invalid", "clave-falsa", self.almacen), ("usuario", True))

    async def test_verificacion_detecta_credencial_residual(self):
        self.secure.contains_key.return_value = True
        self.assertEqual(await self.auth.cerrar_y_limpiar(self.almacen), (False, True, True))

    async def test_guardado_pendiente_y_doble_cierre(self):
        iniciado, liberar = asyncio.Event(), asyncio.Event()
        datos = {}

        async def guardar(key, value):
            iniciado.set()
            await liberar.wait()
            datos[key] = value

        async def eliminar(key):
            datos.pop(key, None)

        self.secure.set.side_effect = guardar
        self.secure.remove.side_effect = eliminar
        login = asyncio.create_task(self.auth.iniciar_y_guardar("test@example.invalid", "clave-falsa", self.almacen))
        await iniciado.wait()
        cierre = asyncio.create_task(self.auth.cerrar_y_limpiar(self.almacen))
        await asyncio.sleep(0)
        self.assertIsNone(await self.auth.cerrar_y_limpiar(self.almacen))
        liberar.set()
        with self.assertRaises(ErrorAutenticacion) as error:
            await login
        self.assertEqual(error.exception.categoria, "cancelada")
        self.assertEqual(await cierre, (True, True, True))
        self.assertEqual(datos, {})
        self.secure.remove.assert_awaited_once()
        self.db.auth.sign_out.assert_called_once()

    async def test_archivos_personales_no_se_tocan(self):
        with tempfile.TemporaryDirectory() as directorio:
            archivo = Path(directorio) / "frase-personal.txt"
            archivo.write_text("frase", encoding="utf8")
            await self.auth.cerrar_y_limpiar(self.almacen)
            self.assertEqual(archivo.read_text(encoding="utf8"), "frase")
            self.secure.clear.assert_not_called()

    async def test_resultado_tardio_de_login_no_reescribe(self):
        iniciado, liberar = threading.Event(), threading.Event()
        respuesta = self.db.auth.sign_in_with_password.return_value
        def autenticar(_):
            iniciado.set()
            liberar.wait(5)
            return respuesta
        self.db.auth.sign_in_with_password.side_effect = autenticar
        login = asyncio.create_task(self.auth.iniciar_y_guardar("test@example.invalid", "clave-falsa", self.almacen))
        await asyncio.to_thread(iniciado.wait, 5)
        cierre = asyncio.create_task(self.auth.cerrar_y_limpiar(self.almacen))
        await asyncio.sleep(0)
        liberar.set()
        with self.assertRaises(ErrorAutenticacion):
            await login
        await cierre
        self.assertTrue(all(call.args[1] == AlmacenSesion.INVALIDADA for call in self.secure.set.await_args_list))

    async def test_diagnostico_solo_publica_existencia(self):
        self.secure.contains_key.side_effect = [True, False]
        salida = io.StringIO()
        with patch.dict(os.environ, {"MIS_VICTORIAS_DIAGNOSTICO_ALMACEN": "1"}), contextlib.redirect_stdout(salida):
            await self.auth.iniciar_y_guardar("test@example.invalid", "clave-falsa", self.almacen)
            await self.auth.cerrar_y_limpiar(self.almacen)
        self.assertIn("tras_guardar_existe=True", salida.getvalue())
        self.assertIn("tras_eliminar_existe=False", salida.getvalue())
        for secreto in ("token-falso", "refresh-falso", "clave-falsa", "test@example.invalid"):
            self.assertNotIn(secreto, salida.getvalue())

    async def test_interfaz_fallo_limpieza_reintenta_sin_acceso_privado(self):
        page, repo = Pagina(), Mock()
        repo.consultar_victorias.return_value = []
        repo.consultar_habitos.return_value = []
        repo.consultar_marcas.return_value = set()
        repo.consultar_cierre.return_value = {}
        with patch.object(main, "crear_cliente", return_value=self.db), patch.object(main, "Repositorio", return_value=repo), patch.object(main.AlmacenSesion, "leer_estado", new_callable=AsyncMock, return_value=("ausente", None)), patch.object(main.AlmacenSesion, "guardar", new_callable=AsyncMock), patch.object(main.AlmacenSesion, "eliminar", new_callable=AsyncMock) as eliminar:
            main.main(page)
            await page.pending
            def buscar(tipo, **atributos):
                return next(c for c in recorrer(page.controls[0]) if isinstance(c, tipo) and all(getattr(c, k, None) == v for k, v in atributos.items()))
            buscar(ft.TextField, label="Correo electrónico").value = "test@example.invalid"
            buscar(ft.TextField, label="Contraseña").value = "clave-falsa"
            boton = buscar(ft.Button, content="Iniciar sesión")
            await boton.on_click(SimpleNamespace(control=boton))
            eliminar.side_effect = [ErrorAlmacenSesion(), None]
            boton = accion(page.controls[0], "Cerrar sesión")
            await boton.on_click(SimpleNamespace(control=boton))
            self.assertIsNone(page.navigation_bar)
            self.assertFalse(any(isinstance(c, ft.TextField) for c in recorrer(page.controls[0])))
            boton = buscar(ft.Button, content="Reintentar limpieza")
            await boton.on_click(SimpleNamespace(control=boton))
            buscar(ft.Button, content="Iniciar sesión")
