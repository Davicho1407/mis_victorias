from logica import fecha_hoy
import unittest
from datetime import date
from types import SimpleNamespace

import flet as ft
import test_errores_datos


class HabitosPremiumTest(unittest.TestCase):
    def setUp(self):
        self.caso = test_errores_datos.InterfazTest(methodName="runTest")
        self.caso.setUp()
        self.addCleanup(self.caso.doCleanups)

    def navegar(self):
        self.caso.page.navigation_bar.on_change(SimpleNamespace(control=SimpleNamespace(selected_index=2)))

    def test_sin_habitos_y_error_no_se_confunden(self):
        self.navegar()
        self.assertIn("Sin hábitos programados hoy", self.caso.textos())
        self.assertIn("Todavía no hay hábitos", self.caso.textos())
        self.caso.repo.consultar_marcas.side_effect = RuntimeError("detalle privado")
        self.caso.boton("Actualizar pantalla").on_click(None)
        self.assertIn("No se pudieron cargar los datos", self.caso.textos())
        self.assertNotIn("Sin hábitos programados hoy", self.caso.textos())
        self.assertNotIn("detalle privado", self.caso.textos())

    def test_progreso_marcado_y_pausa(self):
        dia = fecha_hoy().isoweekday()
        self.caso.repo.consultar_habitos.return_value = [
            {"id": "a", "nombre": "Uno", "categoria": "Personal", "dias_semana": [dia], "activo": True},
            {"id": "b", "nombre": "Dos", "categoria": "Personal", "dias_semana": [dia], "activo": True},
            {"id": "c", "nombre": "Pausado", "categoria": "Personal", "dias_semana": [dia], "activo": False},
        ]
        self.caso.repo.consultar_marcas.return_value = {("a", fecha_hoy().isoformat())}
        self.navegar()
        self.assertIn("1 de 2 hábitos completados", self.caso.textos())
        self.assertIn("50%", self.caso.textos())
        self.assertIn("Pausado", self.caso.textos())
        self.caso.buscar(ft.Checkbox, tooltip="Cumplimiento de Dos").on_change(SimpleNamespace(control=SimpleNamespace(value=True)))
        self.assertEqual(self.caso.repo.guardar_marca_habito.call_args.kwargs["habito_id"], "b")
        self.assertIsNotNone(self.caso.boton("Reactivar"))
        self.caso.buscar(ft.TextButton, content="Ver Semana").on_click(None)
        # Semana ya no tiene pestaña: se abre desde Hábitos y la barra sigue en Hábitos.
        self.assertEqual(self.caso.page.navigation_bar.selected_index, 2)
        self.assertIn("Día a día", self.caso.textos())
