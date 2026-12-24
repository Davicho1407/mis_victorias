"""Sin conexión: pantalla clara con Reintentar; y el círculo de hábito que cambia al instante."""
import unittest

import httpx
from postgrest.exceptions import APIError

import test_errores_datos
from services.errores_datos import es_error_conexion
from ui.componentes_inicio import circulo_habito


class ConexionTest(unittest.TestCase):
    def test_reconoce_errores_de_red(self):
        solicitud = httpx.Request("GET", "https://example.invalid")
        self.assertTrue(es_error_conexion(httpx.ConnectError("x", request=solicitud)))
        self.assertTrue(es_error_conexion(ConnectionError()))
        self.assertTrue(es_error_conexion(APIError({"code": "PGRST000", "message": "m"})))
        respuesta = httpx.Response(503, request=solicitud)
        self.assertTrue(es_error_conexion(httpx.HTTPStatusError("x", request=solicitud, response=respuesta)))
        self.assertFalse(es_error_conexion(APIError({"code": "42501", "message": "m"})))
        self.assertFalse(es_error_conexion(ValueError("x")))

    def test_limite_de_la_base_se_explica(self):
        from services.errores_datos import mensaje_error_datos
        error = APIError({"code": "P0001", "message": "limite_prioridades", "hint": "x"})
        self.assertIn("3 prioridades", mensaje_error_datos(error, "otro"))
        self.assertEqual(mensaje_error_datos(APIError({"code": "P0001", "message": "otra cosa"}), "otro"), "otro")

    def test_pantalla_sin_conexion_con_reintentar(self):
        caso = test_errores_datos.InterfazTest(methodName="runTest")
        caso.setUp()
        self.addCleanup(caso.doCleanups)
        caso.repo.consultar_victorias.side_effect = httpx.ConnectError("detalle privado")
        caso.boton("Actualizar pantalla").on_click(None)
        self.assertIn("Sin conexión", caso.textos())
        self.assertIn("Comprueba tu conexión", caso.textos())
        self.assertNotIn("detalle privado", caso.textos())
        caso.repo.consultar_victorias.side_effect = None
        caso.repo.consultar_victorias.return_value = []
        caso.boton("Reintentar").on_click(None)
        self.assertNotIn("Sin conexión", caso.textos())
        self.assertIn("Tus 3 prioridades", caso.textos())

    def test_otro_error_tambien_permite_reintentar(self):
        caso = test_errores_datos.InterfazTest(methodName="runTest")
        caso.setUp()
        self.addCleanup(caso.doCleanups)
        caso.repo.consultar_victorias.side_effect = RuntimeError("detalle privado")
        caso.boton("Actualizar pantalla").on_click(None)
        self.assertIn("Algo no salió bien", caso.textos())
        self.assertIsNotNone(caso.boton("Reintentar"))

    def test_circulo_cambia_antes_de_guardar(self):
        vistos = []
        circulo = circulo_habito("h1", "Leer", False, lambda i, v: vistos.append((i, v, boton.selected)))
        boton = circulo.controls[0]
        boton.on_click(None)
        self.assertEqual(vistos, [("h1", True, True)])  # ya se veía marcado al guardar
        self.assertEqual(boton.style.bgcolor, "#52C992")


if __name__ == "__main__":
    unittest.main()
