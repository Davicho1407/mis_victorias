"""Fase 3: Aprender conectado con Victorias, Hábitos y Semana."""
import unittest
from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import Mock, patch

import flet as ft

import main
import test_errores_datos
import logica
from logica import fecha_hoy
from logica_aprendizaje import merece_victoria, titulo_victoria_estudio
from test_aprendizaje_fase_2 import Entorno
from ui.aprendizaje import ControladorAprendizaje


class TituloVictoriaTest(unittest.TestCase):
    def test_titulos(self):
        self.assertEqual(titulo_victoria_estudio("Listas", 1500), "Estudié «Listas» · 25 min")
        self.assertEqual(titulo_victoria_estudio(None, 3900), "Sesión de estudio · 1 h 05 min")
        largo = titulo_victoria_estudio("x" * 300, 1500)
        self.assertEqual(len(largo), 160)
        self.assertTrue(largo.endswith("…» · 25 min"))

    def test_umbral(self):
        self.assertFalse(merece_victoria(299))
        self.assertTrue(merece_victoria(300))


class IntegracionSesionTest(Entorno):
    def setUp(self):
        super().setUp()
        self.app = Mock()
        hoy = self.ahora.astimezone(logica.ZONA).date()
        self.app.consultar_habitos.return_value = [
            {"id": "h1", "nombre": "Estudiar Python 25 minutos", "categoria": "Estudio",
             "dias_semana": [hoy.isoweekday()], "activo": True},
            {"id": "h2", "nombre": "Otro día", "categoria": "Personal",
             "dias_semana": [hoy.isoweekday() % 7 + 1], "activo": True},
        ]
        self.ctrl = ControladorAprendizaje(self.page, "u", self.repo, self.render,
                                           lambda texto, error=False: self.avisos.append((texto, error)),
                                           reloj=lambda: self.ahora, repo_app=self.app)
        self.render()
        self.crear_ruta()
        self.buscar(ft.PopupMenuItem, content="Estudiar ahora").on_click(None)

    def terminar(self, minutos, habito=None):
        if habito:
            self.buscar(ft.Dropdown, label="Al terminar, marcar el hábito").value = habito
        self.ahora += timedelta(minutes=minutos)
        self.pulsar(ft.Button, "Terminar y guardar")

    def test_victoria_completada_y_habito(self):
        selector = self.buscar(ft.Dropdown, label="Al terminar, marcar el hábito")
        self.assertEqual([o.key for o in selector.options], ["sin_habito", "h1"])  # solo los de hoy
        self.assertIn("se sumará una victoria en Estudio", self.textos())
        self.terminar(25, habito="h1")
        kwargs = self.app.crear_victoria.call_args.kwargs
        self.assertEqual(kwargs["titulo"], "Estudié «Listas» · 25 min")
        self.assertEqual((kwargs["categoria"], kwargs["completada"], kwargs["es_prioridad"]),
                         ("Estudio", True, False))
        self.assertEqual(kwargs["fecha"], self.ctrl.hoy().isoformat())
        self.app.guardar_marca_habito.assert_called_once_with(
            usuario_id="u", habito_id="h1", fecha=self.ctrl.hoy().isoformat(), completado=True)
        self.assertEqual(self.avisos[-1], ("Sesión guardada: 25 min de estudio (+25 XP). Nueva victoria en Estudio. "
                                           "Hábito «Estudiar Python 25 minutos» marcado.", False))
        # El hábito elegido se recuerda para la siguiente sesión.
        self.pulsar(ft.Button, "Empezar a estudiar")
        self.assertEqual(self.buscar(ft.Dropdown, label="Al terminar, marcar el hábito").value, "h1")

    def test_sesion_corta_no_crea_victoria(self):
        self.terminar(3)
        self.app.crear_victoria.assert_not_called()
        self.app.guardar_marca_habito.assert_not_called()
        self.assertEqual(self.avisos[-1], ("Sesión guardada: 3 min de estudio (+3 XP).", False))

    def test_fallo_de_victoria_no_pierde_la_sesion(self):
        self.app.crear_victoria.side_effect = RuntimeError("detalle privado")
        self.terminar(30)
        texto, error = self.avisos[-1]
        self.assertTrue(error)
        self.assertIn("Sesión guardada: 30 min", texto)
        self.assertIn("no se pudo crear la victoria", texto)
        self.assertNotIn("detalle privado", texto)
        self.assertIsNone(self.repo.sesion_abierta("u"))
        self.assertEqual(self.db.filas["sesiones_estudio"][0]["duracion_seg"], 1800)

    def test_sin_habitos_disponibles_la_sesion_sigue(self):
        self.app.consultar_habitos.side_effect = RuntimeError("sin red")
        self.render()
        self.assertNotIn("Al terminar, marcar el hábito",
                         [c.label for c in self.elementos() if isinstance(c, ft.Dropdown)])
        self.terminar(10)
        self.app.crear_victoria.assert_called_once()


class SemanaConEstudioTest(unittest.TestCase):
    def abrir_semana(self, repo_aprendizaje):
        with patch.object(main, "RepositorioAprendizaje", return_value=repo_aprendizaje):
            caso = test_errores_datos.InterfazTest(methodName="runTest")
            caso.setUp()
        self.addCleanup(caso.doCleanups)
        caso.page.navigation_bar.on_change(SimpleNamespace(control=SimpleNamespace(selected_index=2)))
        caso.buscar(ft.TextButton, content="Ver Semana").on_click(None)
        return caso

    def test_horas_por_dia_y_total(self):
        repo = Mock()
        inicio = f"{fecha_hoy().isoformat()}T17:00:00+00:00"  # 12:00 en Guayaquil
        repo.sesiones_entre.return_value = [
            {"inicio": inicio, "fin": "x", "duracion_seg": 3600},
            {"inicio": inicio, "fin": "x", "duracion_seg": 1800},
            {"inicio": inicio, "fin": None, "duracion_seg": None},
        ]
        caso = self.abrir_semana(repo)
        textos = caso.textos()
        self.assertIn("Estudio de la semana", textos)
        self.assertIn("1 h 30 min", textos)
        self.assertIn("2 sesiones", textos)
        self.assertEqual(textos.count("Estudio "), 1 + 7)  # título de la tarjeta + columna de cada día

    def test_sin_tablas_semana_sigue_funcionando(self):
        repo = Mock()
        repo.sesiones_entre.side_effect = RuntimeError("relation does not exist")
        caso = self.abrir_semana(repo)
        self.assertIn("Día a día", caso.textos())
        self.assertIn("No se pudieron consultar las sesiones", caso.textos())
        self.assertNotIn("relation does not exist", caso.textos())


if __name__ == "__main__":
    unittest.main()
