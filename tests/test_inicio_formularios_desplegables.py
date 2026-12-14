import unittest
from types import SimpleNamespace

import flet as ft
import test_errores_datos


class FormulariosInicioTest(unittest.TestCase):
    def test_apertura_y_borrador_sobreviven_error_y_navegacion(self):
        caso = test_errores_datos.InterfazTest(methodName="runTest")
        caso.setUp()
        try:
            tile = caso.buscar(ft.ExpansionTile, title="Crear una victoria para hoy")
            tile.expanded = True
            tile.on_change(SimpleNamespace(control=tile))
            caso.buscar(ft.TextField, label="Resultado concreto").value = "Avance pendiente"
            caso.repo.crear_victoria.side_effect = RuntimeError("fallo ficticio")
            caso.boton("Añadir victoria").on_click(None)
            self.assertTrue(caso.buscar(ft.ExpansionTile, title="Crear una victoria para hoy").expanded)
            self.assertEqual(caso.buscar(ft.TextField, label="Resultado concreto").value, "Avance pendiente")
            caso.page.navigation_bar.on_change(SimpleNamespace(control=SimpleNamespace(selected_index=1)))
            caso.page.navigation_bar.on_change(SimpleNamespace(control=SimpleNamespace(selected_index=0)))
            self.assertTrue(caso.buscar(ft.ExpansionTile, title="Crear una victoria para hoy").expanded)
            self.assertEqual(caso.buscar(ft.TextField, label="Resultado concreto").value, "Avance pendiente")
        finally:
            caso.doCleanups()
