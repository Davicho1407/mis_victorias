"""CRUD completo: editar y eliminar en Aprender, Hábitos y Victorias."""
import unittest
from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import Mock

import flet as ft

import test_errores_datos
from services.errores_datos import ErrorValidacionDatos, RegistroNoEncontradoOperacion
from services.repositorio import Repositorio
from test_aprendizaje_fase_2 import Entorno


class RepositorioAprendizajeCrudTest(Entorno):
    def test_editar_y_eliminar_ruta(self):
        fase = self.repo.crear_fase("u", "Python")
        semana = self.repo.crear_semana("u", fase["id"], 1, "Sintaxis")
        tema = self.repo.crear_tema("u", semana["id"], "Listas")
        self.assertEqual(self.repo.editar_fase("u", fase["id"], " Python 3 ", "Base")["nombre"], "Python 3")
        self.assertEqual(self.repo.editar_semana("u", semana["id"], "Bucles")["objetivo"], "Bucles")
        self.assertEqual(self.repo.editar_tema("u", tema["id"], "Tuplas")["titulo"], "Tuplas")
        with self.assertRaises(ErrorValidacionDatos):
            self.repo.editar_tema("u", tema["id"], "  ")
        with self.assertRaises(RegistroNoEncontradoOperacion):
            self.repo.eliminar_tema("otro", tema["id"])  # nunca borra datos ajenos
        self.repo.eliminar_tema("u", tema["id"])
        self.repo.eliminar_semana("u", semana["id"])
        self.repo.eliminar_fase("u", fase["id"])
        for tabla in ("aprendizaje_fases", "aprendizaje_semanas", "aprendizaje_temas"):
            self.assertEqual(self.db.filas[tabla], [])

    def test_sesiones_solo_se_editan_o_borran_terminadas(self):
        abierta = self.repo.iniciar_sesion("u", ahora=self.ahora)
        with self.assertRaises(RegistroNoEncontradoOperacion):
            self.repo.eliminar_sesion("u", abierta["id"])
        with self.assertRaises(RegistroNoEncontradoOperacion):
            self.repo.editar_sesion("u", abierta["id"], "nota")
        self.repo.terminar_sesion("u", abierta, ahora=self.ahora + timedelta(minutes=10))
        self.assertEqual(self.repo.editar_sesion("u", abierta["id"], "Repasé")["nota"], "Repasé")
        self.repo.eliminar_sesion("u", abierta["id"])
        self.assertEqual(self.db.filas["sesiones_estudio"], [])


class RutaCrudTest(Entorno):
    def test_editar_fase_semana_y_tema(self):
        self.crear_ruta()
        self.pulsar(ft.TextButton, "Editar fase")
        dialogo = self.page.dialogos[-1]
        self.assertEqual(dialogo.title.value, "Editar fase")
        self.assertEqual(self.buscar(ft.TextField, dialogo, label="Nombre de la fase").value, "Fundamentos de Python")
        self.guardar_dialogo(**{"Nombre de la fase": "Python avanzado"})
        self.assertEqual(self.avisos[-1], ("Fase actualizada.", False))
        self.assertEqual(self.buscar(ft.ExpansionTile).title, "Python avanzado")
        self.assertEqual(len(self.db.filas["aprendizaje_fases"]), 1)  # editó, no creó otra

        self.buscar(ft.PopupMenuItem, content="Editar objetivo").on_click(None)
        self.guardar_dialogo(**{"Objetivo de la semana (opcional)": "Funciones"})
        self.assertIn("Semana 1 · Funciones", self.textos())

        self.buscar(ft.PopupMenuItem, content="Editar título").on_click(None)
        self.guardar_dialogo(Tema="Diccionarios")
        self.assertIn("Diccionarios", self.textos())
        self.assertNotIn("Listas", self.textos())

    def test_eliminar_pide_confirmacion_y_explica_que_se_conserva(self):
        self.crear_ruta()
        self.buscar(ft.PopupMenuItem, content="Eliminar tema").on_click(None)
        confirmacion = self.page.dialogos[-1]
        self.assertIn("se conservan, sin tema asignado", confirmacion.content.value)
        self.buscar(ft.TextButton, confirmacion, content="Cancelar").on_click(None)
        self.assertEqual(len(self.db.filas["aprendizaje_temas"]), 1)  # cancelar no borra

        self.pulsar(ft.TextButton, "Eliminar fase")
        confirmacion = self.page.dialogos[-1]
        self.assertIn("1 semana y 1 tema", confirmacion.content.value)
        self.buscar(ft.Button, confirmacion, content="Eliminar").on_click(None)
        self.assertEqual(self.db.filas["aprendizaje_fases"], [])
        self.assertEqual(self.avisos[-1], ("Fase eliminada.", False))
        self.assertIn("Aún no tienes una ruta", self.textos())


class SesionCrudTest(Entorno):
    def terminar_una(self):
        self.ir("sesion")
        self.pulsar(ft.Button, "Empezar a estudiar")
        self.ahora += timedelta(minutes=20)
        self.pulsar(ft.Button, "Terminar y guardar")

    def test_editar_nota_y_eliminar_sesion(self):
        self.terminar_una()
        self.buscar(ft.PopupMenuItem, content="Editar").on_click(None)
        self.guardar_dialogo(**{"Nota (opcional)": "Practiqué clases"})
        self.assertIn("Practiqué clases", self.textos())
        self.buscar(ft.PopupMenuItem, content="Eliminar").on_click(None)
        confirmacion = self.page.dialogos[-1]
        self.assertIn("20 min", confirmacion.content.value)
        self.buscar(ft.Button, confirmacion, content="Eliminar").on_click(None)
        self.assertEqual(self.db.filas["sesiones_estudio"], [])
        self.assertIn("Todavía no has registrado sesiones hoy.", self.textos())


class RepositorioAppCrudTest(unittest.TestCase):
    def setUp(self):
        self.db = Mock()
        self.repo = Repositorio(self.db)
        self.tabla = self.db.table.return_value

    def respuesta(self, data):
        for metodo in ("update", "delete", "eq", "select"):
            getattr(self.tabla, metodo).return_value = self.tabla
        self.tabla.execute.return_value = SimpleNamespace(data=data)

    def test_editar_habito_valida_y_verifica(self):
        with self.assertRaises(ErrorValidacionDatos):
            self.repo.editar_habito("u", "h", "  ", "Personal", [1])
        with self.assertRaises(ErrorValidacionDatos):
            self.repo.editar_habito("u", "h", "Leer", "Personal", [])
        self.db.table.assert_not_called()
        self.respuesta([{"id": "h", "nombre": "Leer", "dias_semana": [1, 3]}])
        self.assertEqual(self.repo.editar_habito("u", "h", " Leer ", "Estudio", [3, 1, 1])["nombre"], "Leer")
        self.tabla.update.assert_called_once_with({"nombre": "Leer", "categoria": "Estudio", "dias_semana": [1, 3]})
        self.respuesta([])
        with self.assertRaises(RegistroNoEncontradoOperacion):
            self.repo.editar_habito("u", "h", "Leer", "Estudio", [1])

    def test_eliminar_exige_confirmacion_de_la_base(self):
        self.respuesta([{"id": "h"}])
        self.repo.eliminar_habito("u", "h")
        self.respuesta([{"id": "v"}])
        self.repo.eliminar_victoria("u", "v")
        self.tabla.eq.assert_any_call("user_id", "u")
        self.respuesta([])
        with self.assertRaises(RegistroNoEncontradoOperacion):
            self.repo.eliminar_victoria("u", "v")


class PantallasCrudTest(unittest.TestCase):
    def setUp(self):
        self.caso = test_errores_datos.InterfazTest(methodName="runTest")
        self.caso.setUp()
        self.addCleanup(self.caso.doCleanups)
        self.repo, self.page = self.caso.repo, self.caso.page

    def ir(self, indice):
        self.page.navigation_bar.on_change(SimpleNamespace(control=SimpleNamespace(selected_index=indice)))

    def menu(self, texto):
        self.caso.buscar(ft.PopupMenuItem, content=texto).on_click(None)

    def dialogo(self):
        return self.page.emergentes[-1]

    def confirmar(self):
        """Pulsa «Eliminar» dentro de la ventana de confirmación (no el del menú)."""
        next(b for b in self.dialogo().actions if getattr(b, "content", None) == "Eliminar").on_click(None)

    def test_editar_y_eliminar_habito(self):
        habito = {"id": "a", "nombre": "Leer", "categoria": "Personal", "dias_semana": [1, 2], "activo": True}
        self.repo.consultar_habitos.return_value = [habito]
        self.repo.editar_habito.return_value = {**habito, "nombre": "Leer 20 min"}
        self.ir(2)
        self.menu("Editar")
        self.assertEqual(self.dialogo().title.value, "Editar hábito")
        campo = self.caso.buscar(ft.TextField, label="Nombre del hábito")
        self.assertEqual(campo.value, "Leer")
        campo.value = "Leer 20 min"
        self.caso.boton("Guardar hábito").on_click(None)
        self.repo.editar_habito.assert_called_once_with("usuario", "a", "Leer 20 min", "Personal", [1, 2])
        self.repo.crear_habito.assert_not_called()
        self.assertIn("Hábito 'Leer 20 min' actualizado.", self.caso.textos())

        self.menu("Eliminar")
        self.assertIn("todo su historial", self.dialogo().content.value)
        self.confirmar()
        self.repo.eliminar_habito.assert_called_once_with("usuario", "a")

    def test_eliminar_victoria_desde_victorias_e_inicio(self):
        self.repo.consultar_victorias.return_value = [
            {"id": "v", "titulo": "Correr", "categoria": "Salud", "es_prioridad": True, "completada": False}]
        self.caso.boton("Actualizar pantalla").on_click(None)
        self.menu("Eliminar")  # menú de la prioridad en Inicio
        self.assertIn("¿Eliminar «Correr»?", self.dialogo().content.value)
        self.confirmar()
        self.repo.eliminar_victoria.assert_called_once_with("usuario", "v")
        self.ir(3)  # Victorias
        self.menu("Eliminar")
        self.confirmar()
        self.assertEqual(self.repo.eliminar_victoria.call_count, 2)


if __name__ == "__main__":
    unittest.main()
