"""Fase 2b del módulo Aprendizaje: Notas y Repaso espaciado (SM-2)."""
import unittest
from datetime import date, timedelta

import flet as ft

from logica_aprendizaje import filtrar_notas, formato_intervalo, normalizar, programar_repaso
from services.errores_datos import ErrorValidacionDatos
from test_aprendizaje_fase_2 import Entorno

HOY = date(2026, 12, 14)


# ------------------------------------------------------------------ lógica
class SM2Test(unittest.TestCase):
    def test_secuencia_de_aciertos(self):
        f, r, i, p = programar_repaso(2.5, 0, 0, 4, HOY)
        self.assertEqual((f, r, i, p), (2.5, 1, 1, HOY + timedelta(days=1)))
        f, r, i, p = programar_repaso(f, r, i, 4, HOY)
        self.assertEqual((r, i), (2, 6))
        f, r, i, p = programar_repaso(f, r, i, 4, HOY)
        self.assertEqual((r, i), (3, 15))  # 6 × 2.5

    def test_facilidad_sube_baja_y_tiene_minimo(self):
        self.assertEqual(programar_repaso(2.5, 2, 6, 5, HOY)[0], 2.6)
        self.assertEqual(programar_repaso(2.5, 2, 6, 3, HOY)[0], 2.36)
        self.assertEqual(programar_repaso(1.3, 2, 6, 3, HOY)[0], 1.3)

    def test_fallo_reinicia_sin_cambiar_facilidad(self):
        self.assertEqual(programar_repaso(2.2, 5, 40, 1, HOY), (2.2, 0, 1, HOY + timedelta(days=1)))

    def test_limites(self):
        self.assertEqual(programar_repaso(5, 9, 30000, 5, HOY)[2], 36500)
        for calidad in (-1, 6, 4.0):
            with self.assertRaises(ValueError):
                programar_repaso(2.5, 0, 0, calidad, HOY)

    def test_formato_intervalo(self):
        self.assertEqual([formato_intervalo(d) for d in (1, 6, 45, 400)],
                         ["mañana", "6 d", "2 meses", "1 año"])


class BusquedaNotasTest(unittest.TestCase):
    NOTAS = [
        {"id": "1", "titulo": "Programación funcional", "contenido": "map y filter", "tema_id": "t1"},
        {"id": "2", "titulo": "Listas", "contenido": "Comprensión de LISTAS", "tema_id": None},
    ]

    def test_sin_tildes_ni_mayusculas_y_varias_palabras(self):
        self.assertEqual(normalizar("Programación"), "programacion")
        self.assertEqual([n["id"] for n in filtrar_notas(self.NOTAS, "programacion")], ["1"])
        self.assertEqual([n["id"] for n in filtrar_notas(self.NOTAS, "comprension listas")], ["2"])
        self.assertEqual(filtrar_notas(self.NOTAS, "listas map"), [])

    def test_filtro_por_tema(self):
        self.assertEqual([n["id"] for n in filtrar_notas(self.NOTAS, tema_id="t1")], ["1"])
        self.assertEqual([n["id"] for n in filtrar_notas(self.NOTAS, tema_id="")], ["2"])
        self.assertEqual(len(filtrar_notas(self.NOTAS)), 2)


# ------------------------------------------------------------- repositorio
class RepositorioNotasTarjetasTest(Entorno):
    def test_validaciones(self):
        for caso in (lambda: self.repo.crear_nota("u", " "),
                     lambda: self.repo.crear_nota("u", "Título", "x" * 20001),
                     lambda: self.repo.crear_tarjeta("u", "", "respuesta", HOY),
                     lambda: self.repo.crear_tarjeta("u", "pregunta", " ", HOY)):
            with self.subTest(caso=caso), self.assertRaises(ErrorValidacionDatos):
                caso()

    def test_responder_guarda_historial_y_reprograma(self):
        tarjeta = self.repo.crear_tarjeta("u", "¿Qué es una lista?", "Secuencia mutable", HOY)
        self.assertEqual(len(self.repo.tarjetas_pendientes("u", HOY)), 1)
        fila = self.repo.responder_tarjeta("u", tarjeta, 4, HOY)
        self.assertEqual(fila["proxima_revision"], (HOY + timedelta(days=1)).isoformat())
        self.assertEqual(self.db.filas["repasos"][0]["calificacion"], 4)
        self.assertEqual(self.repo.tarjetas_pendientes("u", HOY), [])
        self.assertEqual(len(self.repo.tarjetas_pendientes("u", HOY + timedelta(days=1))), 1)


# -------------------------------------------------------------------- UI
class NotasUITest(Entorno):
    def crear_nota(self, titulo, contenido):
        self.pulsar(ft.Button, "Nueva nota")
        self.guardar_dialogo(**{"Título": titulo, "Contenido": contenido})

    def test_crear_buscar_y_limpiar(self):
        self.ir("notas")
        self.assertIn("Aún no tienes notas", self.textos())
        self.crear_nota("Programación funcional", "map, filter y reduce")
        self.crear_nota("Listas", "Comprensión de listas")
        self.assertEqual(self.avisos[-1], ("Nota guardada correctamente.", False))
        self.assertIn("2 notas", self.textos())
        self.buscar(ft.TextField, label="Buscar en mis notas").value = "programacion"
        self.pulsar(ft.Button, "Buscar")
        self.assertIn("1 de 2 notas", self.textos())
        self.assertNotIn("Comprensión de listas", self.textos())
        self.pulsar(ft.TextButton, "Limpiar")
        self.assertIn("2 notas", self.textos())

    def test_ver_notas_desde_la_ruta_filtra_por_tema(self):
        self.crear_ruta()
        tema_id = self.db.filas["aprendizaje_temas"][0]["id"]
        self.repo.crear_nota("u", "Nota del tema", "", tema_id)
        self.repo.crear_nota("u", "Nota suelta", "")
        self.ir("ruta")
        self.buscar(ft.PopupMenuItem, content="Ver notas").on_click(None)
        self.assertEqual(self.ctrl.seccion, "notas")
        self.assertIn("Nota del tema", self.textos())
        self.assertNotIn("Nota suelta", self.textos())
        # Una nota nueva desde aquí queda ligada al tema filtrado.
        self.pulsar(ft.Button, "Nueva nota")
        self.assertEqual(self.buscar(ft.Dropdown, self.page.dialogos[-1], label="Tema").value, tema_id)

    def test_editar_y_eliminar(self):
        self.ir("notas")
        self.crear_nota("Borrador", "texto")
        self.buscar(ft.PopupMenuItem, content="Editar").on_click(None)
        self.guardar_dialogo(**{"Título": "Definitiva"})
        self.assertEqual(self.db.filas["notas"][0]["titulo"], "Definitiva")
        self.buscar(ft.PopupMenuItem, content="Eliminar").on_click(None)
        self.buscar(ft.Button, self.page.dialogos[-1], content="Eliminar").on_click(None)
        self.assertEqual(self.db.filas["notas"], [])
        self.assertEqual(self.avisos[-1], ("Nota eliminada.", False))


class RepasoUITest(Entorno):
    def test_flujo_de_repaso(self):
        self.ir("repaso")
        self.assertIn("Crea tarjetas de pregunta y respuesta", self.textos())
        self.pulsar(ft.Button, "Nueva tarjeta")
        self.guardar_dialogo(Pregunta="¿Qué hace zip()?", Respuesta="Empareja iterables")
        self.assertIn("Para hoy: 1 · Total: 1", self.textos())
        self.assertIn("¿Qué hace zip()?", self.textos())
        self.assertNotIn("Empareja iterables", self.textos())
        self.pulsar(ft.Button, "Mostrar respuesta")
        self.assertIn("Empareja iterables", self.textos())
        etiquetas = [c.content for c in self.elementos() if isinstance(c, ft.Button) and isinstance(c.data, int)]
        self.assertEqual(etiquetas, ["Otra vez · mañana", "Difícil · mañana", "Bien · mañana", "Fácil · mañana"])
        self.pulsar(ft.Button, "Bien · mañana")
        self.assertEqual(self.db.filas["repasos"][0]["calificacion"], 4)
        self.assertIn("Para hoy: 0 · Total: 1", self.textos())
        self.assertIn("Estás al día", self.textos())

    def test_tarjeta_desde_una_nota(self):
        nota = self.repo.crear_nota("u", "Decoradores", "Funciones que envuelven funciones")
        self.ir("notas")
        self.buscar(ft.PopupMenuItem, content="Crear tarjeta de repaso").on_click(None)
        dialogo = self.page.dialogos[-1]
        self.assertEqual(self.buscar(ft.TextField, dialogo, label="Pregunta").value, "Decoradores")
        self.guardar_dialogo(Pregunta="¿Qué es un decorador?")
        tarjeta = self.db.filas["tarjetas_repaso"][0]
        self.assertEqual((tarjeta["nota_id"], tarjeta["reverso"]), (nota["id"], "Funciones que envuelven funciones"))
        self.assertEqual(tarjeta["proxima_revision"], self.ctrl.hoy().isoformat())


if __name__ == "__main__":
    unittest.main()
