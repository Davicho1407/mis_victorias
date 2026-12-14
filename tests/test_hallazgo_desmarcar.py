"""Regresión: no confirmar una eliminación si la marca permanece."""
from logica import fecha_hoy
import unittest
from datetime import date
from types import SimpleNamespace
from unittest.mock import Mock

import flet as ft

from services.repositorio import Repositorio
import test_errores_datos
from test_regresion_626 import ConsultaFalsa


class ConsultaSinCambios(ConsultaFalsa):
    def execute(self):
        self.llamadas.append(("execute", (), {}))
        if any(llamada[0] == "select" for llamada in self.llamadas):
            return SimpleNamespace(data=[{"habito_id": "id"}])
        return SimpleNamespace(data=[])


class DesmarcarSinCambioTest(unittest.TestCase):
    def test_no_confirmar_eliminacion_sin_cambio(self):
        caso = test_errores_datos.InterfazTest(methodName="runTest")
        caso.setUp()
        self.addCleanup(caso.doCleanups)

        # El servidor simulado deja la marca visible en la verificación posterior.
        consulta = ConsultaSinCambios()
        db = Mock()
        db.table.return_value = consulta
        caso.repo.guardar_marca_habito.side_effect = Repositorio(db).guardar_marca_habito
        caso.repo.consultar_habitos.return_value = [{
            "id": "id", "nombre": "Hábito", "categoria": "Personal",
            "dias_semana": [fecha_hoy().isoweekday()], "activo": True,
        }]
        caso.repo.consultar_marcas.return_value = {("id", fecha_hoy().isoformat())}

        caso.boton("Actualizar pantalla").on_click(None)
        caso.buscar(ft.Checkbox, label="Hábito").on_change(
            SimpleNamespace(control=SimpleNamespace(value=False))
        )
        self.assertTrue(any(op[0] == "delete" for op in consulta.llamadas))
        self.assertTrue(caso.buscar(ft.Checkbox, label="Hábito").value)
        self.assertNotIn("Marca del hábito eliminada.", caso.textos())
        self.assertIn("No se pudo actualizar el hábito.", caso.textos())


if __name__ == "__main__":
    unittest.main()
