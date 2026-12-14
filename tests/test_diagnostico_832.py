import unittest
from types import SimpleNamespace

import flet as ft
import diagnostico_inicio_visual as diagnostico
import test_errores_datos


class DiagnosticoVisualTest(unittest.TestCase):
    def test_prioridades_y_habitos_sin_altura_ni_expansion_impuesta(self):
        for cantidad in (0, 1, 3):
            for hay_habitos in (False, True):
                with self.subTest(cantidad=cantidad, habitos=hay_habitos):
                    secciones = diagnostico.vista(cantidad, hay_habitos, ())
                    prioridades = secciones[1]
                    self.assertIsNone(prioridades.height)
                    self.assertIsNone(prioridades.expand)
                    self.assertEqual(sum(isinstance(c, ft.Container) for c in prioridades.content.controls), cantidad)
                    self.assertEqual(sum(isinstance(c, ft.Container) for c in secciones[2].content.controls), 2 * int(hay_habitos))

    def test_raiz_aplicacion_utiliza_area_segura_y_mantiene_navegacion(self):
        caso = test_errores_datos.InterfazTest(methodName="runTest")
        caso.setUp()
        try:
            self.assertIsInstance(caso.page.controls[0], ft.SafeArea)
            self.assertTrue(caso.page.controls[0].avoid_intrusions_top)
            self.assertTrue(caso.page.controls[0].avoid_intrusions_bottom)
            caso.page.navigation_bar.on_change(SimpleNamespace(control=SimpleNamespace(selected_index=1)))
            self.assertIsInstance(caso.page.controls[0], ft.SafeArea)
            self.assertEqual(caso.page.navigation_bar.selected_index, 1)
        finally:
            caso.doCleanups()

    def test_aislamiento_sin_datos_y_con_omision(self):
        controles = diagnostico.vista(3, True, ["prioridades"])
        self.assertEqual(len(controles), 2)
        self.assertEqual(controles[1].content.controls[0].value, "Hábitos programados hoy")
