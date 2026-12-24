import unittest
from datetime import date, datetime, timezone
from types import SimpleNamespace
from unittest.mock import Mock, patch

import flet as ft
import main
import test_errores_datos
from services.repositorio_eventos import convertir_instante
from ui.agenda import abrir_formulario, confirmar_eliminacion, tarjeta_tarea


class AgendaInterfazTest(unittest.TestCase):
    def setUp(self):
        self.page = test_errores_datos.Pagina()
        self.page.show_dialog = Mock()
        self.page.pop_dialog = Mock()
        self.repo = Mock()
        self.actualizar = Mock()

    def test_cancelacion_y_confirmacion_eliminacion(self):
        dato = {"id": "id", "titulo": "Tarea"}
        confirmar_eliminacion(self.page, "u", self.repo, "tarea", dato, self.actualizar)
        dialogo = self.page.show_dialog.call_args.args[0]
        dialogo.actions[0].on_click(None)
        self.repo.eliminar.assert_not_called()
        dialogo.actions[1].on_click(None)
        self.repo.eliminar.assert_called_once_with("u", "id")
        self.actualizar.assert_called_once_with("Registro eliminado correctamente.")

    def test_formulario_error_conserva_borrador(self):
        self.repo.crear.side_effect = RuntimeError("secreto privado")
        abrir_formulario(self.page, "u", self.repo, "tarea", self.actualizar)
        dialogo = self.page.show_dialog.call_args.args[0]
        titulo = dialogo.content.controls[0]
        titulo.value = "Texto conservado"
        dialogo.actions[1].on_click(None)
        self.assertEqual(titulo.value, "Texto conservado")
        self.assertNotIn("secreto privado", dialogo.content.controls[-1].value)
        self.page.pop_dialog.assert_not_called()
        self.actualizar.assert_not_called()

    def test_tarjeta_asocia_id(self):
        tarea = {"id": "a", "titulo": "T", "completada": False}
        tarjeta = tarjeta_tarea(self.page, "u", self.repo, tarea, self.actualizar)
        check = next(c for c in test_errores_datos.recorrer(tarjeta) if isinstance(c, ft.Checkbox))
        check.on_change(SimpleNamespace(control=SimpleNamespace(value=True)))
        self.repo.completar.assert_called_once_with("u", "a", True)

    def test_cambio_de_mes_y_zona(self):
        valor = convertir_instante("2026-12-01T00:15")
        self.assertEqual(valor, datetime(2026, 12, 1, 5, 15, tzinfo=timezone.utc))

    def test_inicio_y_agenda_consultan_usuario(self):
        tareas, eventos = Mock(), Mock()
        tareas.consultar.return_value = ([{"id": "t", "titulo": "Real", "completada": False, "prioridad": "normal"}], False)
        eventos.proximos.return_value = ([{"id": "e", "titulo": "Reunión", "inicio": "2026-12-01T15:00:00+00:00"}], False)
        eventos.del_dia.return_value = ([], False)
        eventos.en_curso.return_value = ([], False)
        with patch.object(main, "RepositorioTareas", return_value=tareas), patch.object(main, "RepositorioEventos", return_value=eventos):
            caso = test_errores_datos.InterfazTest(methodName="runTest")
            caso.setUp()
            try:
                self.assertIn("Real", caso.textos())
                self.assertIn("Reunión", caso.textos())
                caso.page.navigation_bar.on_change(SimpleNamespace(control=SimpleNamespace(selected_index=1)))
                self.assertIn("Pendientes de hoy", caso.textos())
                self.assertEqual(caso.page.floating_action_button.tooltip, "Nueva tarea")
                self.assertEqual(tareas.consultar.call_args.args[0], "usuario")
            finally:
                caso.doCleanups()


if __name__ == "__main__": unittest.main()
