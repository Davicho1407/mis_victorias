import unittest
from datetime import date
from types import SimpleNamespace
from unittest.mock import Mock, patch

import flet as ft
import main
import test_errores_datos
from ui.diseno_premium import cuadricula_metricas, dos_columnas, fecha_legible


class ReconstruccionTest(unittest.TestCase):
    def test_medidas_y_fecha(self):
        self.assertEqual(fecha_legible(date(2026, 11, 27)), "Viernes, 27 de noviembre")
        cuadricula = cuadricula_metricas([("Tareas", "0", ft.Icons.EVENT, "#FFFFFF")] * 4)
        self.assertEqual(cuadricula.controls[0].col, {"xs": 6, "md": 6})
        self.assertEqual(cuadricula.breakpoints["md"], 900)
        columnas = dos_columnas(ft.Text("A"), ft.Text("B"))
        self.assertEqual(columnas.controls[0].col, {"xs": 12, "md": 6})

    def test_resumen_y_acceso_agenda(self):
        tareas, eventos = Mock(), Mock()
        tareas.consultar.return_value = ([{"id": str(i), "titulo": f"Tarea {i}"} for i in range(4)], True)
        eventos.proximos.return_value = ([], False)
        eventos.del_dia.return_value = ([], False)
        eventos.en_curso.return_value = ([], False)
        with patch.object(main, "RepositorioTareas", return_value=tareas), patch.object(main, "RepositorioEventos", return_value=eventos):
            caso = test_errores_datos.InterfazTest(methodName="runTest")
            caso.setUp()
            try:
                self.assertIn("Tarea 0", caso.textos())  # Inicio muestra la siguiente tarea
                self.assertNotIn("Tarea 1", caso.textos())
                self.assertIn("4+", caso.textos())
                checks = [c for c in caso.elementos() if isinstance(c, ft.Checkbox) and c.label is None]
                checks[0].on_change(SimpleNamespace(control=SimpleNamespace(value=True)))
                tareas.completar.assert_called_with("usuario", "0", True)
                boton = caso.buscar(ft.TextButton, content="Ver Agenda")
                boton.on_click(None)
                self.assertEqual(caso.page.navigation_bar.selected_index, 1)
                self.assertIn("Pendientes de hoy", caso.textos())
            finally:
                caso.doCleanups()
