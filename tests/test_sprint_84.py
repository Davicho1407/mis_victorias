import unittest
from types import SimpleNamespace
from unittest.mock import Mock

import flet as ft
from ui.componentes_inicio import anillo_dia, barra_tramos, circulo_habito, fila_prioridad
from ui.diseno_premium import crear_hero, seccion_inicio, progreso_inicio
import test_errores_datos


class Diseno84Test(unittest.TestCase):
    def test_fila_prioridad_preserva_acciones_y_texto_largo(self):
        estado, quitar, editar = Mock(), Mock(), Mock()
        titulo = "Resultado importante " * 20
        fila = fila_prioridad(titulo, "Personal", False, estado, quitar, editar)
        casilla, texto, area, menu = fila.controls
        self.assertEqual(texto.value, titulo)
        self.assertTrue(texto.expand)
        self.assertEqual(area.content.value, "Personal")
        casilla.on_change(SimpleNamespace(control=SimpleNamespace(value=True)))
        menu.items[0].on_click(None)
        menu.items[1].on_click(None)
        estado.assert_called_once()
        quitar.assert_called_once()
        editar.assert_called_once()
        hecha = fila_prioridad("Hecha", "Estudio", True, estado, quitar, editar)
        self.assertEqual(hecha.controls[1].style.decoration, ft.TextDecoration.LINE_THROUGH)

    def test_hero_tiene_tratamiento_y_frase_proporcionada(self):
        hero = crear_hero("Frase de prueba")
        self.assertIsNotNone(hero.gradient)
        self.assertEqual(hero.image.src, "amanecer_andino.png")
        self.assertTrue(__import__("pathlib").Path("assets/amanecer_andino.png").is_file())
        self.assertEqual(hero.content.controls[-1].value, "Frase de prueba")

    def test_circulo_habito_alterna_y_seccion_conserva_controles(self):
        callback = Mock()
        circulo = circulo_habito("h1", "Nombre largo " * 20, False, callback)
        boton = circulo.controls[0]
        self.assertFalse(boton.selected)
        boton.on_click(None)
        callback.assert_called_once_with("h1", True)
        hecho = circulo_habito("h2", "Leer", True, callback).controls[0]
        self.assertTrue(hecho.selected)
        hecho.on_click(None)
        callback.assert_called_with("h2", False)
        contenedor = seccion_inicio("Hábitos", ft.Icons.REPEAT, "#52C992", [circulo])
        self.assertIs(contenedor.content.controls[1], circulo)

    def test_anillo_y_barra_de_tramos(self):
        anillo = anillo_dia(4, 7, 2)
        grafico = anillo.content.controls[0].content
        exterior, interior, centro = grafico.controls
        self.assertAlmostEqual(exterior.value, 4 / 7)
        self.assertAlmostEqual(interior.value, 2 / 3)
        self.assertEqual(centro.controls[0].value, "6/10")
        self.assertEqual(anillo_dia(0, 0, 0).content.controls[0].content.controls[0].value, 0)
        barra = barra_tramos(2, 3, "#D8B574")
        self.assertEqual([c.bgcolor for c in barra.controls], ["#D8B574", "#D8B574", "#202D3D"])

    def test_progreso_altura_y_proporcion(self):
        for valor, esperado in ((0, [1000]), (0.5, [500, 500]), (1, [1000])):
            barra = progreso_inicio(valor, "#52C992", "Progreso", f"{valor}")
            self.assertEqual(barra.content.height, 6)
            self.assertEqual([segmento.expand for segmento in barra.content.content.controls], esperado)
            self.assertEqual(barra.value, f"{valor}")
            self.assertEqual(barra.content.content.controls[0].bgcolor,
                             "#202D3D" if valor == 0 else "#52C992")

    def test_prioridades_inicio_conservan_id_en_marcado_y_retiro(self):
        caso = test_errores_datos.InterfazTest(methodName="runTest")
        caso.setUp()
        try:
            caso.repo.consultar_victorias.return_value = [
                {"id": "p1", "titulo": "Primera", "categoria": "Personal", "es_prioridad": True, "completada": False},
                {"id": "p2", "titulo": "Segunda", "categoria": "Personal", "es_prioridad": True, "completada": False},
            ]
            caso.boton("Actualizar pantalla").on_click(None)
            casillas = [c for c in caso.elementos() if isinstance(c, ft.Checkbox) and c.tooltip == "Marcar como completada"]
            self.assertEqual(len(casillas), 2)
            casillas[1].on_change(SimpleNamespace(control=SimpleNamespace(value=True)))
            self.assertEqual(caso.repo.actualizar_estado_victoria.call_args.kwargs["victoria_id"], "p2")
            opciones = [c for c in caso.elementos() if isinstance(c, ft.PopupMenuItem) and c.content == "Quitar de prioridades"]
            opciones[0].on_click(None)
            self.assertEqual(caso.repo.actualizar_prioridad_victoria.call_args.kwargs["victoria_id"], "p1")
            self.assertFalse(caso.repo.actualizar_prioridad_victoria.call_args.kwargs["es_prioridad"])
        finally:
            caso.doCleanups()
