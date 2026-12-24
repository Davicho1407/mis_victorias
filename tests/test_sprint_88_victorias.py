import unittest
from types import SimpleNamespace
from unittest.mock import Mock

import flet as ft
import test_errores_datos
from ui.victorias_premium import fila_victoria


class VictoriasPremiumTest(unittest.TestCase):
    def test_vacia_no_inventa_prioridades_y_accede_inicio(self):
        caso = test_errores_datos.InterfazTest(methodName="runTest")
        caso.setUp()
        try:
            caso.page.navigation_bar.on_change(SimpleNamespace(control=SimpleNamespace(selected_index=3)))
            self.assertIn("Todavía no hay prioridades para hoy", caso.textos())
            self.assertIn("0/0", caso.textos())
            caso.page.floating_action_button.on_click(None)  # abre la ventana sin salir de Victorias
            self.assertTrue(any(isinstance(d, ft.AlertDialog) for d in caso.page.emergentes))
            self.assertEqual(caso.page.navigation_bar.selected_index, 3)
        finally:
            caso.doCleanups()

    def test_varias_prioridades_y_error_seguro(self):
        caso = test_errores_datos.InterfazTest(methodName="runTest")
        caso.setUp()
        try:
            caso.repo.consultar_victorias.return_value = [
                {"id": str(i), "titulo": f"Victoria {i}", "categoria": "Personal", "es_prioridad": i < 3, "completada": i == 0}
                for i in range(4)]
            caso.page.navigation_bar.on_change(SimpleNamespace(control=SimpleNamespace(selected_index=3)))
            self.assertIn("1/3 prioridades completadas", caso.textos())
            self.assertIn("Personal · 1/4", caso.textos())
            caso.repo.consultar_victorias.side_effect = RuntimeError("detalle privado")
            caso.boton("Actualizar pantalla").on_click(None)
            self.assertIn("No se pudieron cargar los datos", caso.textos())
            self.assertNotIn("detalle privado", caso.textos())
        finally:
            caso.doCleanups()

    def test_acciones_de_adicional_referencian_id(self):
        estado, prioridad, editar = Mock(), Mock(), Mock()
        tarjeta = fila_victoria("v1", "Resultado", "Personal", False, False, estado, prioridad, editar)
        tarjeta.content.controls[0].on_change(SimpleNamespace(control=SimpleNamespace(value=True)))
        tarjeta.content.controls[2].items[0].on_click(None)
        tarjeta.content.controls[2].items[1].on_click(None)
        estado.assert_called_once_with("v1", True)
        prioridad.assert_called_once_with("v1", True)
        editar.assert_called_once_with("v1", "Resultado")

    def test_prioridad_conserva_acciones_y_titulo_largo(self):
        estado, prioridad, editar = Mock(), Mock(), Mock()
        titulo = "Una victoria con un título suficientemente largo para ocupar varias líneas en un móvil"
        tarjeta = fila_victoria("p1", titulo, "Estudio", True, True, estado, prioridad, editar, numero=1)
        tarjeta.content.controls[1].on_change(SimpleNamespace(control=SimpleNamespace(value=False)))
        menu = tarjeta.content.controls[-1]
        menu.items[0].on_click(None)
        menu.items[1].on_click(None)
        estado.assert_called_once_with("p1", False)
        prioridad.assert_called_once_with("p1", False)
        editar.assert_called_once_with("p1", titulo)
        self.assertIsNone(tarjeta.height)
        self.assertTrue(tarjeta.content.controls[2].expand)
