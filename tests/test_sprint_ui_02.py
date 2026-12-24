from logica import fecha_hoy
import unittest
from datetime import date
from types import SimpleNamespace

import flet as ft
import test_errores_datos


class SprintUI02Test(unittest.TestCase):
    def setUp(self):
        self.caso = test_errores_datos.InterfazTest(methodName="runTest")
        self.caso.setUp()
        self.addCleanup(self.caso.doCleanups)

    def navegar(self, indice):
        self.caso.page.navigation_bar.on_change(SimpleNamespace(control=SimpleNamespace(selected_index=indice)))

    def test_borrador_habito_conservado_en_error_y_al_cancelar(self):
        self.navegar(2)
        self.caso.page.floating_action_button.on_click(None)
        campo = self.caso.buscar(ft.TextField, label="Nuevo hábito recurrente")
        campo.value = "Mi hábito"
        self.caso.buscar(ft.Checkbox, label="Lun").value = False
        self.caso.repo.crear_habito.side_effect = RuntimeError("error privado")
        self.caso.boton("Guardar hábito").on_click(None)
        # La ventana sigue abierta con lo escrito y un motivo sin detalles internos.
        self.assertEqual(len(self.caso.page.emergentes), 1)
        self.assertEqual(self.caso.buscar(ft.TextField, label="Nuevo hábito recurrente").value, "Mi hábito")
        self.assertFalse(self.caso.buscar(ft.Checkbox, label="Lun").value)
        self.assertNotIn("error privado", self.caso.textos())
        # Al cancelar y volver a abrir, se recupera lo escrito, también tras cambiar de pestaña.
        self.caso.boton("Cancelar").on_click(None)
        self.assertEqual(self.caso.page.emergentes, [])
        self.navegar(3)
        self.navegar(2)
        self.caso.page.floating_action_button.on_click(None)
        self.assertEqual(self.caso.buscar(ft.TextField, label="Nuevo hábito recurrente").value, "Mi hábito")
        self.assertFalse(self.caso.buscar(ft.Checkbox, label="Lun").value)
        # Al guardar bien, la ventana se cierra y el borrador se descarta.
        self.caso.repo.crear_habito.side_effect = None
        self.caso.repo.crear_habito.return_value = {"nombre": "Mi hábito"}
        self.caso.boton("Guardar hábito").on_click(None)
        self.assertEqual(self.caso.page.emergentes[-1].__class__, ft.SnackBar)
        self.caso.page.floating_action_button.on_click(None)
        self.assertEqual(self.caso.buscar(ft.TextField, label="Nuevo hábito recurrente").value, "")

    def test_semana_distingue_sin_datos_y_cero_real(self):
        # Semana ya no tiene pestaña: se abre desde Hábitos.
        self.navegar(2)
        self.caso.buscar(ft.TextButton, content="Ver Semana").on_click(None)
        self.assertIn("Sin datos", self.caso.textos())
        self.caso.repo.consultar_victorias.return_value = [{"id": "v1", "fecha": fecha_hoy().isoformat(), "titulo": "Tarea", "categoria": "Personal", "es_prioridad": False, "completada": False}]
        self.caso.boton("Actualizar pantalla").on_click(None)
        self.assertIn("0%", self.caso.textos())
        self.assertIn("0 de 1 realizadas", self.caso.textos())
        self.caso.repo.consultar_victorias.side_effect = RuntimeError("error privado")
        self.caso.boton("Actualizar pantalla").on_click(None)
        self.assertIn("No se pudieron cargar los datos.", self.caso.textos())
        self.assertNotIn("Sin datos", self.caso.textos())

    def test_areas_muestra_categoria_y_callback_de_victoria(self):
        self.caso.repo.consultar_victorias.return_value = [{"id": "v1", "fecha": fecha_hoy().isoformat(), "titulo": "Victoria", "categoria": "Personal", "es_prioridad": False, "completada": False}]
        self.navegar(3)
        self.assertIn("Personal · 0/1", self.caso.textos())
        self.caso.buscar(ft.Checkbox, tooltip="Cumplimiento de Victoria").on_change(SimpleNamespace(control=SimpleNamespace(value=True)))
        self.caso.repo.actualizar_estado_victoria.assert_called_once_with(usuario_id="usuario", victoria_id="v1", completada=True)


if __name__ == "__main__":
    unittest.main()
