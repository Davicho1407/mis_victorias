import unittest
from types import SimpleNamespace

import flet as ft
import test_errores_datos


class SprintUITest(unittest.TestCase):
    def test_navegacion_y_borrador_de_cierre(self):
        caso = test_errores_datos.InterfazTest(methodName="runTest")
        caso.setUp()
        self.addCleanup(caso.doCleanups)
        logros = caso.buscar(ft.TextField, label="¿Qué conseguí hoy?")
        paso = caso.buscar(ft.TextField, label="¿Qué voy a mejorar mañana?")
        logros.value, paso.value = "Mi avance", "Mi siguiente paso"
        for destino in (1, 2, 3, 4, 0):
            caso.page.navigation_bar.on_change(SimpleNamespace(control=SimpleNamespace(selected_index=destino)))
            self.assertEqual(caso.page.navigation_bar.selected_index, destino)
        self.assertEqual(caso.buscar(ft.TextField, label="¿Qué conseguí hoy?").value, "Mi avance")
        self.assertEqual(caso.buscar(ft.TextField, label="¿Qué voy a mejorar mañana?").value, "Mi siguiente paso")
        caso.boton("Actualizar pantalla").on_click(None)
        self.assertEqual(caso.buscar(ft.TextField, label="¿Qué conseguí hoy?").value, "Mi avance")

    def test_borrador_se_limpia_tras_guardar(self):
        caso = test_errores_datos.InterfazTest(methodName="runTest")
        caso.setUp()
        self.addCleanup(caso.doCleanups)
        caso.buscar(ft.TextField, label="¿Qué conseguí hoy?").value = "Guardado"
        caso.repo.consultar_cierre.return_value = {"logros": "Guardado", "siguiente_paso": ""}
        caso.boton("Guardar reflexión").on_click(None)
        caso.repo.consultar_cierre.return_value = {"logros": "Actualizado", "siguiente_paso": ""}
        caso.boton("Actualizar pantalla").on_click(None)
        self.assertEqual(caso.buscar(ft.TextField, label="¿Qué conseguí hoy?").value, "Actualizado")


if __name__ == "__main__":
    unittest.main()
