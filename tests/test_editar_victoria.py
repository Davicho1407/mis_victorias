import copy
import unittest
from types import SimpleNamespace
from unittest.mock import Mock

import flet as ft

import test_errores_datos
from services.errores_datos import ErrorValidacionDatos, RegistroNoEncontradoOperacion
from services.repositorio import Repositorio


class Cliente:
    def __init__(self, filas):
        self.filas = copy.deepcopy(filas)
        self.filtros = {}
        self.datos = None
        self.respuesta = None

    def table(self, tabla):
        assert tabla == "victorias"
        return self

    def update(self, datos):
        self.datos = datos
        return self

    def eq(self, campo, valor):
        self.filtros[campo] = valor
        return self

    def execute(self):
        if self.respuesta is not None:
            return SimpleNamespace(data=self.respuesta)
        filas = [f for f in self.filas if all(f.get(k) == v for k, v in self.filtros.items())]
        for fila in filas:
            fila.update(self.datos)
        return SimpleNamespace(data=filas)


class EditarRepositorioTest(unittest.TestCase):
    def setUp(self):
        self.original = {"id": "v1", "user_id": "u1", "titulo": "Antes", "fecha": "2026-01-01", "categoria": "Personal", "es_prioridad": True, "completada": True, "notas": "nota", "created_at": "fecha"}
        self.cliente = Cliente([self.original])
        self.repo = Repositorio(self.cliente)

    def test_actualiza_solo_titulo_y_filtra_propietario(self):
        self.repo.actualizar_titulo_victoria("u1", "v1", "  Después  ")
        esperado = dict(self.original, titulo="Después")
        self.assertEqual(self.cliente.filas, [esperado])
        self.assertEqual(self.cliente.datos, {"titulo": "Después"})
        self.assertEqual(self.cliente.filtros, {"id": "v1", "user_id": "u1"})

    def test_valida_antes_de_escribir(self):
        for titulo in ("  ", "x" * 161):
            with self.subTest(titulo=titulo), self.assertRaises(ErrorValidacionDatos):
                self.repo.actualizar_titulo_victoria("u1", "v1", titulo)
        self.assertIsNone(self.cliente.datos)

    def test_inexistente_ajeno_y_respuesta_no_verificable(self):
        for usuario, identificador in (("u2", "v1"), ("u1", "no-existe")):
            with self.subTest(usuario=usuario), self.assertRaises(RegistroNoEncontradoOperacion):
                self.repo.actualizar_titulo_victoria(usuario, identificador, "Nuevo")
        self.assertEqual(self.cliente.filas, [self.original])
        self.cliente.respuesta = [{"id": "otro", "titulo": "Nuevo"}]
        with self.assertRaises(RuntimeError):
            self.repo.actualizar_titulo_victoria("u1", "v1", "Nuevo")


class EditarInterfazTest(unittest.TestCase):
    def test_dialogo_error_cancelar_y_guardar_en_hoy_y_areas(self):
        caso = test_errores_datos.InterfazTest(methodName="runTest")
        caso.setUp()
        self.addCleanup(caso.doCleanups)
        caso.page.show_dialog = Mock()
        caso.page.pop_dialog = Mock()
        caso.repo.consultar_victorias.return_value = [{"id": "v1", "titulo": "Antes", "categoria": "Personal", "es_prioridad": False, "completada": False}]
        caso.boton("Actualizar pantalla").on_click(None)
        caso.boton("Editar").on_click(None)
        dialogo = caso.page.show_dialog.call_args.args[0]
        campo, mensaje = dialogo.content.controls
        self.assertTrue(dialogo.scrollable)
        self.assertEqual(campo.scroll_padding, 80)
        campo.value = "Borrador"
        caso.repo.actualizar_titulo_victoria.side_effect = RuntimeError("detalle privado")
        dialogo.actions[1].on_click(None)
        self.assertEqual(campo.value, "Borrador")
        self.assertNotIn("detalle privado", mensaje.value)
        caso.page.pop_dialog.assert_not_called()
        dialogo.actions[0].on_click(None)
        caso.page.pop_dialog.assert_called_once()
        caso.repo.actualizar_titulo_victoria.side_effect = None
        caso.page.navigation_bar.on_change(SimpleNamespace(control=SimpleNamespace(selected_index=3)))
        caso.buscar(ft.PopupMenuButton, tooltip="Opciones de Antes").items[1].on_click(None)
        dialogo = caso.page.show_dialog.call_args.args[0]
        dialogo.content.controls[0].value = "Nuevo"
        dialogo.actions[1].on_click(None)
        self.assertEqual(caso.repo.actualizar_titulo_victoria.call_args.args, ("usuario", "v1", "Nuevo"))
        aviso = caso.page.show_dialog.call_args.args[0]  # el aviso ahora es emergente
        self.assertIsInstance(aviso, ft.SnackBar)
        self.assertIn("Título de la victoria actualizado correctamente.",
                      " ".join(str(c.value) for c in test_errores_datos.recorrer(aviso) if isinstance(c, ft.Text)))


if __name__ == "__main__":
    unittest.main()
