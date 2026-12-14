import unittest
from unittest.mock import AsyncMock

from services.almacen_sesion import AlmacenSesion, ErrorAlmacenSesion, SesionAlmacenadaInvalida


class AlmacenSesionTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.servicio = AsyncMock()
        self.servicio.contains_key.return_value = False
        self.almacen = AlmacenSesion(self.servicio)

    async def test_guardar_y_leer(self):
        await self.almacen.guardar('acceso-ficticio', 'renovacion-ficticia')
        self.servicio.get.return_value = self.servicio.set.call_args.args[1]
        self.assertEqual(await self.almacen.leer(), {
            'access_token': 'acceso-ficticio', 'refresh_token': 'renovacion-ficticia'})

    async def test_ausente_y_danado(self):
        self.servicio.get.return_value = None
        self.assertIsNone(await self.almacen.leer())
        for valor in ('{', '{}', '{"access_token":"x","refresh_token":""}'):
            self.servicio.get.return_value = valor
            with self.subTest(valor=valor), self.assertRaises(SesionAlmacenadaInvalida):
                await self.almacen.leer()

    async def test_eliminar_solo_la_clave_de_sesion(self):
        await self.almacen.eliminar()
        self.servicio.remove.assert_awaited_once_with(AlmacenSesion.CLAVE)
        self.servicio.clear.assert_not_called()

    async def test_error_del_servicio_no_se_confunde_con_exito(self):
        for nombre, operacion in (('get', self.almacen.leer), ('set', lambda: self.almacen.guardar('a', 'b')), ('remove', self.almacen.eliminar)):
            getattr(self.servicio, nombre).side_effect = RuntimeError('detalle privado')
            with self.subTest(nombre=nombre), self.assertRaises(ErrorAlmacenSesion):
                await operacion()
