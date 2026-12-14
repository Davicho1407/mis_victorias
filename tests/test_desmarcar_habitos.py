from logica import fecha_hoy
import unittest
from datetime import date
from types import SimpleNamespace

import flet as ft
import httpx
from postgrest.exceptions import APIError

from logica import resumen_habitos
from services.errores_datos import mensaje_error_datos
from services.repositorio import Repositorio
import test_errores_datos


USUARIO = "usuario"
HABITO = "habito"
FECHA = "2026-11-20"
OBJETIVO = (USUARIO, HABITO, FECHA)
SECRETO = "secreto_simulado"


class ClienteFalso:
    def __init__(self, registros=()):
        self.registros = set(registros)
        self.operaciones = []
        self.error_delete = None
        self.error_select = None
        self.no_eliminar = False
        self.data_invalida = False

    def table(self, tabla):
        assert tabla == "habito_registros"
        return ConsultaFalsa(self)


class ConsultaFalsa:
    def __init__(self, cliente):
        self.cliente = cliente
        self.filtros = {}
        self.tipo = None

    def delete(self):
        self.tipo = "delete"
        return self

    def select(self, columnas):
        if self.tipo is None:
            self.tipo = "select"
        return self

    def upsert(self, datos, **kwargs):
        self.tipo = "upsert"
        self.datos = datos
        return self

    def eq(self, campo, valor):
        self.filtros[campo] = valor
        return self

    def limit(self, valor):
        return self

    def execute(self):
        self.cliente.operaciones.append((self.tipo, dict(self.filtros)))
        if self.tipo == "upsert":
            d = self.datos
            self.cliente.registros.add((d["user_id"], d["habito_id"], d["fecha"]))
            return SimpleNamespace(data=[d])
        clave = tuple(self.filtros[k] for k in ("user_id", "habito_id", "fecha"))
        if self.tipo == "delete":
            if self.cliente.error_delete:
                raise self.cliente.error_delete
            if not self.cliente.no_eliminar:
                self.cliente.registros.discard(clave)
            return SimpleNamespace(data=[])
        if self.cliente.error_select:
            raise self.cliente.error_select
        if self.cliente.data_invalida:
            return SimpleNamespace(data=None)
        return SimpleNamespace(data=[{"habito_id": clave[1]}] if clave in self.cliente.registros else [])


class DesmarcarTest(unittest.TestCase):
    def setUp(self):
        self.otros = {("otro", HABITO, FECHA), (USUARIO, HABITO, "2026-11-21"), (USUARIO, "otro-habito", FECHA)}
        self.cliente = ClienteFalso(self.otros | {OBJETIVO})
        self.repo = Repositorio(self.cliente)

    def desmarcar(self):
        self.repo.guardar_marca_habito(USUARIO, HABITO, FECHA, False)

    def test_eliminacion_y_filtros_en_ambas_operaciones(self):
        self.desmarcar()
        self.assertEqual(self.cliente.registros, self.otros)
        filtros = {"user_id": USUARIO, "habito_id": HABITO, "fecha": FECHA}
        self.assertEqual(self.cliente.operaciones, [("delete", filtros), ("select", filtros)])

    def test_ausente_es_idempotente(self):
        self.cliente.registros.remove(OBJETIVO)
        self.desmarcar()
        self.assertEqual(self.cliente.registros, self.otros)
        self.assertEqual([o[0] for o in self.cliente.operaciones], ["delete", "select"])

    def test_marca_permanece_es_error(self):
        self.cliente.no_eliminar = True
        with self.assertRaises(RuntimeError):
            self.desmarcar()
        self.assertIn(OBJETIVO, self.cliente.registros)

    def test_error_red_delete(self):
        self.cliente.error_delete = httpx.ConnectError(SECRETO, request=httpx.Request("DELETE", "https://example.invalid"))
        with self.assertRaises(httpx.ConnectError) as resultado:
            self.desmarcar()
        self.assertIn(OBJETIVO, self.cliente.registros)
        self.assertEqual([o[0] for o in self.cliente.operaciones], ["delete"])
        self.assertNotIn(SECRETO, mensaje_error_datos(resultado.exception, "Error"))

    def test_error_verificacion(self):
        self.cliente.error_select = httpx.ConnectError(SECRETO, request=httpx.Request("GET", "https://example.invalid"))
        with self.assertRaises(httpx.ConnectError):
            self.desmarcar()
        self.assertNotIn(OBJETIVO, self.cliente.registros)

    def test_error_permisos(self):
        self.cliente.error_delete = APIError({"code": "42501", "message": SECRETO})
        with self.assertRaises(APIError) as resultado:
            self.desmarcar()
        self.assertIn("autorización", mensaje_error_datos(resultado.exception, "Error"))
        self.assertIn(OBJETIVO, self.cliente.registros)

    def test_error_permisos_verificacion(self):
        self.cliente.error_select = APIError({"code": "42501", "message": SECRETO})
        with self.assertRaises(APIError) as resultado:
            self.desmarcar()
        self.assertIn("autorización", mensaje_error_datos(resultado.exception, "Error"))
        self.assertNotIn(SECRETO, mensaje_error_datos(resultado.exception, "Error"))

    def test_respuesta_invalida_no_confirma(self):
        self.cliente.data_invalida = True
        with self.assertRaises(RuntimeError):
            self.desmarcar()

    def test_marcar_upsert_y_contador(self):
        self.desmarcar()
        habitos = [{"id": HABITO, "activo": True, "dias_semana": [5]}]
        self.assertEqual(resumen_habitos(habitos, set(), date.fromisoformat(FECHA)), (0, 1))
        self.repo.guardar_marca_habito(USUARIO, HABITO, FECHA, True)
        marcas = {(h, f) for u, h, f in self.cliente.registros if u == USUARIO}
        self.assertEqual(resumen_habitos(habitos, marcas, date.fromisoformat(FECHA)), (1, 1))

    def test_interfaz_desmarcado_exitoso_actualiza_contador(self):
        caso = test_errores_datos.InterfazTest(methodName="runTest")
        caso.setUp()
        self.addCleanup(caso.doCleanups)
        hoy = fecha_hoy().isoformat()
        cliente = ClienteFalso({("usuario", "id", hoy)})
        caso.repo.guardar_marca_habito.side_effect = Repositorio(cliente).guardar_marca_habito
        caso.repo.consultar_habitos.return_value = [{"id": "id", "nombre": "Hábito", "categoria": "Personal", "dias_semana": [fecha_hoy().isoweekday()], "activo": True}]
        caso.repo.consultar_marcas.side_effect = lambda *_: {(h, f) for u, h, f in cliente.registros if u == "usuario"}
        caso.boton("Actualizar pantalla").on_click(None)
        self.assertIn("Hábitos programados hoy · 1/1", caso.textos())
        caso.buscar(ft.Checkbox, label="Hábito").on_change(SimpleNamespace(control=SimpleNamespace(value=False)))
        self.assertIn("Marca del hábito eliminada.", caso.textos())
        self.assertIn("Hábitos programados hoy · 0/1", caso.textos())
        self.assertFalse(caso.buscar(ft.Checkbox, label="Hábito").value)


if __name__ == "__main__":
    unittest.main()
