import unittest
from types import SimpleNamespace

import flet as ft
import test_errores_datos


class Fase81Test(unittest.TestCase):
    def test_inicio_agenda_y_victorias_con_navegacion_real(self):
        caso = test_errores_datos.InterfazTest(methodName="runTest")
        caso.setUp()
        self.addCleanup(caso.doCleanups)
        self.assertEqual([d.label for d in caso.page.navigation_bar.destinations],
                         ["Inicio", "Agenda", "Hábitos", "Victorias", "Aprender"])
        self.assertIn("Cada pequeño avance cuenta.", caso.textos())
        self.assertIn("Tus 3 prioridades", caso.textos())
        self.assertIn("Hábitos de hoy", caso.textos())
        self.assertIn("Próximo evento", caso.textos())
        self.assertTrue(callable(caso.boton("Guardar reflexión").on_click))
        caso.page.navigation_bar.on_change(SimpleNamespace(control=SimpleNamespace(selected_index=1)))
        self.assertIn("Pendientes de hoy", caso.textos())
        caso.buscar(ft.Button, data="eventos").on_click(None)  # pestaña Eventos de la Agenda
        self.assertIn("Eventos del día", caso.textos())
        self.assertNotIn("Vencidas", caso.textos())
        self.assertEqual(caso.page.floating_action_button.tooltip, "Nuevo evento")
        caso.buscar(ft.Button, data="tareas").on_click(None)
        self.assertEqual(caso.page.floating_action_button.tooltip, "Nueva tarea")
        caso.page.navigation_bar.on_change(SimpleNamespace(control=SimpleNamespace(selected_index=3)))
        self.assertIn("Victorias", caso.textos())
        self.assertIn("Toca + para crear tu primera victoria de hoy.", caso.textos())


if __name__ == "__main__":
    unittest.main()
