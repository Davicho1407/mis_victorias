from logica import fecha_hoy
import copy
import unittest
from datetime import date
from types import SimpleNamespace
from unittest.mock import Mock, call

import flet as ft

import test_errores_datos
from ui.componentes_habitos import crear_tarjeta_habito_gestion, crear_tarjeta_habito_hoy


class TarjetasHabitosTest(unittest.TestCase):
    def test_hoy_estados_nombres_y_eventos_independientes(self):
        callback = Mock()
        datos = [
            {"habito_id": "a", "nombre": "Nombre largo " * 30, "categoria": "Personal", "completado": False},
            {"habito_id": "b", "nombre": "Otro", "categoria": "Estudio", "completado": True},
        ]
        originales = copy.deepcopy(datos)
        tarjetas = [crear_tarjeta_habito_hoy(**d, al_cambiar=callback) for d in datos]
        for i, tarjeta in enumerate(tarjetas):
            casilla, categoria = tarjeta.content.controls
            self.assertIsInstance(casilla, ft.Checkbox)
            self.assertEqual(casilla.label, datos[i]["nombre"])
            self.assertEqual(casilla.value, datos[i]["completado"])
            self.assertEqual(categoria.value, datos[i]["categoria"])
            casilla.on_change(SimpleNamespace(control=SimpleNamespace(value=not datos[i]["completado"])))
        self.assertEqual(callback.call_args_list, [call("a", True), call("b", False)])
        self.assertEqual(datos, originales)

    def test_gestion_activo_pausado_dias_y_callbacks(self):
        callback = Mock()
        datos = [
            {"habito_id": "a", "nombre": "Nombre " * 40, "categoria": "Personal", "dias": "Lun, Mié", "activo": True},
            {"habito_id": "b", "nombre": "Otro", "categoria": "Estudio", "dias": "Vie", "activo": False},
        ]
        originales = copy.deepcopy(datos)
        for d in datos:
            titulo, detalle, estado, boton = crear_tarjeta_habito_gestion(**d, al_cambiar=callback).content.controls
            self.assertEqual(titulo.value, d["nombre"])
            self.assertEqual(detalle.value, f"{d['categoria']} · {d['dias']}")
            self.assertEqual(estado.value, "Activo" if d["activo"] else "Pausado")
            self.assertEqual(boton.content, "Pausar" if d["activo"] else "Reactivar")
            boton.on_click(None)
        self.assertEqual(callback.call_args_list, [call("a", False), call("b", True)])
        self.assertEqual(datos, originales)

    def test_integracion_marcas_pausa_reactivacion_y_error(self):
        caso = test_errores_datos.InterfazTest(methodName="runTest")
        caso.setUp()
        self.addCleanup(caso.doCleanups)
        caso.repo.consultar_habitos.return_value = [
            {"id": "a", "nombre": "Hábito A", "categoria": "Personal", "dias_semana": [fecha_hoy().isoweekday()], "activo": True},
            {"id": "b", "nombre": "Hábito B", "categoria": "Estudio", "dias_semana": [1, 3], "activo": False},
        ]
        caso.boton("Actualizar pantalla").on_click(None)
        caso.buscar(ft.Checkbox, label="Hábito A").on_change(SimpleNamespace(control=SimpleNamespace(value=True)))
        self.assertEqual(caso.repo.guardar_marca_habito.call_args.kwargs["habito_id"], "a")
        self.assertIn("Hábito completado correctamente.", caso.textos())
        caso.page.navigation_bar.on_change(SimpleNamespace(control=SimpleNamespace(selected_index=2)))
        caso.repo.actualizar_activo_habito.return_value = {"activo": False}
        caso.boton("Pausar").on_click(None)
        self.assertEqual(caso.repo.actualizar_activo_habito.call_args.kwargs["habito_id"], "a")
        self.assertIn("Hábito pausado correctamente.", caso.textos())
        caso.repo.actualizar_activo_habito.return_value = {"activo": True}
        caso.boton("Reactivar").on_click(None)
        self.assertEqual(caso.repo.actualizar_activo_habito.call_args.kwargs["habito_id"], "b")
        self.assertIn("Hábito reactivado correctamente.", caso.textos())
        caso.repo.actualizar_activo_habito.side_effect = RuntimeError("detalle privado")
        caso.boton("Pausar").on_click(None)
        self.assertIn("No se pudo cambiar el hábito.", caso.textos())
        self.assertNotIn("detalle privado", caso.textos())


if __name__ == "__main__":
    unittest.main()
