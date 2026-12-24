import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import flet as ft
import main
import test_errores_datos
from ui.agenda import tarjeta_evento, tarjeta_tarea


class AgendaPremiumTest(unittest.TestCase):
    def test_resumen_paginado_y_error_no_aparentan_cero(self):
        tareas, eventos = Mock(), Mock()
        def consultar(usuario, **kwargs):
            if "fecha" in kwargs and kwargs.get("estado") is None:
                return ([{"id": "a"}], True)
            if "fecha" in kwargs:
                raise RuntimeError("detalle privado")
            return ([], False)
        tareas.consultar.side_effect = consultar
        eventos.proximos.return_value = ([], False)
        eventos.del_dia.return_value = ([], False)
        eventos.en_curso.return_value = ([], False)
        with patch.object(main, "RepositorioTareas", return_value=tareas), patch.object(main, "RepositorioEventos", return_value=eventos):
            caso = test_errores_datos.InterfazTest(methodName="runTest")
            caso.setUp()
            try:
                caso.page.navigation_bar.on_change(SimpleNamespace(control=SimpleNamespace(selected_index=1)))
                self.assertIn("Tareas de hoy", caso.textos())
                self.assertIn("1+", caso.textos())
                self.assertIn("Error", caso.textos())
                self.assertNotIn("detalle privado", caso.textos())
            finally:
                caso.doCleanups()

    def test_tarjetas_y_acciones_preservan_identidad(self):
        page, repo, actualizar = Mock(), Mock(), Mock()
        tarjeta = tarjeta_tarea(page, "u", repo, {"id": "t", "titulo": "Título", "completada": True}, actualizar)
        casilla = next(c for c in test_errores_datos.recorrer(tarjeta) if isinstance(c, ft.Checkbox))
        casilla.on_change(SimpleNamespace(control=SimpleNamespace(value=False)))
        repo.completar.assert_called_once_with("u", "t", False)
        evento = tarjeta_evento(page, "u", repo, {"id": "e", "titulo": "Encuentro", "inicio": "2026-12-01T15:00:00+00:00", "ubicacion": "Sala"}, actualizar)
        self.assertTrue(any(isinstance(c, ft.Text) and c.value == "Sala" for c in test_errores_datos.recorrer(evento)))
        test_errores_datos.accion(evento, "Eliminar").on_click(None)
        self.assertEqual(page.show_dialog.call_args.args[0].title.value, "Confirmar eliminación")
        repo.eliminar.assert_not_called()
