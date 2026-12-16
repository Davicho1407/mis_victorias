"""Vista más ordenada: barra superior, avisos emergentes, Inicio y Agenda."""

import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import flet as ft

import main
import test_errores_datos


def navegar(caso, indice):
    caso.page.navigation_bar.on_change(SimpleNamespace(control=SimpleNamespace(selected_index=indice)))


class VistaOrdenadaTest(unittest.TestCase):
    def setUp(self):
        self.caso = test_errores_datos.InterfazTest(methodName="runTest")
        self.caso.setUp()
        self.addCleanup(self.caso.doCleanups)

    def test_barra_superior_con_titulo_actualizar_y_menu(self):
        caso = self.caso
        menu = caso.buscar(ft.PopupMenuButton, tooltip="Más opciones")
        self.assertEqual([i.content for i in menu.items], ["Ajustes", "Cerrar sesión"])
        self.assertIsInstance(caso.boton("Actualizar pantalla"), ft.IconButton)
        # Ya no hay botones sueltos al final de la pantalla.
        self.assertFalse(any(isinstance(c, ft.Button) and c.content in ("Actualizar pantalla", "Ajustes", "Cerrar sesión")
                             for c in caso.elementos()))
        for indice, titulo in ((1, "Agenda"), (3, "Victorias"), (4, "Aprender")):
            navegar(caso, indice)
            barra = caso.page.controls[0].content.controls[0]
            self.assertIn(titulo, [c.value for c in test_errores_datos.recorrer(barra) if isinstance(c, ft.Text)])

    def test_aviso_emergente_se_muestra_una_vez(self):
        caso = self.caso
        caso.repo.crear_victoria.return_value = {"titulo": "Nueva"}
        caso.nueva_victoria()
        caso.buscar(ft.TextField, label="Resultado concreto").value = "Nueva"
        caso.boton("Añadir victoria").on_click(None)
        self.assertEqual(len(caso.page.emergentes), 1)
        self.assertIsInstance(caso.page.emergentes[0], ft.SnackBar)
        self.assertIn("Victoria 'Nueva' guardada.", caso.textos())
        caso.boton("Actualizar pantalla").on_click(None)
        self.assertEqual(caso.page.emergentes, [])
        self.assertNotIn("guardada.", caso.textos())

    def test_inicio_prioridades_antes_que_habitos_y_adicionales_plegadas(self):
        textos = self.caso.textos()
        self.assertLess(textos.index("Cada pequeño avance cuenta."), textos.index("Tus 3 prioridades"))
        self.assertLess(textos.index("Tus 3 prioridades"), textos.index("Hábitos de hoy"))
        self.assertLess(textos.index("Hábitos de hoy"), textos.index("Tareas de hoy"))
        self.assertIsInstance(self.caso.page.floating_action_button, ft.FloatingActionButton)
        plegable = self.caso.buscar(ft.ExpansionTile, title="Victorias adicionales · 0/0")
        self.assertFalse(plegable.expanded)


class AgendaPestanasTest(unittest.TestCase):
    def test_grupos_vacios_ocultos_y_eventos_en_su_pestana(self):
        tareas, eventos = Mock(), Mock()
        tareas.consultar.return_value = ([], False)
        for metodo in (eventos.proximos, eventos.del_dia, eventos.en_curso):
            metodo.return_value = ([], False)
        with patch.object(main, "RepositorioTareas", return_value=tareas), \
                patch.object(main, "RepositorioEventos", return_value=eventos):
            caso = test_errores_datos.InterfazTest(methodName="runTest")
            caso.setUp()
            self.addCleanup(caso.doCleanups)
            navegar(caso, 1)
            textos = caso.textos()
            self.assertIn("No hay tareas pendientes para hoy.", textos)
            for oculto in ("Vencidas", "Próximas", "Sin fecha", "Completadas", "Eventos del día"):
                self.assertNotIn(oculto, textos)
            eventos.del_dia.reset_mock()
            caso.buscar(ft.Button, data="eventos").on_click(None)
            self.assertIn("Eventos del día", caso.textos())
            self.assertIn("No hay eventos hoy.", caso.textos())
            self.assertNotIn("Eventos en curso", caso.textos())
            eventos.del_dia.assert_called()


if __name__ == "__main__":
    unittest.main()
