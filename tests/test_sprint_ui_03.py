import unittest
from types import SimpleNamespace

import flet as ft
import test_errores_datos


class SprintUI03Test(unittest.TestCase):
    def setUp(self):
        self.caso = test_errores_datos.InterfazTest(methodName="runTest")
        self.caso.setUp()
        self.addCleanup(self.caso.doCleanups)

    def navegar(self, indice):
        self.caso.page.navigation_bar.on_change(SimpleNamespace(control=SimpleNamespace(selected_index=indice)))

    def test_borrador_victoria_sobrevive_error_y_navegacion(self):
        self.caso.buscar(ft.TextField, label="Resultado concreto").value = "Victoria pendiente"
        self.caso.buscar(ft.Dropdown, label="Área").value = "Estudio"
        self.caso.buscar(ft.Checkbox, label="Es una de mis 3 prioridades").value = True
        self.caso.repo.crear_victoria.side_effect = RuntimeError("detalle privado")
        self.caso.boton("Añadir victoria").on_click(None)
        self.assertNotIn("detalle privado", self.caso.textos())
        self.navegar(2)
        self.navegar(0)
        self.assertEqual(self.caso.buscar(ft.TextField, label="Resultado concreto").value, "Victoria pendiente")
        self.assertEqual(self.caso.buscar(ft.Dropdown, label="Área").value, "Estudio")
        self.assertTrue(self.caso.buscar(ft.Checkbox, label="Es una de mis 3 prioridades").value)

    def test_victoria_guardada_limpia_borrador(self):
        self.caso.buscar(ft.TextField, label="Resultado concreto").value = "Victoria"
        self.caso.repo.crear_victoria.return_value = {"titulo": "Victoria"}
        self.caso.boton("Añadir victoria").on_click(None)
        self.assertEqual(self.caso.buscar(ft.TextField, label="Resultado concreto").value, "")

    def test_cierre_de_sesion_descarta_borrador(self):
        self.caso.buscar(ft.TextField, label="Resultado concreto").value = "Texto privado"
        self.caso.cerrar()
        self.caso.buscar(ft.TextField, label="Correo electrónico").value = "a@example.invalid"
        self.caso.buscar(ft.TextField, label="Contraseña").value = "clave"
        self.caso.entrar()
        self.assertEqual(self.caso.buscar(ft.TextField, label="Resultado concreto").value, "")

    def test_campos_tienen_margen_de_desplazamiento(self):
        self.assertEqual(self.caso.buscar(ft.TextField, label="Resultado concreto").scroll_padding, 80)
        self.assertEqual(self.caso.buscar(ft.TextField, label="¿Qué conseguí hoy?").scroll_padding, 80)
        self.navegar(2)
        self.assertEqual(self.caso.buscar(ft.TextField, label="Nuevo hábito recurrente").scroll_padding, 80)


if __name__ == "__main__":
    unittest.main()
