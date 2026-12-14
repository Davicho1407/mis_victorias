import unittest
from types import SimpleNamespace

import flet as ft
from diagnostico_inicio_visual import vista, main


class ComparacionBarrasTest(unittest.TestCase):
    def test_variantes_aislan_cada_indicador_y_conservan_callbacks(self):
        for p, h in (("A", "A"), ("B", "A"), ("A", "B"), ("B", "B")):
            for completadas in (0, 1):
                with self.subTest(prioridades=p, habitos=h, completadas=completadas):
                    controles = vista(1, True, (), p, h, completadas, completadas)
                    prioridades, habitos = controles[1].content.controls, controles[2].content.controls
                    self.assertIsInstance(prioridades[2], ft.ProgressBar if p == "A" else ft.Container)
                    self.assertIsInstance(habitos[1], ft.ProgressBar if h == "A" else ft.Container)
                    if p == "B": self.assertEqual(prioridades[2].height, 6)
                    if h == "B": self.assertEqual(habitos[1].height, 6)
                    checkbox_victoria = prioridades[3].content.controls[1]
                    checkbox_habito = habitos[2].content.controls[0]
                    self.assertTrue(callable(checkbox_victoria.on_change))
                    self.assertTrue(callable(checkbox_habito.on_change))
                    checkbox_victoria.on_change(SimpleNamespace(control=SimpleNamespace(value=True)))
                    checkbox_habito.on_change(SimpleNamespace(control=SimpleNamespace(value=True)))

    def test_cero_prioridades_conserva_estado_vacio(self):
        for variante in ("A", "B"):
            controles = vista(0, False, (), variante, variante)
            self.assertIn("Selecciona hasta tres", controles[1].content.controls[-1].value)

    def test_selector_actualiza_solo_barra_elegida(self):
        page = SimpleNamespace(add=lambda control: setattr(page, "root", control), update=lambda: None)
        main(page, cantidad=1, habitos=True)
        interior = page.root.content.controls[0].content
        selector, contenido = interior.controls
        selector.controls[0].on_select(SimpleNamespace(control=SimpleNamespace(value="B")))
        self.assertIsInstance(contenido.controls[1].content.controls[2], ft.Container)
        self.assertIsInstance(contenido.controls[2].content.controls[1], ft.ProgressBar)
