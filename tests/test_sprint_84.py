import unittest
from types import SimpleNamespace
from unittest.mock import Mock

import flet as ft
from ui.diseno_premium import crear_hero, fila_prioridad, fila_habito_inicio, seccion_inicio, pareja_inicio, progreso_inicio
import test_errores_datos


class Diseno84Test(unittest.TestCase):
    def test_fila_prioridad_preserva_acciones_y_texto_largo(self):
        estado, prioridad, editar = Mock(), Mock(), Mock()
        titulo = "Resultado importante " * 20
        fila = fila_prioridad(2, titulo, "Personal", False, estado, prioridad, editar)
        controles = fila.content.controls
        self.assertEqual(controles[0].controls[2].controls[0].value, titulo)
        self.assertEqual(controles[0].controls[0].value, "02")
        controles[0].controls[1].on_change(SimpleNamespace(control=SimpleNamespace(value=True)))
        controles[1].controls[0].on_click(None)
        controles[1].controls[1].on_click(None)
        estado.assert_called_once()
        prioridad.assert_called_once()
        editar.assert_called_once()

    def test_hero_tiene_tratamiento_y_frase_proporcionada(self):
        hero = crear_hero("Frase de prueba")
        self.assertIsNotNone(hero.gradient)
        self.assertEqual(hero.image.src, "amanecer_andino.png")
        self.assertTrue(__import__("pathlib").Path("assets/amanecer_andino.png").is_file())
        self.assertEqual(hero.content.controls[-1].value, "Frase de prueba")

    def test_habitos_y_seccion_conservan_identidad_y_eventos(self):
        callback = Mock()
        fila = fila_habito_inicio("h1", "Nombre largo " * 20, "Salud", False, callback)
        contenedor = seccion_inicio("Hábitos", ft.Icons.REPEAT, "#52C992", [fila])
        self.assertIs(contenedor.content.controls[1], fila)
        casilla = fila.content.controls[0]
        casilla.on_change(SimpleNamespace(control=SimpleNamespace(value=True)))
        callback.assert_called_once_with("h1", True)
        self.assertEqual(fila.content.controls[1].value, "Salud")

    def test_pareja_mantiene_controles_y_columnas(self):
        primero, segundo = ft.Text("Tareas"), ft.Text("Evento")
        pareja = pareja_inicio(primero, segundo)
        self.assertEqual([c.col for c in pareja.controls], [{"xs": 12, "sm": 6}] * 2)
        self.assertIs(pareja.controls[0].content, primero)
        self.assertIs(pareja.controls[1].content, segundo)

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
            botones = [c for c in caso.elementos() if isinstance(c, ft.Button) and c.content == "★ Principal"]
            botones[0].on_click(None)
            self.assertEqual(caso.repo.actualizar_prioridad_victoria.call_args.kwargs["victoria_id"], "p1")
            self.assertFalse(caso.repo.actualizar_prioridad_victoria.call_args.kwargs["es_prioridad"])
        finally:
            caso.doCleanups()
