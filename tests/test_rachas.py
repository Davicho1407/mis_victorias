import unittest
from datetime import date, timedelta
from types import SimpleNamespace

import flet as ft

import test_errores_datos
from logica import fecha_hoy, racha_general, racha_habito
from ui.componentes_inicio import circulo_habito
from ui.habitos_premium import tarjeta_habito, tarjeta_progreso

HOY = date(2026, 12, 23)  # miércoles


def marcas(habito_id, *dias_atras):
    return {(habito_id, (HOY - timedelta(days=d)).isoformat()) for d in dias_atras}


class RachaHabitoTest(unittest.TestCase):
    diario = {"id": "a", "dias_semana": [1, 2, 3, 4, 5, 6, 7], "activo": True}

    def test_cuenta_hacia_atras_y_corta_con_un_dia_fallado(self):
        self.assertEqual(racha_habito(self.diario, marcas("a", 0, 1, 2, 4), HOY), 3)

    def test_hoy_pendiente_no_corta(self):
        self.assertEqual(racha_habito(self.diario, marcas("a", 1, 2), HOY), 2)
        self.assertEqual(racha_habito(self.diario, set(), HOY), 0)

    def test_dias_no_programados_no_cortan(self):
        lun_mie_vie = {"id": "b", "dias_semana": [1, 3, 5], "activo": True}
        # miércoles 23, lunes 21, viernes 18, miércoles 16 → 4 (martes y fin de semana no cuentan)
        self.assertEqual(racha_habito(lun_mie_vie, marcas("b", 0, 2, 5, 7), HOY), 4)
        self.assertEqual(racha_habito(lun_mie_vie, marcas("b", 0, 5, 7), HOY), 1)

    def test_no_cuenta_antes_de_crearse(self):
        nuevo = {**self.diario, "created_at": "2026-12-21T15:00:00+00:00"}
        self.assertEqual(racha_habito(nuevo, marcas("a", 0, 1, 2, 3, 4), HOY), 3)


class RachaGeneralTest(unittest.TestCase):
    def test_dias_perfectos_seguidos(self):
        habitos = [{"id": "a", "dias_semana": [1, 2, 3, 4, 5, 6, 7], "activo": True},
                   {"id": "b", "dias_semana": [1, 3, 5], "activo": True},
                   {"id": "p", "dias_semana": [1, 2, 3, 4, 5, 6, 7], "activo": False}]
        hechas = marcas("a", 0, 1, 2, 3) | marcas("b", 0, 2)
        # Martes 22 (solo "a") ok, lunes 21 (a y b) ok, domingo 20 ok, sábado 19 falta "a" → 4
        self.assertEqual(racha_general(habitos, hechas, HOY), 4)
        self.assertEqual(racha_general(habitos, hechas - {("b", HOY.isoformat())}, HOY), 3)

    def test_habito_nuevo_no_rompe_dias_anteriores_y_sin_habitos_es_cero(self):
        habitos = [{"id": "a", "dias_semana": [1, 2, 3, 4, 5, 6, 7], "activo": True,
                    "created_at": "2026-12-10T12:00:00+00:00"},
                   {"id": "n", "dias_semana": [1, 2, 3, 4, 5, 6, 7], "activo": True,
                    "created_at": "2026-12-22T12:00:00+00:00"}]
        hechas = marcas("a", 1, 2, 3) | marcas("n", 1)
        self.assertEqual(racha_general(habitos, hechas, HOY), 3)
        self.assertEqual(racha_general([], set(), HOY), 0)
        solo_nuevo = [{"id": "x", "dias_semana": [1, 2, 3, 4, 5, 6, 7], "activo": True,
                       "created_at": "2026-12-23T12:00:00+00:00"}]
        self.assertEqual(racha_general(solo_nuevo, set(), HOY), 0)


class RachaVistaTest(unittest.TestCase):
    def textos(self, control):
        return " ".join(str(c.value) for c in test_errores_datos.recorrer(control) if isinstance(c, ft.Text))

    def test_componentes_muestran_la_racha_solo_si_hay(self):
        self.assertIn("🔥 3", self.textos(circulo_habito("a", "Leer", True, lambda *a: None, racha=3)))
        self.assertNotIn("🔥", self.textos(circulo_habito("a", "Leer", True, lambda *a: None)))
        habito = {"id": "a", "nombre": "Leer", "activo": True, "categoria": "Personal"}
        self.assertIn("🔥 5 días", self.textos(tarjeta_habito(habito, "Lun", True, True, None, None, racha=5)))
        self.assertIn("🔥 1 día", self.textos(tarjeta_progreso(1, 1, racha=1)))
        self.assertNotIn("🔥", self.textos(tarjeta_progreso(1, 1)))

    def test_pantallas_calculan_la_racha_con_las_marcas(self):
        caso = test_errores_datos.InterfazTest(methodName="runTest")
        caso.setUp()
        self.addCleanup(caso.doCleanups)
        hoy = fecha_hoy()
        caso.repo.consultar_habitos.return_value = [
            {"id": "a", "nombre": "Leer", "categoria": "Personal", "dias_semana": [1, 2, 3, 4, 5, 6, 7], "activo": True}]
        caso.repo.consultar_marcas.return_value = {("a", (hoy - timedelta(days=d)).isoformat()) for d in (1, 2)}
        caso.boton("Actualizar pantalla").on_click(None)
        self.assertIn("0 de 1 · 🔥 2", caso.textos())
        desdes = [llamada.args[1] for llamada in caso.repo.consultar_marcas.call_args_list]
        self.assertIn((hoy - timedelta(days=119)).isoformat(), desdes)  # Inicio pide 120 días
        caso.page.navigation_bar.on_change(SimpleNamespace(control=SimpleNamespace(selected_index=2)))
        self.assertIn("🔥 2 días", caso.textos())


if __name__ == "__main__":
    unittest.main()
