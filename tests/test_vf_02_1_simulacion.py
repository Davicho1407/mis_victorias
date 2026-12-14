"""Comprobaciones locales: datos ficticios en SQLite, sin acceso a Supabase."""

import copy
import sqlite3
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ARCHIVO_SQL = Path(__file__).resolve().parent.parent / "docs" / "VF_02_1_SIMULACION_SOLO_LECTURA.sql"


def simular(filas, hoy):
    """Representa el predicado SQL en SQLite con una fecha de corte fija."""
    db = sqlite3.connect(":memory:")
    db.execute("CREATE TABLE victorias (usuario TEXT, fecha TEXT)")
    db.executemany("INSERT INTO victorias VALUES (?, ?)", filas)
    # Se protege la consulta y la repetición; solo la preparación de datos es escritura local.
    db.execute("PRAGMA query_only = ON")
    consulta = "SELECT usuario, fecha FROM victorias WHERE fecha < ? ORDER BY usuario, fecha"
    inicio = (hoy - timedelta(days=29)).isoformat()
    primero = db.execute(consulta, (inicio,)).fetchall()
    segundo = db.execute(consulta, (inicio,)).fetchall()
    restantes = db.execute("SELECT usuario, fecha FROM victorias ORDER BY usuario, fecha").fetchall()
    db.close()
    return primero, segundo, restantes


class RetencionTest(unittest.TestCase):
    def test_limites_usuarios_y_repeticion(self):
        hoy = date(2026, 11, 27)
        filas = [("a", d.isoformat()) for d in (hoy, hoy-timedelta(days=1), hoy-timedelta(days=29), hoy-timedelta(days=30), hoy-timedelta(days=60), hoy+timedelta(days=1))]
        filas.append(("b", (hoy-timedelta(days=30)).isoformat()))
        copia = copy.deepcopy(filas)
        a, b, despues = simular(filas, hoy)
        self.assertEqual(a, [("a", "2026-09-28"), ("a", "2026-10-28"), ("b", "2026-10-28")])
        self.assertEqual(a, b)
        self.assertEqual(despues, sorted(copia))
        self.assertEqual(filas, copia)

    def test_mes_ano_y_bisiesto(self):
        for hoy, inicio in [(date(2026, 3, 1), date(2026, 1, 31)), (date(2026, 1, 5), date(2025, 12, 7)), (date(2024, 3, 29), date(2024, 2, 29))]:
            with self.subTest(hoy=hoy):
                filas = [("a", inicio.isoformat()), ("a", (inicio-timedelta(days=1)).isoformat())]
                candidatos, repetidos, despues = simular(filas, hoy)
                self.assertEqual(candidatos, [("a", (inicio-timedelta(days=1)).isoformat())])
                self.assertEqual(candidatos, repetidos)
                self.assertEqual(despues, sorted(filas))

    def test_fecha_local_difiere_de_utc(self):
        instante = datetime(2026, 11, 27, 2, tzinfo=timezone.utc)
        # Ecuador continental (Guayaquil) es UTC-05:00 para este instante de prueba.
        local = instante.astimezone(timezone(timedelta(hours=-5))).date()
        self.assertEqual(local, date(2026, 11, 26))
        self.assertNotEqual(local, instante.date())
        filas = [("a", "2026-10-28"), ("a", "2026-10-27")]
        candidatos, repetidos, despues = simular(filas, local)
        self.assertEqual(candidatos, [("a", "2026-10-27")])
        self.assertEqual(candidatos, repetidos)
        self.assertEqual(despues, sorted(filas))

    @unittest.skipUnless(ARCHIVO_SQL.is_file(),
                         "Falta docs/VF_02_1_SIMULACION_SOLO_LECTURA.sql; recuperarlo para validar que solo contiene consultas.")
    def test_archivo_sql_solo_consultas(self):
        sql = ARCHIVO_SQL.read_text(encoding="utf-8")
        lineas = [line for line in sql.splitlines() if not line.lstrip().startswith("--")]
        sentencias = [s.strip() for s in "\n".join(lineas).split(";") if s.strip()]
        self.assertEqual(len(sentencias), 5)
        for sentencia in sentencias:
            self.assertTrue(sentencia.upper().startswith("WITH "))
            for palabra in ("DELETE", "UPDATE", "INSERT", "TRUNCATE", "CREATE", "ALTER", "DROP"):
                self.assertNotIn(palabra, sentencia.upper())


if __name__ == "__main__":
    unittest.main()
