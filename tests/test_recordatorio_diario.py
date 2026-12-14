import unittest
from unittest.mock import AsyncMock

from services.recordatorio_diario import RecordatorioDiario, ID_RECORDATORIO


class Preferencias:
    def __init__(self):
        self.datos = {}

    async def get(self, clave):
        return self.datos.get(clave)

    async def set(self, clave, valor):
        self.datos[clave] = valor
        return True


class PruebasRecordatorio(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.prefs = Preferencias()
        self.notificaciones = AsyncMock()
        self.notificaciones.request_permissions.return_value = True
        self.servicio = RecordatorioDiario(self.prefs, self.notificaciones)

    async def test_defecto_y_aislamiento(self):
        self.assertEqual(await self.servicio.leer('a'), {'activo': False, 'hora': '20:30'})
        await self.servicio.configurar('a', True, '19:45')
        self.assertFalse((await self.servicio.leer('b'))['activo'])
        self.assertEqual((await RecordatorioDiario(self.prefs, self.notificaciones).leer('a'))['hora'], '19:45')

    async def test_activacion_cambio_y_desactivacion(self):
        self.assertTrue(await self.servicio.configurar('a', True, '20:30'))
        await self.servicio.configurar('a', True, '21:00')
        self.assertEqual([c.args[0] for c in self.notificaciones.schedule.await_args_list], [ID_RECORDATORIO] * 2)
        self.assertFalse(await self.servicio.configurar('a', False, '21:00'))
        self.notificaciones.cancel.assert_awaited_with(ID_RECORDATORIO)
        self.assertFalse((await self.servicio.leer('a'))['activo'])

    async def test_permiso_denegado(self):
        self.notificaciones.request_permissions.return_value = False
        self.assertFalse(await self.servicio.configurar('a', True, '20:30'))
        self.notificaciones.schedule.assert_not_awaited()
        self.assertFalse((await self.servicio.leer('a'))['activo'])

    async def test_error_programacion(self):
        self.notificaciones.schedule.side_effect = RuntimeError('fallo')
        with self.assertRaises(RuntimeError):
            await self.servicio.configurar('a', True, '20:30')
        self.assertFalse((await self.servicio.leer('a'))['activo'])

    async def test_windows_no_finge_recurrencia(self):
        self.servicio.android = False
        with self.assertRaises(RuntimeError):
            await self.servicio.configurar('a', True, '20:30')
        self.notificaciones.schedule.assert_not_awaited()
