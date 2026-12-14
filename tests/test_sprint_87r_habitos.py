import unittest
from datetime import date
from types import SimpleNamespace
from unittest.mock import Mock
from math import pi
import flet.canvas as cv

from ui.habitos_premium import datos_semana, seguimiento_semana, tarjeta_habito, tarjeta_progreso, resumen_dias


class Habitos87RTest(unittest.TestCase):
    def test_semana_distingue_futuro_sin_programacion_y_registros(self):
        fecha = date(2026, 11, 25)  # miércoles
        habitos = [{"id": "a", "activo": True, "dias_semana": [1, 2, 3, 4]}]
        marcas = {("a", "2026-11-23")}
        datos = datos_semana(habitos, marcas, fecha)
        self.assertEqual([d[2] for d in datos],
            ["Con registros", "Sin registros", "Sin registros", "Futuro", "Futuro", "Futuro", "Futuro"])
        sin_programacion = datos_semana([], set(), fecha)
        self.assertEqual(sin_programacion[0][2], "Sin programación")
        vista = seguimiento_semana(datos, Mock())
        iconos = [c.controls[1].content.value for c in vista.content.controls[1].controls]
        self.assertEqual(iconos[:4], ["✓", "○", "○", "·"])

    def test_anillo_y_acciones(self):
        self.assertEqual(tarjeta_progreso(0, 0).content.controls[1].content.width, 72)
        cambiar, activo = Mock(), Mock()
        tarjeta = tarjeta_habito({"id": "h", "nombre": "Leer", "activo": True, "categoria": "Personal"},
                                 "Lun", True, False, cambiar, activo)
        tarjeta.content.controls[0].controls[-1].on_change(SimpleNamespace(control=SimpleNamespace(value=True)))
        tarjeta.content.controls[-1].controls[-1].on_click(None)
        cambiar.assert_called_once_with("h", True)
        activo.assert_called_once_with("h", False)

    def test_anillo_refleja_cero_parcial_completo_y_sin_datos(self):
        for hechos, total, texto in ((0, 0, "Sin datos"), (0, 3, "0%"), (1, 3, "33%"), (3, 3, "100%")):
            with self.subTest(hechos=hechos, total=total):
                semantica = tarjeta_progreso(hechos, total).content.controls[1]
                lienzo = semantica.content
                self.assertEqual((lienzo.width, lienzo.height), (72, 72))
                self.assertEqual(lienzo.content.content.value, texto)
                self.assertEqual(semantica.value, f"{hechos} de {total} hábitos completados")
                self.assertEqual(len(lienzo.shapes), 1 if hechos == 0 else 2)
                if hechos == 1:
                    self.assertIsInstance(lienzo.shapes[1], cv.Arc)
                    self.assertAlmostEqual(lienzo.shapes[1].sweep_angle, 2 * pi / 3)
                if hechos == 3:
                    self.assertIsInstance(lienzo.shapes[1], cv.Circle)

    def test_tarjeta_larga_con_padding_y_ancho_flexible(self):
        nombre = "Hábito largo " * 12
        habito = {"id": "largo", "nombre": nombre, "activo": True, "categoria": "Personal"}
        tarjeta = tarjeta_habito(habito, "Lun, Mar, Mié, Jue, Vie, Sáb, Dom", True, False, Mock(), Mock())
        self.assertEqual(tarjeta.padding, 16)
        cabecera = tarjeta.content.controls[0]
        self.assertTrue(cabecera.controls[1].expand)
        self.assertEqual(cabecera.controls[1].controls[0].value, nombre)
        casilla = tarjeta.content.controls[0].controls[-1]
        self.assertIsNone(casilla.label)
        self.assertEqual(casilla.tooltip, f"Cumplimiento de {nombre}")

    def test_dias_y_estados(self):
        self.assertEqual(resumen_dias([1, 2, 3, 4, 5, 6, 7]), "Todos los días")
        self.assertEqual(resumen_dias([1, 3, 5]), "Lun, Mié, Vie")
        habito = {"id": "a", "nombre": "Leer", "activo": True, "categoria": "Personal"}
        for programado, completo, estado in ((True, False, "Pendiente hoy"), (True, True, "Completado hoy"), (False, False, "No programado hoy")):
            tarjeta = tarjeta_habito(habito, "Lun", programado, completo, Mock(), Mock())
            self.assertEqual(tarjeta.content.controls[1].controls[0].value, estado)
        pausado = tarjeta_habito({**habito, "activo": False}, "Lun", False, False, Mock(), Mock())
        self.assertEqual(pausado.content.controls[1].controls[0].value, "Pausado")
