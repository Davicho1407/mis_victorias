import unittest
from types import SimpleNamespace
from unittest.mock import patch

import flet as ft

import test_errores_datos
from logica import fecha_hoy
from ui.pantallas.contexto import Contexto


class ProgresoTest(unittest.TestCase):
    def setUp(self):
        self.ctx = Contexto(None, None, None, None, None)

    def test_celebra_solo_al_completar_y_una_vez_al_dia(self):
        self.ctx.registrar_progreso("habitos", 2, 2)          # al abrir ya estaba todo hecho
        self.assertIsNone(self.ctx.celebracion)
        self.ctx.registrar_progreso("habitos", 1, 2)
        self.ctx.registrar_progreso("habitos", 2, 2, racha=4)  # ahora sí se completó
        self.assertEqual(self.ctx.celebracion, ("habitos", 4))
        self.ctx.celebracion = None
        self.ctx.registrar_progreso("habitos", 1, 2)
        self.ctx.registrar_progreso("habitos", 2, 2)          # desmarcar y marcar: no se repite
        self.assertIsNone(self.ctx.celebracion)

    def test_sin_nada_programado_no_celebra_y_otro_dia_si(self):
        self.ctx.registrar_progreso("prioridades", 0, 0)
        self.ctx.registrar_progreso("prioridades", 0, 0)
        self.assertIsNone(self.ctx.celebracion)
        with patch.object(self.ctx, "hoy", return_value="2026-12-23"):
            self.ctx.registrar_progreso("prioridades", 2, 3)
            self.ctx.registrar_progreso("prioridades", 3, 3)
        self.ctx.celebracion = None
        with patch.object(self.ctx, "hoy", return_value="2026-12-24"):
            self.ctx.registrar_progreso("prioridades", 2, 3)
            self.ctx.registrar_progreso("prioridades", 3, 3)
        self.assertEqual(self.ctx.celebracion, ("prioridades", 0))


class CelebracionInterfazTest(unittest.TestCase):
    def test_marcar_el_ultimo_habito_muestra_el_festejo(self):
        caso = test_errores_datos.InterfazTest(methodName="runTest")
        caso.setUp()
        self.addCleanup(caso.doCleanups)
        hoy = fecha_hoy().isoformat()
        caso.repo.consultar_habitos.return_value = [
            {"id": "a", "nombre": "Leer", "categoria": "Personal", "dias_semana": [1, 2, 3, 4, 5, 6, 7], "activo": True}]
        caso.boton("Actualizar pantalla").on_click(None)
        caso.repo.consultar_marcas.return_value = {("a", hoy)}
        caso.habito("Leer").on_click(None)
        dialogo = caso.page.emergentes[-1]
        self.assertIsInstance(dialogo, ft.AlertDialog)
        self.assertIn("¡Todos tus hábitos de hoy!", caso.textos())
        self.assertIn("Racha: 🔥 1 día seguidos", caso.textos())
        caso.boton("¡Seguir así!").on_click(None)
        self.assertNotIn(dialogo, caso.page.emergentes)
        # Ir a Hábitos con todo hecho no vuelve a celebrar.
        caso.page.navigation_bar.on_change(SimpleNamespace(control=SimpleNamespace(selected_index=2)))
        self.assertFalse(any(isinstance(d, ft.AlertDialog) for d in caso.page.emergentes))


if __name__ == "__main__":
    unittest.main()
