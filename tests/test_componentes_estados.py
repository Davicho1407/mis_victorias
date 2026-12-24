import unittest
from types import SimpleNamespace

import flet as ft

import test_errores_datos
from ui.componentes_estados import crear_estado_vacio
from ui.tema import Colores


class EstadosVisualesTest(unittest.TestCase):
    def test_texto_largo_y_parametros(self):
        texto = "Mensaje largo " * 100
        color = "#EDF2F5"
        estado = crear_estado_vacio(texto, color=color)
        self.assertIsInstance(estado, ft.Text)
        self.assertEqual(estado.value, texto)
        self.assertEqual(estado.color, color)
        self.assertEqual(texto, "Mensaje largo " * 100)
        self.assertEqual(crear_estado_vacio("Sin registros").color, Colores.TEXTO)

    def test_vacios_navegacion_controles_y_error_distintos(self):
        caso = test_errores_datos.InterfazTest(methodName="runTest")
        caso.setUp()
        self.addCleanup(caso.doCleanups)
        self.assertIn("Toca + para elegir hasta tres resultados importantes para hoy.", caso.textos())
        self.assertIn("Aún no agregaste victorias adicionales.", caso.textos())
        self.assertIn("Crea tus hábitos recurrentes en la pestaña Hábitos.", caso.textos())
        caso.nueva_victoria()
        campo = caso.buscar(ft.TextField, label="Resultado concreto")
        boton = caso.boton("Añadir victoria")
        controles_antes = caso.elementos()
        self.assertTrue(any(c is campo for c in controles_antes))
        self.assertTrue(any(c is boton for c in controles_antes))
        self.assertTrue(callable(boton.on_click))
        self.assertEqual([d.label for d in caso.page.navigation_bar.destinations], ["Inicio", "Agenda", "Hábitos", "Victorias", "Aprender"])
        caso.page.navigation_bar.on_change(SimpleNamespace(control=SimpleNamespace(selected_index=2)))
        self.assertIn("Todavía no hay hábitos. Toca + para crear el primero.", caso.textos())
        caso.page.floating_action_button.on_click(None)
        self.assertTrue(callable(caso.boton("Guardar hábito").on_click))
        caso.boton("Cancelar").on_click(None)
        caso.page.navigation_bar.on_change(SimpleNamespace(control=SimpleNamespace(selected_index=3)))
        self.assertIn("Toca + para crear tu primera victoria de hoy.", caso.textos())
        caso.repo.consultar_victorias.side_effect = RuntimeError("detalle privado")
        caso.boton("Actualizar pantalla").on_click(None)
        self.assertIn("No se pudieron cargar los datos.", caso.textos())
        self.assertNotIn("Toca + para crear tu primera victoria de hoy.", caso.textos())
        self.assertNotIn("detalle privado", caso.textos())
        self.assertEqual(caso.page.navigation_bar.selected_index, 3)


if __name__ == "__main__":
    unittest.main()
