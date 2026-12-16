import asyncio
import contextlib
import io
import os
import threading
import time
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import flet as ft
import main
from services.almacen_sesion import AlmacenSesion, SesionAlmacenadaInvalida
from services.autenticacion import ErrorAutenticacion
import test_coordinador_sesiones as casos


respuesta = casos.respuesta


class RobustezTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        await casos.CoordinadorTest.asyncSetUp(self)
    async def test_cancelacion_refresh_espera_hilo_y_cierre_espera_bloqueo(self):
        inicio, fin = threading.Event(), threading.Event()
        def renovar(_):
            inicio.set()
            fin.wait(5)
            return respuesta("acceso-2", "refresh-2")
        self.db.auth.refresh_session.side_effect = renovar
        tarea = asyncio.create_task(self.auth.renovar(self.almacen))
        self.assertTrue(await asyncio.to_thread(inicio.wait, 5))
        tarea.cancel()
        cierre = asyncio.create_task(self.auth.cerrar_y_limpiar(self.almacen))
        await asyncio.sleep(0)
        await asyncio.sleep(0)
        self.assertFalse(tarea.done())
        self.assertFalse(cierre.done())
        tarea.cancel()
        fin.set()
        with self.assertRaises(asyncio.CancelledError):
            await tarea
        self.assertEqual(await cierre, (True, True, True))
        self.assertEqual((await self.almacen.leer_estado())[0], "ausente")
        self.assertNotIn("refresh-2", " ".join(self.seguro.escrituras))

    async def test_cancelacion_sign_out_espera_hilo_e_impide_nuevo_login(self):
        inicio, fin = threading.Event(), threading.Event()
        def salir():
            inicio.set()
            fin.wait(5)
        self.db.auth.sign_out.side_effect = salir
        cierre = asyncio.create_task(self.auth.cerrar_y_limpiar(self.almacen))
        self.assertTrue(await asyncio.to_thread(inicio.wait, 5))
        cierre.cancel()
        await asyncio.sleep(0)
        self.assertFalse(cierre.done())
        with self.assertRaises(ErrorAutenticacion):
            await self.auth.iniciar_y_guardar("a@example.invalid", "clave-falsa", self.almacen)
        fin.set()
        with self.assertRaises(asyncio.CancelledError):
            await cierre
        self.assertEqual((await self.almacen.leer_estado())[0], "ausente")
        self.assertEqual(await self.auth.iniciar_y_guardar("a@example.invalid", "clave-falsa", self.almacen), ("u", True))

    async def test_cancelacion_durante_guardado_no_deja_escritura_tras_cierre(self):
        inicio, fin = asyncio.Event(), asyncio.Event()
        original = self.seguro.set
        async def set_lento(clave, valor):
            if "acceso-3" in valor:
                inicio.set()
                await fin.wait()
            await original(clave, valor)
        self.seguro.set = set_lento
        self.db.auth.sign_in_with_password.return_value = respuesta("acceso-3", "refresh-3")
        login = asyncio.create_task(self.auth.iniciar_y_guardar("a@example.invalid", "clave-falsa", self.almacen))
        await asyncio.wait_for(inicio.wait(), 5)
        login.cancel()
        cierre = asyncio.create_task(self.auth.cerrar_y_limpiar(self.almacen))
        await asyncio.sleep(0)
        await asyncio.sleep(0)
        self.assertFalse(login.done())
        self.assertFalse(cierre.done())
        fin.set()
        with self.assertRaises(asyncio.CancelledError):
            await login
        self.assertEqual(await cierre, (True, True, True))
        self.assertEqual((await self.almacen.leer_estado())[0], "ausente")

    async def test_cancelacion_guardado_rotado_conserva_sesion_coherente(self):
        inicio, fin = asyncio.Event(), asyncio.Event()
        original = self.seguro.set
        async def set_lento(clave, valor):
            if "acceso-2" in valor:
                inicio.set()
                await fin.wait()
            await original(clave, valor)
        self.seguro.set = set_lento
        tarea = asyncio.create_task(self.auth.renovar(self.almacen))
        await asyncio.wait_for(inicio.wait(), 5)
        tarea.cancel()
        await asyncio.sleep(0)
        self.assertFalse(tarea.done())
        fin.set()
        with self.assertRaises(asyncio.CancelledError):
            await tarea
        self.assertTrue(self.auth.persistencia_actualizada)
        self.assertEqual(self.auth._sesion.refresh_token, "refresh-2")
        self.assertEqual((await self.almacen.leer())["refresh_token"], "refresh-2")

    async def test_cancelacion_login_en_hilo_no_reactiva_tras_cierre(self):
        inicio, fin = threading.Event(), threading.Event()
        def login(_):
            inicio.set()
            fin.wait(5)
            return respuesta("acceso-3", "refresh-3")
        self.db.auth.sign_in_with_password.side_effect = login
        tarea = asyncio.create_task(self.auth.iniciar_y_guardar("a@example.invalid", "clave-falsa", self.almacen))
        self.assertTrue(await asyncio.to_thread(inicio.wait, 5))
        tarea.cancel()
        cierre = asyncio.create_task(self.auth.cerrar_y_limpiar(self.almacen))
        await asyncio.sleep(0)
        fin.set()
        with self.assertRaises(asyncio.CancelledError):
            await tarea
        await cierre
        self.assertEqual((await self.almacen.leer_estado())[0], "ausente")
        self.assertNotIn("refresh-3", " ".join(self.seguro.escrituras))

    async def test_estados_reinicio_y_corruptos(self):
        await self.almacen.marcar_cierre()
        self.assertEqual((await AlmacenSesion(self.seguro).leer_estado())[0], "cerrada")
        await self.almacen.eliminar()
        self.assertEqual((await AlmacenSesion(self.seguro).leer_estado())[0], "ausente")
        for valor in ('{', '{}', '{"access_token":"a"}',
                      '{"access_token":"a","access_token":"b","refresh_token":"c"}',
                      '{"access_token":" ","refresh_token":"c"}',
                      '{"estado":"cerrada","refresh_token":"c"}'):
            self.seguro.datos[AlmacenSesion.CLAVE] = valor
            with self.subTest(valor=valor), self.assertRaises(SesionAlmacenadaInvalida):
                await AlmacenSesion(self.seguro).leer_estado()

    async def test_fallo_marca_de_renovacion_impide_rotacion(self):
        self.seguro.falla_set = True
        self.assertFalse(await self.auth.renovar(self.almacen))
        self.db.auth.refresh_session.assert_not_called()

    async def test_error_red_no_reintenta_token_incierto(self):
        import httpx
        self.db.auth.refresh_session.side_effect = httpx.ReadTimeout("token-falso")
        with self.assertRaises(ErrorAutenticacion):
            await self.auth.renovar(self.almacen)
        with self.assertRaises(ErrorAutenticacion) as error:
            await self.auth.renovar(self.almacen)
        self.assertEqual(error.exception.categoria, "renovacion_incierta")
        self.db.auth.refresh_session.assert_called_once()
        self.assertEqual((await self.almacen.leer_estado())[0], "renovacion_pendiente")

    async def test_diagnostico_realiza_una_renovacion_y_no_muestra_secretos(self):
        from test_errores_datos import Pagina, accion, recorrer
        pagina, repo = Pagina(), Mock()
        repo.consultar_victorias.return_value = []
        repo.consultar_habitos.return_value = []
        repo.consultar_marcas.return_value = set()
        repo.consultar_cierre.return_value = {}
        self.db.auth.sign_in_with_password.return_value.session.expires_at = time.time() + 3600
        self.db.auth.refresh_session.return_value.session.expires_at = time.time() + 3600
        salida = io.StringIO()
        with patch.dict(os.environ, {"MIS_VICTORIAS_DIAGNOSTICO_RENOVACION": "1"}), patch.object(main, "crear_cliente", return_value=self.db), patch.object(main, "Repositorio", return_value=repo), patch.object(main, "AlmacenSesion", return_value=self.almacen), contextlib.redirect_stdout(salida):
            main.main(pagina)
            await pagina.pending
            def buscar(tipo, **atributos):
                return next(c for c in recorrer(pagina.controls[0]) if isinstance(c, tipo) and all(getattr(c, k, None) == v for k, v in atributos.items()))
            buscar(ft.TextField, label="Correo electrónico").value = "a@example.invalid"
            buscar(ft.TextField, label="Contraseña").value = "clave-falsa"
            boton = buscar(ft.Button, content="Iniciar sesión")
            await boton.on_click(SimpleNamespace(control=boton))
            async with asyncio.timeout(3):
                while "AUTH_RENOVACION" not in salida.getvalue():
                    await asyncio.sleep(0.01)
            self.assertIn("confirmada=True verificada=True", salida.getvalue())
            boton = accion(pagina.controls[0], "Cerrar sesión")
            await boton.on_click(SimpleNamespace(control=boton))
        for secreto in ("acceso-1", "refresh-1", "acceso-2", "refresh-2", "clave-falsa", "a@example.invalid"):
            self.assertNotIn(secreto, salida.getvalue())
