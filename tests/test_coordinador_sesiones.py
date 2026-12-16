import asyncio
import contextlib
import io
import threading
import time
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import flet as ft
import httpx
import main
from supabase_auth.errors import AuthApiError
from services.almacen_sesion import AlmacenSesion, ErrorAlmacenSesion
from services.autenticacion import ServicioAutenticacion, ErrorAutenticacion
from test_errores_datos import Pagina, accion, recorrer


class SeguroFalso:
    def __init__(self):
        self.datos = {}
        self.falla_set = False
        self.falla_remove = False
        self.escrituras = []

    async def set(self, clave, valor):
        if self.falla_set:
            raise RuntimeError("secreto-falso")
        self.datos[clave] = valor
        self.escrituras.append(valor)

    async def get(self, clave):
        return self.datos.get(clave)

    async def remove(self, clave):
        if self.falla_remove:
            raise RuntimeError("secreto-falso")
        self.datos.pop(clave, None)

    async def contains_key(self, clave):
        return clave in self.datos


def respuesta(acceso, refresh, usuario="u"):
    return SimpleNamespace(user=SimpleNamespace(id=usuario), session=SimpleNamespace(
        access_token=acceso, refresh_token=refresh, expires_at=2000000000))


class CoordinadorTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.db = Mock()
        self.db.auth.sign_in_with_password.return_value = respuesta("acceso-1", "refresh-1")
        self.db.auth.refresh_session.return_value = respuesta("acceso-2", "refresh-2")
        self.seguro = SeguroFalso()
        self.almacen = AlmacenSesion(self.seguro)
        self.auth = ServicioAutenticacion(self.db)
        await self.auth.iniciar_y_guardar("a@example.invalid", "clave-falsa", self.almacen)

    async def test_rotacion_guarda_pareja_y_mismo_cliente(self):
        self.assertTrue(await self.auth.renovar(self.almacen))
        self.db.auth.refresh_session.assert_called_once_with("refresh-1")
        self.assertEqual(await self.almacen.leer(), {"access_token": "acceso-2", "refresh_token": "refresh-2"})
        self.assertIs(self.auth.db, self.db)

    async def test_fallo_escritura_tras_rotacion(self):
        original = self.seguro.set
        async def fallar_token(clave, valor):
            if valor != AlmacenSesion.RENOVACION_PENDIENTE:
                raise RuntimeError("secreto-falso")
            await original(clave, valor)
        self.seguro.set = fallar_token
        with contextlib.redirect_stdout(io.StringIO()) as salida:
            self.assertFalse(await self.auth.renovar(self.almacen))
        self.assertFalse(self.auth.persistencia_actualizada)
        self.assertEqual(self.auth._sesion.refresh_token, "refresh-2")
        self.assertEqual((await self.almacen.leer_estado())[0], "renovacion_pendiente")
        self.assertNotIn("refresh-2", salida.getvalue())

    async def test_dos_renovaciones_solo_una_peticion(self):
        inicio, fin = threading.Event(), threading.Event()
        def renovar(_):
            inicio.set()
            fin.wait(5)
            return respuesta("acceso-2", "refresh-2")
        self.db.auth.refresh_session.side_effect = renovar
        primera = asyncio.create_task(self.auth.renovar(self.almacen))
        await asyncio.to_thread(inicio.wait, 5)
        segunda = asyncio.create_task(self.auth.renovar(self.almacen))
        await asyncio.sleep(0)
        fin.set()
        self.assertEqual(await asyncio.gather(primera, segunda), [True, True])
        self.db.auth.refresh_session.assert_called_once()

    async def test_cierre_durante_renovacion_no_persiste_resultado_tardio(self):
        inicio, fin = threading.Event(), threading.Event()
        def renovar(_):
            inicio.set()
            fin.wait(5)
            return respuesta("acceso-2", "refresh-2")
        self.db.auth.refresh_session.side_effect = renovar
        tarea = asyncio.create_task(self.auth.renovar(self.almacen))
        await asyncio.to_thread(inicio.wait, 5)
        cierre = asyncio.create_task(self.auth.cerrar_y_limpiar(self.almacen))
        await asyncio.sleep(0)
        fin.set()
        with self.assertRaises(ErrorAutenticacion):
            await tarea
        await cierre
        self.assertNotIn("acceso-2", " ".join(self.seguro.escrituras))
        self.assertIsNone(await self.almacen.leer())

    async def test_nuevo_login_invalida_renovacion_anterior(self):
        inicio, fin = threading.Event(), threading.Event()
        def renovar(_):
            inicio.set()
            fin.wait(5)
            return respuesta("acceso-2", "refresh-2")
        self.db.auth.refresh_session.side_effect = renovar
        tarea = asyncio.create_task(self.auth.renovar(self.almacen))
        await asyncio.to_thread(inicio.wait, 5)
        self.db.auth.sign_in_with_password.return_value = respuesta("acceso-3", "refresh-3", "v")
        login = asyncio.create_task(self.auth.iniciar_y_guardar("b@example.invalid", "clave-falsa", self.almacen))
        await asyncio.sleep(0)
        fin.set()
        with self.assertRaises(ErrorAutenticacion):
            await tarea
        self.assertEqual(await login, ("v", True))
        self.assertEqual((await self.almacen.leer())["refresh_token"], "refresh-3")

    async def test_red_y_revocacion(self):
        for error, categoria in ((httpx.ConnectError("secreto-falso"), "conexion"),
                                 (AuthApiError("secreto-falso", 400, "refresh_token_not_found"), "sesion_invalida")):
            self.auth._renovacion_incierta = False
            self.db.auth.refresh_session.side_effect = error
            with self.assertRaises(ErrorAutenticacion) as resultado:
                await self.auth.renovar(self.almacen)
            self.assertEqual(resultado.exception.categoria, categoria)

    async def test_usuario_distinto_se_rechaza(self):
        self.db.auth.refresh_session.return_value = respuesta("acceso-2", "refresh-2", "otro")
        with self.assertRaises(ErrorAutenticacion):
            await self.auth.renovar(self.almacen)
        self.assertFalse(self.auth.persistencia_actualizada)

    async def test_marca_durable_si_falla_eliminacion_y_reinicio(self):
        self.seguro.falla_remove = True
        self.assertEqual(await self.auth.cerrar_y_limpiar(self.almacen), (False, True, True))
        reiniciado = AlmacenSesion(self.seguro)
        self.assertEqual(await self.seguro.get(reiniciado.CLAVE), reiniciado.INVALIDADA)
        self.assertIsNone(await reiniciado.leer())

    async def test_fallo_marca_y_eliminacion_no_es_garantia_durable(self):
        self.seguro.falla_set = self.seguro.falla_remove = True
        self.assertEqual(await self.auth.cerrar_y_limpiar(self.almacen), (False, True, True))
        self.assertEqual((await AlmacenSesion(self.seguro).leer())["refresh_token"], "refresh-1")

    async def test_marca_falla_si_no_se_puede_verificar(self):
        self.seguro.falla_set = True
        with self.assertRaises(ErrorAlmacenSesion):
            await self.almacen.marcar_cierre()

    async def test_login_activa_renovacion_en_interfaz(self):
        page, repo = Pagina(), Mock()
        repo.consultar_victorias.return_value = []
        repo.consultar_habitos.return_value = []
        repo.consultar_marcas.return_value = set()
        repo.consultar_cierre.return_value = {}
        self.db.auth.sign_in_with_password.return_value.session.expires_at = time.time() + 60
        self.db.auth.refresh_session.return_value.session.expires_at = time.time() + 3600
        evento = asyncio.Event()
        async def guardar(_, acceso, refresh):
            if refresh == "refresh-2":
                evento.set()
        with patch.object(main, "crear_cliente", return_value=self.db), patch.object(main, "Repositorio", return_value=repo), patch.object(AlmacenSesion, "leer_estado", new_callable=AsyncMock, return_value=("ausente", None)), patch.object(AlmacenSesion, "guardar", guardar), patch.object(AlmacenSesion, "marcar_renovacion", new_callable=AsyncMock), patch.object(AlmacenSesion, "marcar_cierre", new_callable=AsyncMock), patch.object(AlmacenSesion, "eliminar", new_callable=AsyncMock):
            main.main(page)
            await page.pending
            def buscar(tipo, **atributos):
                return next(c for c in recorrer(page.controls[0]) if isinstance(c, tipo) and all(getattr(c, k, None) == v for k, v in atributos.items()))
            buscar(ft.TextField, label="Correo electrónico").value = "a@example.invalid"
            buscar(ft.TextField, label="Contraseña").value = "clave-falsa"
            boton = buscar(ft.Button, content="Iniciar sesión")
            await boton.on_click(SimpleNamespace(control=boton))
            await asyncio.wait_for(evento.wait(), 3)
            self.db.auth.refresh_session.assert_called_once_with("refresh-1")
            boton = accion(page.controls[0], "Cerrar sesión")
            await boton.on_click(SimpleNamespace(control=boton))
