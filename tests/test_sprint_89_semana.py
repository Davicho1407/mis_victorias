import unittest
from datetime import date
import flet as ft
import test_errores_datos
from types import SimpleNamespace
from ui.semana_premium import barra_semanal


class SemanaPremiumTest(unittest.TestCase):
    def test_barras_tienen_altura_y_proporcion_acotadas(self):
        for hechas, total in ((0, 7), (3, 7), (7, 7), (0, 0), (5, 21), (21, 21)):
            with self.subTest(hechas=hechas, total=total):
                barra = barra_semanal(hechas, total, "#00ff00", "Prueba")
                self.assertEqual(barra.content.height, 6)
                self.assertIsNone(barra.content.expand)
                fila = barra.content.content
                self.assertEqual(fila.height, 6)
                self.assertIsNone(fila.expand)
                self.assertEqual(sum(c.expand for c in fila.controls), 1000)
                self.assertTrue(all(c.height == 6 and c.expand > 0 for c in fila.controls))
                self.assertEqual(barra.value, f"{hechas} de {total}")

    def test_siete_dias_y_ausencia_de_barras_material(self):
        caso = test_errores_datos.InterfazTest(methodName="runTest")
        caso.setUp()
        try:
            caso.page.navigation_bar.on_change(SimpleNamespace(control=SimpleNamespace(selected_index=2)))
            caso.buscar(ft.TextButton, content="Ver Semana").on_click(None)
            fechas = [c for c in caso.elementos() if isinstance(c, ft.Text) and isinstance(c.value, str)
                      and len(c.value) == 10 and c.value[2:3] == "/" and c.value[5:6] == "/"]
            self.assertEqual(len(fechas), 7)
            # La única ProgressBar permitida es la barra de carga general, oculta al terminar.
            self.assertFalse(any(isinstance(c, ft.ProgressBar) and c.visible for c in caso.elementos()))
            self.assertIn("Sin datos", caso.textos())
        finally:
            caso.doCleanups()
