"""Fase 2 del módulo Aprendizaje: Ruta, Sesión con temporizador y Panel."""
import asyncio
import unittest
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import patch

import flet as ft
from postgrest.exceptions import APIError

from logica import ZONA, fecha_hoy
from services.repositorio_aprendizaje import RepositorioAprendizaje
from test_aprendizaje_fase_1 import ClienteFalso
from ui import aprendizaje as modulo
from ui.aprendizaje import ControladorAprendizaje


class PaginaFalsa:
    def __init__(self):
        self.dialogos, self.tareas = [], []

    def show_dialog(self, dialogo): self.dialogos.append(dialogo)
    def pop_dialog(self): self.dialogos.pop()
    def update(self): pass
    def run_task(self, handler, *args): self.tareas.append((handler, args))


def recorrer(control):
    yield control
    for nombre in ("controls", "items", "actions"):
        for hijo in getattr(control, nombre, None) or []:
            yield from recorrer(hijo)
    for nombre in ("content", "title"):
        hijo = getattr(control, nombre, None)
        if hijo is not None and not isinstance(hijo, str):
            yield from recorrer(hijo)


class Entorno(unittest.TestCase):
    def setUp(self):
        self.db = ClienteFalso()
        self.repo = RepositorioAprendizaje(self.db)
        self.page = PaginaFalsa()
        # Mediodía de hoy en Guayaquil: las sesiones caen en "hoy" y en esta semana.
        self.ahora = datetime.combine(fecha_hoy(), datetime.min.time(), ZONA).replace(hour=12).astimezone(timezone.utc)
        self.avisos = []
        self.ctrl = ControladorAprendizaje(self.page, "u", self.repo, self.render,
                                           lambda texto, error=False: self.avisos.append((texto, error)),
                                           reloj=lambda: self.ahora)
        self.render()

    def render(self):
        self.vista = ft.Column(controls=self.ctrl.construir())

    def elementos(self, raiz=None):
        return list(recorrer(raiz or self.vista))

    def textos(self, raiz=None):
        return " ".join(str(c.value) for c in self.elementos(raiz) if isinstance(c, ft.Text))

    def buscar(self, tipo, raiz=None, **atributos):
        return next(c for c in self.elementos(raiz) if isinstance(c, tipo)
                    and all(getattr(c, k, None) == v for k, v in atributos.items()))

    def pulsar(self, tipo, contenido, raiz=None):
        self.buscar(tipo, raiz, content=contenido).on_click(None)

    def ir(self, seccion):
        self.buscar(ft.Button, data=seccion).on_click(None)

    def guardar_dialogo(self, **valores):
        dialogo = self.page.dialogos[-1]
        for etiqueta, valor in valores.items():
            self.buscar(ft.TextField, dialogo, label=etiqueta).value = valor
        self.buscar(ft.Button, dialogo, content="Guardar").on_click(None)
        return dialogo

    def crear_ruta(self):
        self.pulsar(ft.Button, "Nueva fase")
        self.guardar_dialogo(**{"Nombre de la fase": "Fundamentos de Python"})
        self.pulsar(ft.TextButton, "Agregar semana")
        self.guardar_dialogo(**{"Objetivo de la semana (opcional)": "Sintaxis"})
        self.pulsar(ft.TextButton, "Agregar tema")
        self.guardar_dialogo(Tema="Listas")


class RutaTest(Entorno):
    def test_ruta_vacia_y_creacion_completa(self):
        self.assertIn("Aún no tienes una ruta", self.textos())
        self.crear_ruta()
        self.assertEqual(self.page.dialogos, [])
        self.assertEqual(self.avisos[-1], ("Tema agregado correctamente.", False))
        fase = self.buscar(ft.ExpansionTile)
        self.assertEqual(fase.title, "Fundamentos de Python")
        self.assertTrue(fase.expanded)  # la fase recién creada queda abierta
        self.assertEqual(fase.subtitle, "1 semana · 0/1 temas dominados")
        self.assertIn("Semana 1 · Sintaxis", self.textos())
        self.assertIn("Listas", self.textos())
        # La siguiente semana se numera sola.
        self.pulsar(ft.TextButton, "Agregar semana")
        self.assertEqual(self.page.dialogos[-1].title.value, "Semana 2 · Fundamentos de Python")

    def test_error_de_validacion_queda_en_el_dialogo(self):
        self.pulsar(ft.Button, "Nueva fase")
        dialogo = self.guardar_dialogo(**{"Nombre de la fase": "   "})
        self.assertEqual(self.page.dialogos, [dialogo])
        self.assertIn("Los datos ingresados no son válidos.", self.textos(dialogo))
        self.assertEqual(self.db.filas.get("aprendizaje_fases"), [])

    def test_cambiar_estado_desde_el_menu(self):
        self.crear_ruta()
        self.buscar(ft.PopupMenuItem, content="Marcar como dominado").on_click(None)
        self.assertEqual(self.db.filas["aprendizaje_temas"][0]["estado"], "dominado")
        self.assertIn("1/1 temas dominados", self.buscar(ft.ExpansionTile).subtitle)

    def test_tablas_ausentes_explican_la_migracion(self):
        self.repo.listar_fases = lambda u: (_ for _ in ()).throw(
            APIError({"code": "PGRST205", "message": "detalle interno"}))
        self.render()
        self.assertIn("ejecuta la migración pendiente", self.textos())
        self.assertNotIn("detalle interno", self.textos())


class SesionTest(Entorno):
    def test_estudiar_desde_la_ruta_inicia_el_reloj(self):
        self.crear_ruta()
        self.buscar(ft.PopupMenuItem, content="Estudiar ahora").on_click(None)
        self.assertEqual(self.ctrl.seccion, "sesion")
        self.assertEqual(self.avisos[-1], ("Sesión de estudio iniciada.", False))
        sesion = self.repo.sesion_abierta("u")
        self.assertEqual(sesion["tema_id"], self.db.filas["aprendizaje_temas"][0]["id"])
        self.assertIn("SESIÓN EN CURSO", self.textos())
        self.assertIn("0:00:00", self.textos())
        self.assertEqual(len(self.page.tareas), 1)
        # Re-renderizar no lanza una segunda tarea de reloj.
        self.ahora += timedelta(minutes=3)
        self.render()
        self.assertEqual(len(self.page.tareas), 1)
        self.assertIn("0:03:00", self.textos())

    def test_el_reloj_avanza_sin_rerenderizar_y_se_detiene(self):
        self.ir("sesion")
        self.pulsar(ft.Button, "Empezar a estudiar")
        handler, args = self.page.tareas[0]
        texto = self.ctrl._texto_reloj
        llamadas = []

        async def dormir_falso(_):
            llamadas.append(1)
            self.ahora += timedelta(seconds=65)
            if len(llamadas) == 2:
                self.ctrl.elegir("panel")  # salir de Sesión detiene el reloj

        with patch.object(modulo.asyncio, "sleep", dormir_falso):
            asyncio.run(handler(*args))
        self.assertEqual(texto.value, "0:01:05")
        self.assertFalse(self.ctrl._reloj_activo)
        self.assertIsNone(self.ctrl._texto_reloj)

    def test_terminar_guarda_duracion_y_nota(self):
        self.ir("sesion")
        self.assertIn("Todavía no has registrado sesiones hoy.", self.textos())
        self.pulsar(ft.Button, "Empezar a estudiar")
        self.ahora += timedelta(minutes=25)
        self.buscar(ft.TextField, label="Nota breve (opcional)").value = "Repasé bucles"
        self.pulsar(ft.Button, "Terminar y guardar")
        self.assertEqual(self.avisos[-1], ("Sesión guardada: 25 min de estudio.", False))
        self.assertIsNone(self.repo.sesion_abierta("u"))
        self.assertIn("Hoy: 25 min · 1 sesión", self.textos())
        self.assertIn("Repasé bucles", self.textos())
        self.assertFalse(self.ctrl._reloj_activo)

    def test_no_permite_dos_sesiones_abiertas(self):
        self.repo.iniciar_sesion("u", ahora=self.ahora)
        self.ctrl.seccion = "ruta"
        self.ctrl._iniciar()
        self.assertEqual(self.avisos[-1], ("Ya tienes una sesión de estudio en curso.", True))
        self.assertEqual(len(self.db.filas["sesiones_estudio"]), 1)

    def test_descartar_con_confirmacion(self):
        self.ir("sesion")
        self.pulsar(ft.Button, "Empezar a estudiar")
        self.pulsar(ft.TextButton, "Descartar")
        self.buscar(ft.Button, self.page.dialogos[-1], content="Descartar").on_click(None)
        self.assertEqual(self.db.filas["sesiones_estudio"], [])
        self.assertIn("Empezar a estudiar", [c.content for c in self.elementos() if isinstance(c, ft.Button)])

    def test_detener_al_cerrar_sesion(self):
        self.ir("sesion")
        self.pulsar(ft.Button, "Empezar a estudiar")
        generacion = self.ctrl._generacion_reloj
        self.ctrl.detener()
        self.assertGreater(self.ctrl._generacion_reloj, generacion)
        self.assertFalse(self.ctrl._reloj_activo)


class PanelTest(Entorno):
    def test_horas_por_dia_y_navegacion_de_semanas(self):
        sesion = self.repo.iniciar_sesion("u", ahora=self.ahora - timedelta(hours=2))
        self.repo.terminar_sesion("u", sesion, ahora=self.ahora - timedelta(minutes=30))
        self.ir("panel")
        self.assertIn("Esta semana", self.textos())
        self.assertIn("1 h 30 min", self.textos())
        self.assertIn("1/7", self.textos())
        self.assertTrue(self.buscar(ft.IconButton, tooltip="Semana siguiente").disabled)
        self.buscar(ft.IconButton, tooltip="Semana anterior").on_click(None)
        self.assertIn("Del ", self.textos())
        self.assertIn("No hay sesiones registradas en esta semana.", self.textos())
        self.buscar(ft.IconButton, tooltip="Semana siguiente").on_click(None)
        self.assertIn("Esta semana", self.textos())


if __name__ == "__main__":
    unittest.main()
