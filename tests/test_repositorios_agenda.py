import unittest
from datetime import date, datetime, timezone
from types import SimpleNamespace

from services.errores_datos import ErrorValidacionDatos, RegistroNoEncontradoOperacion
from services.repositorio_tareas import RepositorioTareas
from services.repositorio_eventos import RepositorioEventos, convertir_instante


class ClienteFalso:
    def __init__(self):
        self.filas = {"tareas": [], "eventos": []}
        self.operaciones = []

    def table(self, tabla):
        return Consulta(self, tabla)


class Consulta:
    def __init__(self, db, tabla):
        self.db, self.tabla, self.filtros = db, tabla, {}
        self.accion, self.datos = "select", None
        self.comparaciones = []
        self.limites = None

    def select(self, *_): return self
    def order(self, *_): return self
    def eq(self, k, v): self.filtros[k] = v; return self
    def lt(self, k, v): self.comparaciones.append((k, "lt", v)); return self
    def gt(self, k, v): self.comparaciones.append((k, "gt", v)); return self
    def gte(self, k, v): self.comparaciones.append((k, "gte", v)); return self
    def is_(self, k, v): self.filtros[k] = None; return self
    def range(self, inicio, fin): self.limites = (inicio, fin); return self
    def insert(self, datos): self.accion, self.datos = "insert", datos; return self
    def update(self, datos): self.accion, self.datos = "update", datos; return self
    def delete(self): self.accion = "delete"; return self

    def execute(self):
        self.db.operaciones.append((self.tabla, self.accion, dict(self.filtros), self.datos))
        self.db.ultima_consulta = (list(self.comparaciones), self.limites)
        if self.accion == "insert":
            fila = dict(self.datos, id="id-1", created_at="2026-01-01T00:00:00+00:00")
            if self.tabla == "tareas": fila.update(completada=False, completada_en=None)
            self.db.filas[self.tabla].append(fila)
            return SimpleNamespace(data=[dict(fila)])
        filas = [f for f in self.db.filas[self.tabla] if all(f.get(k) == v for k, v in self.filtros.items())]
        for k, op, valor in self.comparaciones:
            filas = [f for f in filas if f.get(k) is not None and ((op == "lt" and f[k] < valor) or (op == "gt" and f[k] > valor) or (op == "gte" and f[k] >= valor))]
        if self.accion == "update":
            for f in filas: f.update(self.datos)
        if self.accion == "delete":
            for f in filas: self.db.filas[self.tabla].remove(f)
        if self.limites is not None:
            filas = filas[self.limites[0]:self.limites[1] + 1]
        return SimpleNamespace(data=[dict(f) for f in filas])


class AgendaRepositorioTest(unittest.TestCase):
    def setUp(self):
        self.db = ClienteFalso()
        self.tareas = RepositorioTareas(self.db)
        self.eventos = RepositorioEventos(self.db)

    def test_crud_tareas_y_filtros(self):
        self.tareas.crear("u1", " Tarea ", "Detalle", "2026-11-27", "alta")
        self.assertEqual(len(self.tareas.del_dia("u1", date(2026, 11, 27))[0]), 1)
        self.assertEqual(self.tareas.consultar("u2"), ([], False))
        self.tareas.editar("u1", "id-1", "Cambio", "Nuevo", None, "baja")
        self.tareas.completar("u1", "id-1", True)
        datos = self.db.operaciones[-1][3]
        self.assertTrue(datos["completada"])
        self.assertIsNotNone(datos["completada_en"])
        self.tareas.completar("u1", "id-1", False)
        self.assertIsNone(self.db.operaciones[-1][3]["completada_en"])
        self.assertEqual(self.tareas.vencidas("u1", date(2026, 11, 28)), ([], False))
        with self.assertRaises(RegistroNoEncontradoOperacion): self.tareas.eliminar("u2", "id-1")
        self.tareas.eliminar("u1", "id-1")
        self.assertEqual(self.db.operaciones[-1][2], {"id": "id-1", "user_id": "u1"})

    def test_validacion_y_eventos(self):
        for titulo, prioridad in ((" ", "normal"), ("x" * 161, "normal"), ("T", "urgente")):
            with self.assertRaises(ErrorValidacionDatos): self.tareas.crear("u1", titulo, "", None, prioridad)
        with self.assertRaises(ErrorValidacionDatos): self.eventos.crear("u1", "E", "2026-11-27T10:00", "2026-11-27T09:00", "", "")
        self.eventos.crear("u1", "E", "2026-11-27T10:00", None, "Casa", "Nota")
        self.assertEqual(convertir_instante("2026-11-27T10:00"), datetime(2026, 11, 27, 15, tzinfo=timezone.utc))
        self.assertEqual(len(self.eventos.del_dia("u1", date(2026, 11, 27))[0]), 1)
        self.eventos.editar("u1", "id-1", "Otro", "2026-11-27T11:00", None, "", "")
        with self.assertRaises(RegistroNoEncontradoOperacion): self.eventos.eliminar("u2", "id-1")
        self.eventos.eliminar("u1", "id-1")

    def test_filtros_y_paginacion_servidor(self):
        self.db.filas["tareas"] = [dict(id=str(i), user_id="u1", fecha_objetivo="2026-11-27", completada=False) for i in range(101)]
        filas, mas = self.tareas.consultar("u1", fecha=date(2026, 11, 27), estado=False)
        self.assertEqual(len(filas), 50)
        self.assertTrue(mas)
        self.assertEqual(self.db.ultima_consulta[1], (0, 50))
        self.assertEqual(self.db.operaciones[-1][2], {"user_id": "u1", "fecha_objetivo": "2026-11-27", "completada": False})
        segunda, mas = self.tareas.consultar("u1", fecha=date(2026, 11, 27), pagina=1)
        self.assertEqual(len(segunda), 50)
        self.assertTrue(mas)
        self.assertEqual(self.db.ultima_consulta[1], (50, 100))

    def test_limites_utc_eventos_y_fin_opcional(self):
        self.eventos.crear("u1", "Evento", "2026-11-30T23:30", None, "", "")
        filas, _ = self.eventos.del_dia("u1", date(2026, 11, 30))
        self.assertEqual(len(filas), 1)
        self.assertEqual(self.db.ultima_consulta[0], [
            ("inicio", "gte", "2026-11-30T05:00:00+00:00"),
            ("inicio", "lt", "2026-12-01T05:00:00+00:00"),
        ])
        self.assertIsNone(filas[0]["fin"])


if __name__ == "__main__": unittest.main()
