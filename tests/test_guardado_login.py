import contextlib
import io
import os
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import flet as ft
import main
from test_errores_datos import Pagina, accion, recorrer
from supabase_auth.errors import AuthApiError
from services.almacen_sesion import AlmacenSesion
from services.autenticacion import ErrorAutenticacion, ServicioAutenticacion
from services.diagnostico_auth import registrar


class GuardadoLoginTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.db = Mock()
        self.secure = AsyncMock()
        self.almacen = AlmacenSesion(self.secure)
        self.auth = ServicioAutenticacion(self.db)
        self.db.auth.sign_in_with_password.return_value = SimpleNamespace(
            user=SimpleNamespace(id="usuario-falso"),
            session=SimpleNamespace(access_token="acceso-falso", refresh_token="renovacion-falsa"))

    async def test_login_guarda_una_sola_sesion(self):
        usuario, guardada = await self.auth.iniciar_y_guardar(" prueba@example.invalid ", "clave-falsa", self.almacen)
        self.assertEqual((usuario, guardada), ("usuario-falso", True))
        self.db.auth.sign_in_with_password.assert_called_once_with({"email": "prueba@example.invalid", "password": "clave-falsa"})
        self.secure.set.assert_awaited_once()
        self.assertEqual(await self._leer_guardado(), {"access_token": "acceso-falso", "refresh_token": "renovacion-falsa"})

    async def _leer_guardado(self):
        self.secure.get.return_value = self.secure.set.await_args.args[1]
        return await self.almacen.leer()

    async def test_credenciales_invalidas_no_guardan(self):
        self.db.auth.sign_in_with_password.side_effect = AuthApiError("error", 400, "invalid_credentials")
        with self.assertRaises(ErrorAutenticacion) as error:
            await self.auth.iniciar_y_guardar("prueba@example.invalid", "clave-falsa", self.almacen)
        self.assertEqual(error.exception.categoria, "credenciales")
        self.secure.set.assert_not_awaited()

    async def test_sesion_ausente_o_incompleta_no_se_guarda(self):
        for sesion in (None, SimpleNamespace(access_token="acceso-falso", refresh_token="")):
            self.db.auth.sign_in_with_password.return_value.session = sesion
            with self.assertRaises(ErrorAutenticacion) as error:
                await self.auth.iniciar_y_guardar("prueba@example.invalid", "clave-falsa", self.almacen)
            self.assertEqual(error.exception.categoria, "sesion_incompleta")
        self.secure.set.assert_not_awaited()

    async def test_fallo_guardado_conserva_cliente_y_acceso(self):
        self.secure.set.side_effect = RuntimeError("detalle privado")
        self.assertEqual(await self.auth.iniciar_y_guardar("prueba@example.invalid", "clave-falsa", self.almacen), ("usuario-falso", False))
        self.assertIs(self.auth.db, self.db)
        self.db.auth.sign_out.assert_not_called()
        self.secure.set.assert_awaited_once()

    async def test_diagnostico_no_expone_credenciales_ni_tokens(self):
        salida = io.StringIO()
        with patch.dict(os.environ, {"MIS_VICTORIAS_DIAGNOSTICO": "1"}), contextlib.redirect_stdout(salida):
            self.secure.set.side_effect = RuntimeError("clave-falsa acceso-falso renovacion-falsa")
            await self.auth.iniciar_y_guardar("prueba@example.invalid", "clave-falsa", self.almacen)
            registrar("inicio_sesion", ErrorAutenticacion("credenciales"), "credenciales")
        for secreto in ("prueba@example.invalid", "clave-falsa", "acceso-falso", "renovacion-falsa"):
            self.assertNotIn(secreto, salida.getvalue())

    async def test_interfaz_abre_inicio_y_avisa_si_falla_guardado(self):
        page, repo = Pagina(), Mock()
        repo.consultar_victorias.return_value = []
        repo.consultar_habitos.return_value = []
        repo.consultar_marcas.return_value = set()
        repo.consultar_cierre.return_value = {}
        with patch.object(main, "crear_cliente", return_value=self.db), patch.object(main, "Repositorio", return_value=repo), patch.object(main.AlmacenSesion, "leer_estado", new_callable=AsyncMock, return_value=("ausente", None)), patch.object(main.AlmacenSesion, "guardar", new_callable=AsyncMock) as guardar:
            from services.almacen_sesion import ErrorAlmacenSesion
            guardar.side_effect = ErrorAlmacenSesion()
            main.main(page)
            await page.pending
            elementos = list(recorrer(page.controls[0]))
            next(c for c in elementos if isinstance(c, ft.TextField) and c.label == "Correo electrónico").value = "prueba@example.invalid"
            next(c for c in elementos if isinstance(c, ft.TextField) and c.label == "Contraseña").value = "clave-falsa"
            boton = next(c for c in elementos if isinstance(c, ft.Button) and c.content == "Iniciar sesión")
            await boton.on_click(SimpleNamespace(control=boton))
            elementos = list(recorrer(page.controls[0])) + [x for d in page.emergentes for x in recorrer(d)]
            textos = " ".join(str(c.value) for c in elementos if isinstance(c, ft.Text))
            self.assertIn("No se pudo guardar la sesión", textos)
            self.assertIsNotNone(accion(elementos, "Cerrar sesión"))
            guardar.assert_awaited_once_with("acceso-falso", "renovacion-falsa")
