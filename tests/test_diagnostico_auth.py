import io
import unittest
import httpx
from supabase_auth.errors import AuthApiError
from contextlib import redirect_stdout
from unittest.mock import patch

from services.diagnostico_auth import registrar


class DiagnosticoAuthTest(unittest.TestCase):
    def test_optativo_y_sin_mensaje_sensible(self):
        salida = io.StringIO()
        with patch.dict('os.environ', {}, clear=True), redirect_stdout(salida):
            registrar('inicio_sesion', ValueError('secreto simulado'), 'interno')
        self.assertEqual(salida.getvalue(), '')
        with patch.dict('os.environ', {'MIS_VICTORIAS_DIAGNOSTICO': '1'}), redirect_stdout(salida):
            registrar('inicio_sesion', ValueError('secreto simulado'), 'interno')
        self.assertIn('excepcion=ValueError', salida.getvalue())
        self.assertNotIn('secreto simulado', salida.getvalue())

    def test_codigo_auth_limitado_a_lista_segura(self):
        salida = io.StringIO()
        with patch.dict('os.environ', {'MIS_VICTORIAS_DIAGNOSTICO': '1'}), redirect_stdout(salida):
            registrar('inicio_sesion', AuthApiError('secreto', 401, 'invalid_credentials'), 'interno')
            registrar('inicio_sesion', AuthApiError('secreto', 401, 'dato_sensible_simulado'), 'interno')
        self.assertIn('codigo=invalid_credentials', salida.getvalue())
        self.assertIn('codigo=otro_o_ausente', salida.getvalue())
        self.assertNotIn('dato_sensible_simulado', salida.getvalue())

    def test_estado_http_de_causa_sin_exponer_respuesta(self):
        request = httpx.Request('POST', 'https://example.invalid')
        respuesta = httpx.Response(401, request=request, text='secreto simulado')
        causa = httpx.HTTPStatusError('secreto simulado', request=request, response=respuesta)
        error = RuntimeError('secreto simulado')
        error.__cause__ = causa
        salida = io.StringIO()
        with patch.dict('os.environ', {'MIS_VICTORIAS_DIAGNOSTICO': '1'}), redirect_stdout(salida):
            registrar('inicio_sesion', error, 'interno')
        self.assertIn('excepcion=RuntimeError causa=HTTPStatusError', salida.getvalue())
        self.assertIn('http=401', salida.getvalue())
        self.assertNotIn('secreto simulado', salida.getvalue())
