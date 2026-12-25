"""Aprender como juego: XP, niveles, meta semanal y simulador de meta."""
import asyncio
import unittest
from datetime import date, datetime, timedelta
from types import SimpleNamespace

import flet as ft

from logica import ZONA
from logica_aprendizaje import (
    INSIGNIAS, MINUTOS_POR_TEMA_INICIAL, calcular_xp, estadisticas_logros, evaluar_insignias, fases_completas,
    mejor_racha_estudio, minutos_por_tema, nivel_de, proyectar_fin, racha_estudio, ritmo_diario, xp_para_nivel,
)
from services.meta_estudio import META_POR_DEFECTO, MetaEstudio
from test_aprendizaje_fase_2 import Entorno

HOY = date(2026, 12, 25)


class LogicaJuegoTest(unittest.TestCase):
    def test_xp_y_niveles(self):
        self.assertEqual(calcular_xp(25 * 60 + 59, 2, 3), 25 + 100 + 15)
        self.assertEqual([xp_para_nivel(n) for n in range(1, 6)], [0, 100, 250, 450, 700])
        self.assertEqual(nivel_de(0)["nombre"], "Aprendiz")
        self.assertEqual(nivel_de(99)["nivel"], 1)
        justo = nivel_de(250)
        self.assertEqual((justo["nivel"], justo["nombre"], justo["en_nivel"], justo["faltan"]), (3, "Explorador", 0, 200))
        self.assertEqual(nivel_de(10_000)["nombre"], "Maestro")

    def test_proyeccion(self):
        self.assertEqual(minutos_por_tema(0, 0), MINUTOS_POR_TEMA_INICIAL)
        self.assertEqual(minutos_por_tema(3 * 3600, 4), 45)
        self.assertEqual(minutos_por_tema(60, 10), 15)  # nunca menos de 15 min por tema
        self.assertEqual(proyectar_fin(4, 60, 30, HOY), HOY + timedelta(days=8))
        self.assertEqual(proyectar_fin(0, 60, 0, HOY), HOY)
        self.assertIsNone(proyectar_fin(3, 60, 0, HOY))

    def test_ritmo_solo_cuenta_las_ultimas_cuatro_semanas(self):
        def sesion(dias_atras, minutos):
            inicio = datetime.combine(HOY - timedelta(days=dias_atras), datetime.min.time(), ZONA).replace(hour=10)
            return {"inicio": inicio.isoformat(), "fin": "x", "duracion_seg": minutos * 60}
        sesiones = [sesion(0, 28 * 10), sesion(27, 28 * 5), sesion(28, 999)]
        self.assertAlmostEqual(ritmo_diario(sesiones, HOY), 15)


def sesion_dia(dias_atras, minutos, hora=10):
    inicio = datetime.combine(HOY - timedelta(days=dias_atras), datetime.min.time(), ZONA).replace(hour=hora)
    return {"inicio": inicio.isoformat(), "fin": "x", "duracion_seg": minutos * 60}


class InsigniasLogicaTest(unittest.TestCase):
    def test_rachas_de_estudio(self):
        sesiones = [sesion_dia(d, 20) for d in (1, 2, 3, 10, 11, 12, 13, 14)]
        self.assertEqual(racha_estudio(sesiones, HOY), 3)  # hoy aún no estudió: cuenta hasta ayer
        self.assertEqual(racha_estudio(sesiones + [sesion_dia(0, 5)], HOY), 4)
        self.assertEqual(racha_estudio([sesion_dia(2, 20)], HOY), 0)
        self.assertEqual(mejor_racha_estudio(sesiones), 5)

    def test_fases_completas_y_estadisticas(self):
        semanas = [{"id": "s1", "fase_id": "f1"}, {"id": "s2", "fase_id": "f2"}]
        temas = [{"semana_id": "s1", "estado": "dominado"}, {"semana_id": "s1", "estado": "dominado"},
                 {"semana_id": "s2", "estado": "dominado"}, {"semana_id": "s2", "estado": "pendiente"}]
        self.assertEqual(fases_completas(temas, semanas), 1)
        datos = estadisticas_logros([sesion_dia(0, 130, hora=6), sesion_dia(1, 10)], temas, semanas, 7)
        self.assertEqual((datos["sesiones"], datos["minutos"], datos["madrugadas"], datos["sesion_mas_larga"],
                          datos["dominados"], datos["repasos"]), (2, 140, 1, 130, 3, 7))

    def test_evaluar_insignias(self):
        insignias = {i["clave"]: i for i in evaluar_insignias({"sesiones": 1, "mejor_racha": 3, "minutos": 900})}
        self.assertEqual(len(insignias), len(INSIGNIAS))
        self.assertTrue(insignias["primer_paso"]["ganada"])
        self.assertTrue(insignias["horas_10"]["ganada"])
        self.assertEqual((insignias["racha_7"]["actual"], insignias["racha_7"]["ganada"]), (3, False))
        self.assertEqual(insignias["horas_50"]["actual"], 900)


class PreferenciasFalsas:
    def __init__(self): self.datos = {}
    async def get(self, clave): return self.datos.get(clave)
    async def set(self, clave, valor): self.datos[clave] = valor; return True


class MetaEstudioTest(unittest.TestCase):
    def test_guarda_por_usuario_y_acota(self):
        prefs = PreferenciasFalsas()
        metas = MetaEstudio(prefs)
        self.assertEqual(asyncio.run(metas.leer("u")), META_POR_DEFECTO)
        self.assertEqual(asyncio.run(metas.guardar("u", 5)), 30)
        self.assertEqual(asyncio.run(metas.leer("u")), 30)
        self.assertEqual(asyncio.run(metas.leer("otro")), META_POR_DEFECTO)
        self.assertNotIn("u", " ".join(prefs.datos))  # la clave no expone el usuario


class TarjetaNivelTest(Entorno):
    def estudiar(self, minutos):
        self.ir("sesion")
        self.pulsar(ft.Button, "Empezar a estudiar")
        self.ahora += timedelta(minutes=minutos)
        self.pulsar(ft.Button, "Terminar y guardar")

    def test_nivel_y_xp_arriba_de_aprender(self):
        self.assertIn("NIVEL 1", self.textos())
        self.assertIn("Aprendiz", self.textos())
        self.assertIn("faltan 100 para el nivel 2", self.textos())
        self.estudiar(40)
        self.assertIn("(+40 XP)", self.avisos[-1][0])
        self.assertIn("⚡ +40 XP esta semana", self.textos())
        # La primera sesión gana «Primer paso» (no sube de nivel: 40 < 100 XP).
        self.assertIn("¡Nueva insignia!", self.textos(self.page.dialogos[-1]))
        self.assertIn("Primer paso", self.textos(self.page.dialogos[-1]))

    def test_subir_de_nivel_se_festeja_una_vez(self):
        self.estudiar(110)
        self.assertIn("NIVEL 2", self.textos())
        festejo = self.page.dialogos[-1]
        self.assertIn("¡Subiste al nivel 2!", self.textos(festejo))
        self.page.dialogos.clear()
        self.render()
        self.assertEqual(self.page.dialogos, [])  # redibujar no repite el festejo

    def test_dominar_un_tema_da_xp(self):
        self.crear_ruta()
        self.buscar(ft.PopupMenuItem, content="Marcar como dominado").on_click(None)
        self.assertTrue(self.avisos[-1][0].endswith("+50 XP."))
        self.assertIn("⭐ 50 XP en total", self.textos())


class VitrinaTest(Entorno):
    def test_vitrina_en_panel_y_chip_lleva_a_ella(self):
        self.assertIn("🏅 0/11 insignias", self.textos())
        chip = next(c for c in self.elementos() if isinstance(c, ft.Container) and c.tooltip == "Ver tus insignias")
        chip.on_click(None)
        self.assertEqual(self.ctrl.seccion, "panel")
        self.assertIn("0 de 11 ganadas", self.textos())
        self.assertIn("Memoria de elefante", self.textos())
        self.assertIn("0/50", self.textos())

    def test_insignia_y_nivel_en_un_solo_festejo(self):
        self.ir("sesion")
        self.pulsar(ft.Button, "Empezar a estudiar")
        self.ahora += timedelta(minutes=125)  # nivel 2 + Primer paso + Maratón
        self.pulsar(ft.Button, "Terminar y guardar")
        self.assertEqual(len(self.page.dialogos), 1)
        festejo = self.textos(self.page.dialogos[-1])
        for texto in ("¡Subiste al nivel 2!", "Primer paso", "Maratón"):
            self.assertIn(texto, festejo)
        self.assertIn("🔥 1 día estudiando", self.textos())


class PanelJuegoTest(Entorno):
    def test_meta_semanal_y_simulador(self):
        self.ir("panel")
        self.assertIn("Meta: 5 h por semana", self.textos())
        self.assertIn("Crea temas en Ruta para simular", self.textos())

        self.ir("ruta")
        self.crear_ruta()
        self.pulsar(ft.TextButton, "Agregar tema")
        self.guardar_dialogo(Tema="Diccionarios")
        self.ir("panel")
        self.assertIn("Aún no tienes ritmo", self.textos())
        # 2 temas × 120 min a 30 min/día = 8 días.
        self.assertIn("Si estudio 30 min al día", self.textos())
        self.assertIn("8 días: ≈ 8 victorias de estudio", self.textos())
        control = next(c for c in self.elementos() if isinstance(c, ft.Slider) and c.label == "{value} min")
        control.on_change(SimpleNamespace(control=SimpleNamespace(value=60)))
        self.assertIn("Si estudio 60 min al día", self.textos())
        self.assertIn("4 días", self.textos())
        self.render()
        self.assertIn("Si estudio 60 min al día", self.textos())  # se recuerda al redibujar

    def test_cambiar_meta(self):
        self.ir("panel")
        meta = next(c for c in self.elementos() if isinstance(c, ft.Slider) and c.label == "{value} h")
        meta.on_change_end(SimpleNamespace(control=SimpleNamespace(value=2.5)))
        self.assertEqual(self.avisos[-1], ("Meta semanal: 2.5 h.", False))
        self.assertIn("Meta: 2.5 h por semana", self.textos())


if __name__ == "__main__":
    unittest.main()
