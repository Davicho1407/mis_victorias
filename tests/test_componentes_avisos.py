import unittest
from unittest.mock import Mock

import flet as ft

import test_errores_datos
from ui.componentes_avisos import crear_aviso
from ui.tema import Colores


class AvisosTest(unittest.TestCase):
    def test_tipos_texto_largo_y_seleccion(self):
        texto = "Mensaje largo " * 100
        for tipo, color in (("exito", Colores.EXITO), ("error", Colores.ERROR),
                            ("advertencia", Colores.ADVERTENCIA)):
            with self.subTest(tipo=tipo):
                aviso = crear_aviso(texto, tipo, selectable=True)
                self.assertIsInstance(aviso, ft.Text)
                self.assertEqual(aviso.value, texto)
                self.assertEqual(aviso.color, color)
                self.assertTrue(aviso.selectable)
        with self.assertRaises(ValueError):
            crear_aviso("mensaje", "desconocido")

    def test_limite_prioridades_se_muestra_una_vez_sin_escritura(self):
        caso = test_errores_datos.InterfazTest(methodName="runTest")
        caso.setUp()
        self.addCleanup(caso.doCleanups)
        caso.repo.consultar_victorias.return_value = [
            {"id": str(i), "titulo": f"Victoria {i}", "categoria": "Personal",
             "es_prioridad": True, "completada": False} for i in range(3)
        ]
        caso.boton("Actualizar pantalla").on_click(None)
        caso.nueva_victoria()
        caso.buscar(ft.TextField, label="Resultado concreto").value = "Una victoria"
        caso.buscar(ft.Checkbox, label="Es una de mis 3 prioridades").value = True
        caso.boton("Añadir victoria").on_click(None)
        mensaje = "Ya tienes 3 prioridades; agrégala como adicional."
        avisos = [c for c in caso.elementos() if isinstance(c, ft.Text) and c.value == mensaje]
        self.assertEqual(len(avisos), 1)
        self.assertEqual(avisos[0].color, Colores.ERROR)
        caso.repo.crear_victoria.assert_not_called()
        # El aviso es emergente: se muestra una vez y no reaparece al actualizar.
        caso.boton("Actualizar pantalla").on_click(None)
        self.assertEqual(sum(isinstance(c, ft.Text) and c.value == mensaje for c in caso.elementos()), 0)

    def test_error_seguro_no_se_muestra_como_exito(self):
        caso = test_errores_datos.InterfazTest(methodName="runTest")
        caso.setUp()
        self.addCleanup(caso.doCleanups)
        caso.repo.crear_victoria = Mock(side_effect=RuntimeError("detalle_privado"))
        caso.nueva_victoria()
        caso.buscar(ft.TextField, label="Resultado concreto").value = "Resultado"
        caso.boton("Añadir victoria").on_click(None)
        mensaje = "No se pudo guardar la victoria."
        avisos = [c for c in caso.elementos() if isinstance(c, ft.Text) and c.value == mensaje]
        self.assertEqual(len(avisos), 1)
        self.assertEqual(avisos[0].color, Colores.ERROR)
        self.assertNotIn("detalle_privado", caso.textos())
        self.assertNotIn("guardada.", caso.textos())


if __name__ == "__main__":
    unittest.main()
