"""Fase 1 del módulo Aprendizaje: lógica pura, repositorio y navegación."""
import unittest
from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace

import flet as ft

import test_errores_datos
from logica import ZONA
from logica_aprendizaje import (
    DURACION_MAXIMA, duracion_segundos, formato_duracion, formato_reloj,
    lunes_de, progreso_temas, rango_semana, segundos_por_dia,
)
from services.errores_datos import ErrorValidacionDatos, RegistroNoEncontradoOperacion
from services.repositorio_aprendizaje import RepositorioAprendizaje

LUNES = date(2026, 12, 14)  # lunes


# ------------------------------------------------------------------ lógica
class LogicaAprendizajeTest(unittest.TestCase):
    def test_duracion_acotada_y_validada(self):
        inicio = datetime(2026, 12, 14, 10, tzinfo=timezone.utc)
        self.assertEqual(duracion_segundos(inicio, inicio + timedelta(minutes=25)), 1500)
        self.assertEqual(duracion_segundos(inicio, inicio + timedelta(days=3)), DURACION_MAXIMA)
        for fin in (inicio, inicio - timedelta(seconds=5)):
            with self.assertRaises(ValueError):
                duracion_segundos(inicio, fin)
        with self.assertRaises(ValueError):
            duracion_segundos(inicio.replace(tzinfo=None), inicio)

    def test_formatos(self):
        self.assertEqual(formato_reloj(0), "0:00:00")
        self.assertEqual(formato_reloj(249), "0:04:09")
        self.assertEqual(formato_reloj(5100), "1:25:00")
        self.assertEqual(formato_duracion(0), "0 min")
        self.assertEqual(formato_duracion(30), "menos de 1 min")
        self.assertEqual(formato_duracion(45 * 60), "45 min")
        self.assertEqual(formato_duracion(7200), "2 h")
        self.assertEqual(formato_duracion(3900), "1 h 05 min")

    def test_semana_empieza_en_lunes_local(self):
        self.assertEqual(lunes_de(date(2026, 12, 20)), LUNES)
        self.assertEqual(lunes_de(LUNES), LUNES)
        desde, hasta = rango_semana(LUNES)
        self.assertEqual(desde.astimezone(timezone.utc), datetime(2026, 12, 14, 5, tzinfo=timezone.utc))
        self.assertEqual(hasta - desde, timedelta(days=7))

    def test_segundos_por_dia_usa_fecha_local(self):
        sesiones = [
            # 03:00 UTC del martes = 22:00 del lunes en Guayaquil → cuenta el lunes.
            {"inicio": "2026-12-15T03:00:00+00:00", "fin": "x", "duracion_seg": 600},
            {"inicio": "2026-12-20T15:00:00+00:00", "fin": "x", "duracion_seg": 1200},  # domingo
            {"inicio": "2026-12-16T15:00:00+00:00", "fin": None, "duracion_seg": None},  # abierta
            {"inicio": "2026-12-21T15:00:00+00:00", "fin": "x", "duracion_seg": 999},   # semana siguiente
        ]
        self.assertEqual(segundos_por_dia(sesiones, LUNES), [600, 0, 0, 0, 0, 0, 1200])

    def test_progreso_temas(self):
        temas = [{"estado": "dominado"}, {"estado": "en_curso"}, {"estado": "dominado"}]
        self.assertEqual(progreso_temas(temas), (2, 3))
        self.assertEqual(progreso_temas([]), (0, 0))


# ------------------------------------------------------------- repositorio
class ClienteFalso:
    def __init__(self):
        self.filas = {}
        self.operaciones = []
        self.siguiente = 0

    def table(self, tabla):
        self.filas.setdefault(tabla, [])
        return Consulta(self, tabla)


class Negacion:
    """Imita ``.not_.is_(columna, "null")`` de postgrest."""
    def __init__(self, consulta): self.consulta = consulta

    def is_(self, k, _):
        self.consulta.condiciones.append(lambda f: f.get(k) is not None)
        return self.consulta


class Consulta:
    def __init__(self, db, tabla):
        self.db, self.tabla = db, tabla
        self.accion, self.datos = "select", None
        self.condiciones = []

    def select(self, *_): return self
    def order(self, *_, **__): return self
    def limit(self, *_): return self
    def eq(self, k, v): self.condiciones.append(lambda f: f.get(k) == v); return self
    def in_(self, k, v): self.condiciones.append(lambda f: f.get(k) in v); return self
    def is_(self, k, _): self.condiciones.append(lambda f: f.get(k) is None); return self
    @property
    def not_(self): return Negacion(self)
    def gte(self, k, v): self.condiciones.append(lambda f: f.get(k) >= v); return self
    def lt(self, k, v): self.condiciones.append(lambda f: f.get(k) < v); return self
    def lte(self, k, v): self.condiciones.append(lambda f: f.get(k) <= v); return self
    def insert(self, datos): self.accion, self.datos = "insert", datos; return self
    def update(self, datos): self.accion, self.datos = "update", datos; return self
    def delete(self): self.accion = "delete"; return self

    def execute(self):
        self.db.operaciones.append((self.tabla, self.accion, self.datos))
        tabla = self.db.filas[self.tabla]
        if self.accion == "insert":
            self.db.siguiente += 1
            # Valores por defecto de la base (created_at/updated_at = now()).
            fila = {"id": f"id-{self.db.siguiente}", "estado": "pendiente", "fin": None,
                    "duracion_seg": None, "created_at": "2026-12-14T17:00:00+00:00",
                    "updated_at": "2026-12-14T17:00:00+00:00", **self.datos}
            tabla.append(fila)
            return SimpleNamespace(data=[dict(fila)])
        filas = [f for f in tabla if all(c(f) for c in self.condiciones)]
        if self.accion == "update":
            for f in filas: f.update(self.datos)
        if self.accion == "delete":
            for f in filas: tabla.remove(f)
        return SimpleNamespace(data=[dict(f) for f in filas])


class RepositorioAprendizajeTest(unittest.TestCase):
    def setUp(self):
        self.db = ClienteFalso()
        self.repo = RepositorioAprendizaje(self.db)

    def test_ruta_fase_semana_tema(self):
        fase = self.repo.crear_fase("u", "  Fundamentos de Python  ", orden=1)
        self.assertEqual(fase["nombre"], "Fundamentos de Python")
        semana = self.repo.crear_semana("u", fase["id"], 1, "Sintaxis básica", "2026-12-14")
        tema = self.repo.crear_tema("u", semana["id"], "Listas y diccionarios")
        self.assertEqual([f["id"] for f in self.repo.listar_fases("u")], [fase["id"]])
        self.assertEqual(self.repo.listar_fases("otro"), [])
        self.assertEqual(len(self.repo.listar_semanas("u", [fase["id"]])), 1)
        self.assertEqual(self.repo.listar_semanas("u", []), [])
        self.assertEqual(len(self.repo.listar_temas("u")), 1)
        self.assertEqual(self.repo.listar_temas("u", []), [])
        self.assertEqual(self.repo.listar_temas("u", [semana["id"]])[0]["titulo"], "Listas y diccionarios")
        self.assertEqual(self.repo.cambiar_estado_tema("u", tema["id"], "dominado")["estado"], "dominado")

    def test_validaciones_no_escriben(self):
        casos = [
            lambda: self.repo.crear_fase("u", "   "),
            lambda: self.repo.crear_fase("u", "x" * 161),
            lambda: self.repo.crear_fase("u", "Fase", orden=-1),
            lambda: self.repo.crear_fase("u", "Fase", fecha_inicio="14/12/2026"),
            lambda: self.repo.crear_semana("u", "f", 0),
            lambda: self.repo.crear_semana("u", "f", 521),
            lambda: self.repo.crear_semana("u", "", 1),
            lambda: self.repo.crear_tema("u", "s", ""),
            lambda: self.repo.cambiar_estado_tema("u", "t", "olvidado"),
        ]
        for caso in casos:
            with self.subTest(caso=caso), self.assertRaises(ErrorValidacionDatos):
                caso()
        self.assertEqual(self.db.operaciones, [])

    def test_no_modifica_tema_ajeno(self):
        tema = self.repo.crear_tema("u", "s", "Tema")
        with self.assertRaises(RegistroNoEncontradoOperacion):
            self.repo.cambiar_estado_tema("otro", tema["id"], "dominado")

    def test_ciclo_de_sesion(self):
        inicio = datetime(2026, 12, 14, 15, tzinfo=timezone.utc)
        self.assertIsNone(self.repo.sesion_abierta("u"))
        sesion = self.repo.iniciar_sesion("u", "tema-1", ahora=inicio)
        self.assertEqual(self.repo.sesion_abierta("u")["id"], sesion["id"])
        cerrada = self.repo.terminar_sesion("u", sesion, "Repasé bucles", ahora=inicio + timedelta(minutes=25))
        self.assertEqual(cerrada["duracion_seg"], 1500)
        self.assertIsNone(self.repo.sesion_abierta("u"))
        # Una sesión ya cerrada no se puede volver a cerrar.
        with self.assertRaises(RegistroNoEncontradoOperacion):
            self.repo.terminar_sesion("u", sesion, ahora=inicio + timedelta(hours=1))
        desde, hasta = rango_semana(LUNES)
        self.assertEqual(len(self.repo.sesiones_entre("u", desde, hasta)), 1)
        self.assertEqual(self.repo.sesiones_entre("u", hasta, hasta + timedelta(days=7)), [])

    def test_descartar_solo_sesiones_abiertas(self):
        inicio = datetime(2026, 12, 14, 15, tzinfo=ZONA)
        sesion = self.repo.iniciar_sesion("u", ahora=inicio)
        self.repo.descartar_sesion("u", sesion["id"])
        self.assertIsNone(self.repo.sesion_abierta("u"))
        cerrada = self.repo.iniciar_sesion("u", ahora=inicio)
        self.repo.terminar_sesion("u", cerrada, ahora=inicio + timedelta(minutes=5))
        with self.assertRaises(RegistroNoEncontradoOperacion):
            self.repo.descartar_sesion("u", cerrada["id"])


# -------------------------------------------------------------- navegación
class NavegacionAprenderTest(unittest.TestCase):
    def setUp(self):
        self.caso = test_errores_datos.InterfazTest(methodName="runTest")
        self.caso.setUp()
        self.addCleanup(self.caso.doCleanups)

    def ir(self, indice):
        self.caso.page.navigation_bar.on_change(SimpleNamespace(control=SimpleNamespace(selected_index=indice)))

    def test_pestana_aprender_y_subsecciones(self):
        etiquetas = [d.label for d in self.caso.page.navigation_bar.destinations]
        self.assertEqual(etiquetas, ["Inicio", "Agenda", "Hábitos", "Victorias", "Aprender"])
        self.ir(4)
        self.assertIn("Tu ruta de estudio", self.caso.textos())
        self.assertIn("Organiza tu estudio en fases", self.caso.textos())
        self.caso.buscar(ft.Button, content="Panel").on_click(None)
        self.assertIn("Tus horas de estudio de la semana.", self.caso.textos())
        # La subsección se conserva al cambiar de pestaña y volver.
        self.ir(0)
        self.ir(4)
        self.assertIn("Tus horas de estudio de la semana.", self.caso.textos())

    def test_semana_desde_victorias_y_volver(self):
        self.ir(3)
        self.caso.buscar(ft.TextButton, content="Ver Semana").on_click(None)
        self.assertIn("Día a día", self.caso.textos())
        self.assertEqual(self.caso.page.navigation_bar.selected_index, 3)
        self.caso.buscar(ft.TextButton, content="Volver").on_click(None)
        self.assertIn("Cada avance cuenta", self.caso.textos())

    def test_cerrar_sesion_reinicia_aprender(self):
        self.ir(4)
        self.caso.buscar(ft.Button, content="Notas").on_click(None)
        self.caso.cerrar()
        self.caso.buscar(ft.TextField, label="Correo electrónico").value = "a@example.invalid"
        self.caso.buscar(ft.TextField, label="Contraseña").value = "clave-ficticia"
        self.caso.entrar()
        self.ir(4)
        self.assertIn("Organiza tu estudio en fases", self.caso.textos())


if __name__ == "__main__":
    unittest.main()
