import unittest
from datetime import date
from types import SimpleNamespace
from unittest.mock import Mock, patch

from logica import contadores, periodo_semana, resumen_habitos
from services.errores_datos import ErrorValidacionDatos, LimitePrioridades
from services.repositorio import Repositorio


class ConsultaFalsa:
    def __init__(self, datos=None):
        self.datos = datos if datos is not None else [{"id": "registro"}]
        self.llamadas = []

    def __getattr__(self, nombre):
        def llamada(*args, **kwargs):
            self.llamadas.append((nombre, args, kwargs))
            return SimpleNamespace(data=self.datos) if nombre == "execute" else self
        return llamada


class RegresionRepositorioTest(unittest.TestCase):
    def setUp(self):
        self.consulta = ConsultaFalsa()
        self.db = Mock()
        self.db.table.return_value = self.consulta
        self.repo = Repositorio(self.db)

    def test_limite_prioridades_y_sin_escritura(self):
        tareas = [{"id": str(i), "es_prioridad": True} for i in range(3)]
        tareas.append({"id": "extra", "es_prioridad": False})
        with patch.object(self.repo, "consultar_victorias", return_value=tareas):
            with self.assertRaises(LimitePrioridades):
                self.repo.actualizar_prioridad_victoria("usuario", "extra", "2026-01-01", True)
        self.db.table.assert_not_called()

    def test_crear_victoria(self):
        self.repo.crear_victoria("usuario", "2026-01-01", "  Resultado  ", "Personal", True)
        insertar = next(c for c in self.consulta.llamadas if c[0] == "insert")
        self.assertEqual(insertar[1][0]["titulo"], "Resultado")
        self.assertEqual(insertar[1][0]["user_id"], "usuario")
        self.assertTrue(insertar[1][0]["es_prioridad"])

    def test_actualizacion_victoria_en_ambos_estados(self):
        for estado in (True, False):
            with self.subTest(estado=estado):
                self.consulta.llamadas.clear()
                self.repo.actualizar_estado_victoria("usuario", "id", estado)
                self.assertIn(("update", ({"completada": estado},), {}), self.consulta.llamadas)
                self.assertIn(("eq", ("user_id", "usuario"), {}), self.consulta.llamadas)

    def test_crear_habito_y_validacion(self):
        self.repo.crear_habito("usuario", " Rutina ", "Personal", [3, 1, 3])
        insertar = next(c for c in self.consulta.llamadas if c[0] == "insert")
        self.assertEqual(insertar[1][0]["dias_semana"], [1, 3])
        self.assertEqual(insertar[1][0]["user_id"], "usuario")
        with self.assertRaises(ErrorValidacionDatos):
            self.repo.crear_habito("usuario", "Rutina", "Personal", [])

    def test_pausar_y_reactivar_habito(self):
        for activo in (False, True):
            with self.subTest(activo=activo):
                self.consulta.llamadas.clear()
                self.repo.actualizar_activo_habito("usuario", "id", activo)
                self.assertIn(("update", ({"activo": activo},), {}), self.consulta.llamadas)
                self.assertIn(("eq", ("user_id", "usuario"), {}), self.consulta.llamadas)

    def test_marcar_y_desmarcar(self):
        self.repo.guardar_marca_habito("usuario", "habito", "2026-01-01", True)
        marca = next(c for c in self.consulta.llamadas if c[0] == "upsert")
        self.assertEqual(marca[1][0]["user_id"], "usuario")
        self.assertTrue(marca[1][0]["completado"])
        self.consulta.llamadas.clear()
        self.consulta.datos = []
        self.repo.guardar_marca_habito("usuario", "habito", "2026-01-01", False)
        self.assertIn(("delete", (), {}), self.consulta.llamadas)
        for columna, valor in (("user_id", "usuario"), ("habito_id", "habito"), ("fecha", "2026-01-01")):
            self.assertIn(("eq", (columna, valor), {}), self.consulta.llamadas)

    def test_cierre_creacion_y_actualizacion(self):
        for logros in ("primero", "actualizado"):
            with self.subTest(logros=logros):
                self.consulta.llamadas.clear()
                self.repo.guardar_cierre("usuario", "2026-01-01", logros, "paso")
                upsert = next(c for c in self.consulta.llamadas if c[0] == "upsert")
                self.assertEqual(upsert[1][0]["logros"], logros)
                self.assertEqual(upsert[1][0]["user_id"], "usuario")
                self.assertEqual(upsert[2]["on_conflict"], "user_id,fecha")

    def test_errores_consulta_se_propagan(self):
        self.db.table.side_effect = RuntimeError("dato_sensible_simulado")
        with self.assertRaises(RuntimeError):
            self.repo.consultar_victorias("usuario", "2026-01-01", "2026-01-02")


class RegresionEstadisticasTest(unittest.TestCase):
    def test_resumen_semanal(self):
        dia = date(2026, 11, 20)
        self.assertEqual(len(periodo_semana(dia)), 7)
        self.assertEqual(contadores([{"completada": True}, {"completada": False}]), (1, 2))
        habitos = [{"id": "a", "activo": True, "dias_semana": [5]}, {"id": "b", "activo": False, "dias_semana": [5]}]
        self.assertEqual(resumen_habitos(habitos, {("a", dia.isoformat())}, dia), (1, 1))


if __name__ == "__main__":
    unittest.main()
