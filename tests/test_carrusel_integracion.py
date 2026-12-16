import tempfile
import unittest
import asyncio
from types import SimpleNamespace
from unittest.mock import Mock, patch
import flet as ft
from ui.carrusel_frases import CarruselFrases
from ui.catalogo_frases import CatalogoFrases, IMAGEN_INICIAL


class Pagina:
    def __init__(self):
        self.dialogos = []
    def show_dialog(self, dialogo):
        self.dialogos.append(dialogo)
    def pop_dialog(self):
        self.dialogos.pop()
    def update(self):
        pass


class CarruselIntegracionTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.page = Pagina()
        self.render = Mock()
        self.c = CarruselFrases(self.page, "usuario", self.render, self.tmp.name)

    def test_pageview_y_cambio_de_pagina(self):
        carrusel = self.c.construir()
        paginas = carrusel.controls[0]
        self.assertIsInstance(paginas, ft.PageView)
        self.assertEqual(paginas.height, 190)
        paginas.on_change(SimpleNamespace(data="2"))
        self.assertEqual(self.c.indice, 2)
        self.assertEqual(self.c.construir().controls[0].selected_index, 2)

    def test_crear_editar_eliminar_y_persistencia(self):
        self.c.administrar()
        self.c.formulario(None)
        formulario = self.page.dialogos[-1]
        formulario.content.controls[1].value = "Frase propia"
        formulario.actions[1].on_click(None)
        self.assertEqual(self.c.frases[-1]["titulo"], "Frase propia")
        self.assertEqual(CatalogoFrases(self.tmp.name, "usuario").cargar()[-1]["titulo"], "Frase propia")
        self.c.administrar()
        self.c.formulario(0)
        self.page.dialogos[-1].content.controls[1].value = "Editada"
        self.page.dialogos[-1].actions[1].on_click(None)
        self.assertEqual(self.c.frases[0]["titulo"], "Editada")
        self.c.administrar()
        lista = self.page.dialogos[-1].content.controls[1]
        lista.controls[0].controls[-1].items[1].on_click(None)
        self.assertEqual(len(self.c.frases), 5)
        self.page.dialogos[-1].actions[1].on_click(None)
        self.assertEqual(len(self.c.frases), 4)

    def test_orden_error_y_fallback(self):
        self.c.administrar()
        lista = self.page.dialogos[-1].content.controls[1]
        titulo = self.c.frases[1]["secundario"]
        lista.controls[1].controls[1].on_click(None)
        self.assertEqual(self.c.frases[0]["secundario"], titulo)
        self.assertEqual(self.c.imagen({"imagen": "0" * 32 + ".png"}), IMAGEN_INICIAL)
        antes = list(self.c.frases)
        with patch.object(self.c.catalogo, "guardar", side_effect=OSError):
            lista.controls[0].controls[2].on_click(None)
        self.assertEqual(self.c.frases, antes)
        self.assertIn("No se pudo", self.page.dialogos[-1].content.controls[0].value)

    def test_aislamiento_usuario_y_una_frase(self):
        self.c.guardar(self.c.frases[:1])
        carrusel = self.c.construir()
        self.assertEqual(len(carrusel.controls[1].controls[0].content.controls), 0)
        self.assertEqual(len(CarruselFrases(self.page, "otro", self.render, self.tmp.name).frases), 4)

    def test_selector_bytes_guardado_y_cancelacion(self):
        async def escoger(**kwargs):
            return [SimpleNamespace(size=12, bytes=b"\x89PNG\r\n\x1a\n1234", path=None)]
        self.c.picker.pick_files = escoger
        self.c.administrar()
        self.c.formulario(None)
        formulario = self.page.dialogos[-1]
        formulario.content.controls[1].value = "Con imagen"
        asyncio.run(formulario.content.controls[4].on_click(None))
        formulario.actions[1].on_click(None)
        item = self.c.frases[-1]
        self.assertNotEqual(item["imagen"], IMAGEN_INICIAL)
        self.assertTrue(self.c.imagen(item).startswith(b"\x89PNG"))
        self.c.administrar()
        self.c.formulario(len(self.c.frases)-1)
        formulario = self.page.dialogos[-1]
        async def cancelar(**kwargs):
            return []
        self.c.picker.pick_files = cancelar
        asyncio.run(formulario.content.controls[4].on_click(None))
        formulario.actions[1].on_click(None)
        self.assertEqual(self.c.frases[-1]["imagen"], item["imagen"])
