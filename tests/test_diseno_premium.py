import unittest
from datetime import date

from ui.diseno_premium import frase_del_dia, saludo_por_hora
from ui.componentes_victorias import crear_tarjeta_victoria
from ui.tema import Colores


class DisenoPremiumTest(unittest.TestCase):
    def test_frase_estable_y_saludo(self):
        fecha = date(2026, 11, 27)
        self.assertEqual(frase_del_dia(fecha), frase_del_dia(fecha))
        self.assertEqual([saludo_por_hora(h) for h in (8, 15, 21)],
                         ["Buenos días", "Buenas tardes", "Buenas noches"])

    def test_prioridad_tiene_acento_y_preserva_callback(self):
        cambios = []
        tarjeta = crear_tarjeta_victoria("1", "Título largo " * 20, "Personal", False, True,
                                        lambda *x: None, lambda *x: cambios.append(x))
        self.assertEqual(tarjeta.border.top.color, Colores.PRIORIDAD)
        tarjeta.content.controls[3].on_click(None)
        self.assertEqual(cambios, [("1", False)])
