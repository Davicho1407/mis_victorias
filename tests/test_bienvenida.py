import asyncio
import unittest.mock
import unittest

import flet as ft

import test_errores_datos
from services.bienvenida import Bienvenida
from test_atencion import Preferencias
from ui.pantallas.bienvenida import PASOS, mostrar_bienvenida


class BienvenidaTest(unittest.TestCase):
    def test_se_recuerda_por_usuario(self):
        prefs = Preferencias()
        b = Bienvenida(prefs)
        self.assertFalse(asyncio.run(b.vista("u1")))
        asyncio.run(b.marcar("u1"))
        self.assertTrue(asyncio.run(b.vista("u1")))
        self.assertFalse(asyncio.run(b.vista("u2")))
        self.assertNotIn("u1", " ".join(prefs.datos))  # la clave no guarda el id en claro

    def test_recorre_los_pasos_y_termina_con_la_accion(self):
        page = test_errores_datos.Pagina()
        elegido = []
        dialogo = mostrar_bienvenida(page, elegido.append)
        textos = lambda: " ".join(str(c.value) for c in test_errores_datos.recorrer(dialogo) if isinstance(c, ft.Text))
        self.assertIn(PASOS[0][2], textos())
        for _ in range(len(PASOS) - 1):
            test_errores_datos.accion(dialogo, "Siguiente").on_click(None)
        self.assertIn(PASOS[-1][2], textos())
        test_errores_datos.accion(dialogo, "Crear mi primer hábito").on_click(None)
        self.assertEqual(elegido, ["habito"])
        self.assertNotIn(dialogo, page.emergentes)

    def test_saltar(self):
        page = test_errores_datos.Pagina()
        elegido = []
        dialogo = mostrar_bienvenida(page, elegido.append)
        test_errores_datos.accion(dialogo, "Saltar").on_click(None)
        self.assertEqual(elegido, ["explorar"])


if __name__ == "__main__":
    unittest.main()


class BienvenidaAlEntrarTest(unittest.TestCase):
    def entrar_capturando(self, habitos):
        """Inicia sesión guardando las tareas de fondo para ejecutar la de bienvenida."""
        from unittest.mock import patch
        import main
        capturadas = []
        real = asyncio.create_task

        def capturar(corrutina, *a, **k):
            if getattr(corrutina, "__name__", "") == "comprobar_bienvenida":
                capturadas.append(corrutina)
                return real(asyncio.sleep(0))
            return real(corrutina, *a, **k)

        prefs = Preferencias()
        prefs.datos["presentacion.v1"] = "1"  # la presentación previa al acceso ya se vio
        with patch.object(main.ft, "SharedPreferences", return_value=prefs), \
             patch.object(main.asyncio, "create_task", side_effect=capturar):
            caso = test_errores_datos.InterfazTest(methodName="runTest")
            caso.setUp()
        self.addCleanup(caso.doCleanups)
        caso.repo.consultar_habitos.return_value = habitos
        for corrutina in capturadas:
            asyncio.run(corrutina)
        return caso, prefs

    def test_primera_vez_muestra_y_crear_habito_abre_la_ventana(self):
        caso, prefs = self.entrar_capturando([])
        dialogo = caso.page.emergentes[-1]
        for _ in range(len(PASOS) - 1):
            test_errores_datos.accion(dialogo, "Siguiente").on_click(None)
        with unittest.mock.patch("asyncio.create_task"):  # marcar como vista va en segundo plano
            test_errores_datos.accion(dialogo, "Crear mi primer hábito").on_click(None)
        self.assertEqual(caso.page.navigation_bar.selected_index, 2)
        self.assertIsNotNone(caso.buscar(ft.TextField, label="Nuevo hábito recurrente"))

    def test_con_habitos_no_se_muestra_y_queda_recordada(self):
        caso, prefs = self.entrar_capturando([{"id": "a", "nombre": "Leer", "categoria": "P",
                                               "dias_semana": [1], "activo": True}])
        self.assertFalse(any(isinstance(d, ft.AlertDialog) for d in caso.page.emergentes))
        self.assertIn("1", list(prefs.datos.values()))
