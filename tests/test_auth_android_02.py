import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import httpx
from supabase_auth.errors import AuthApiError
import config
from services.autenticacion import ServicioAutenticacion, ErrorAutenticacion


class AutenticacionAndroidTest(unittest.TestCase):
    def test_config_publica_sin_entorno_con_cliente_real(self):
        with patch.dict(config.os.environ, {}, clear=True):
            cliente = config.crear_cliente()
        self.assertIsNotNone(cliente.auth)

    def test_config_ausente_y_json_invalido(self):
        with tempfile.TemporaryDirectory() as carpeta, patch.object(config, 'BASE_DIR', Path(carpeta)), patch.dict(config.os.environ, {}, clear=True):
            with self.assertRaises(RuntimeError):
                config.crear_cliente()
            (Path(carpeta) / 'config_publica.json').write_text('{', encoding='utf-8')
            with self.assertRaises(RuntimeError):
                config.crear_cliente()

    def test_exito_errores_y_cierre(self):
        db = Mock()
        servicio = ServicioAutenticacion(db)
        db.auth.sign_in_with_password.return_value = SimpleNamespace(user=SimpleNamespace(id='id-ficticio'))
        self.assertEqual(servicio.iniciar_sesion(' ficticio@example.invalid ', 'clave-ficticia'), 'id-ficticio')
        servicio.cerrar_sesion()
        db.auth.sign_out.assert_called_once()
        casos = [(AuthApiError('error', 400, 'invalid_credentials'), 'credenciales'),
                 (httpx.ConnectError('error'), 'conexion'),
                 (httpx.ReadTimeout('error'), 'conexion')]
        for excepcion, categoria in casos:
            db.auth.sign_in_with_password.side_effect = excepcion
            with self.subTest(categoria=categoria), self.assertRaises(ErrorAutenticacion) as error:
                servicio.iniciar_sesion('ficticio@example.invalid', 'clave-ficticia')
            self.assertEqual(error.exception.categoria, categoria)
        db.auth.sign_in_with_password.side_effect = AuthApiError('error', 500, 'unexpected_failure')
        with self.assertRaises(AuthApiError):
            servicio.iniciar_sesion('ficticio@example.invalid', 'clave-ficticia')
