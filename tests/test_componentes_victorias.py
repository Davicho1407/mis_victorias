import copy
import asyncio
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import flet as ft
import main
from test_errores_datos import Pagina, recorrer

from ui.componentes_victorias import crear_tarjeta_victoria


class TarjetaVictoriaTest(unittest.TestCase):
    def test_estados_texto_largo_y_entrada_sin_cambios(self):
        for completada, principal in ((False, False), (True, True)):
            with self.subTest(completada=completada, principal=principal):
                datos = {
                    "item_id": "victoria-1", "titulo": "Victoria larga " * 30,
                    "categoria": "Personal", "completada": completada,
                    "principal": principal,
                }
                original = copy.deepcopy(datos)
                tarjeta = crear_tarjeta_victoria(**datos, al_cambiar_estado=Mock(),
                                                  al_cambiar_prioridad=Mock())
                titulo, casilla, area, boton = tarjeta.content.controls
                self.assertEqual(titulo.value, datos["titulo"])
                self.assertEqual(casilla.value, completada)
                self.assertEqual(area.value, "Área: Personal")
                self.assertEqual(boton.content, "★ Principal" if principal else "☆ Priorizar")
                self.assertEqual(datos, original)

    def test_eventos_mantienen_identificador_y_valor_de_cada_tarjeta(self):
        estado, prioridad = Mock(), Mock()
        tarjetas = [
            crear_tarjeta_victoria(identificador, "titulo", "area", completada,
                                   principal, estado, prioridad)
            for identificador, completada, principal in [
                ("primera", False, False), ("segunda", True, True)
            ]
        ]
        for tarjeta, valor in zip(tarjetas, (True, False), strict=True):
            casilla, boton = tarjeta.content.controls[1], tarjeta.content.controls[3]
            casilla.on_change(SimpleNamespace(control=SimpleNamespace(value=valor)))
            boton.on_click(SimpleNamespace())
        self.assertEqual(estado.call_args_list[0].args, ("primera", True))
        self.assertEqual(estado.call_args_list[1].args, ("segunda", False))
        self.assertEqual(prioridad.call_args_list[0].args, ("primera", True))
        self.assertEqual(prioridad.call_args_list[1].args, ("segunda", False))


class IntegracionVictoriaTest(unittest.TestCase):
    def test_eventos_de_tarjeta_y_mensajes_del_controlador(self):
        db, repo, page = Mock(), Mock(), Pagina()
        db.auth.sign_in_with_password.return_value = SimpleNamespace(user=SimpleNamespace(id="usuario"), session=SimpleNamespace(access_token="a", refresh_token="r"))
        repo.consultar_victorias.return_value = [{"id": "v1", "titulo": "Victoria", "categoria": "Personal", "es_prioridad": False, "completada": False}]
        repo.consultar_habitos.return_value = []
        repo.consultar_marcas.return_value = set()
        repo.consultar_cierre.return_value = {}

        def controles():
            # Incluye los avisos emergentes mostrados en el último redibujado.
            return list(recorrer(page.controls[0])) + [x for d in page.emergentes for x in recorrer(d)]

        def buscar(tipo, **atributos):
            return next(c for c in controles() if isinstance(c, tipo) and all(getattr(c, k, None) == v for k, v in atributos.items()))

        def textos():
            return " ".join(str(c.value) for c in controles() if isinstance(c, ft.Text))

        with patch.object(main, "crear_cliente", return_value=db), patch.object(main, "Repositorio", return_value=repo), patch.object(main.AlmacenSesion, "leer_estado", new_callable=AsyncMock, return_value=("ausente", None)), patch.object(main.AlmacenSesion, "guardar", new_callable=AsyncMock):
            main.main(page)
            buscar(ft.TextField, label="Correo electrónico").value = "a@example.invalid"
            buscar(ft.TextField, label="Contraseña").value = "clave"
            boton = buscar(ft.Button, content="Iniciar sesión")
            asyncio.run(boton.on_click(SimpleNamespace(control=boton)))
            buscar(ft.Checkbox, label="Marcar como completada").on_change(SimpleNamespace(control=SimpleNamespace(value=True)))
            repo.actualizar_estado_victoria.assert_called_once_with(usuario_id="usuario", victoria_id="v1", completada=True)
            self.assertIn("Victoria guardada en Supabase.", textos())
            buscar(ft.Button, content="☆ Priorizar").on_click(None)
            self.assertEqual(repo.actualizar_prioridad_victoria.call_args.kwargs["victoria_id"], "v1")
            self.assertIn("Prioridad actualizada correctamente.", textos())
            repo.actualizar_estado_victoria.side_effect = RuntimeError("detalle privado")
            buscar(ft.Checkbox, label="Marcar como completada").on_change(SimpleNamespace(control=SimpleNamespace(value=False)))
            self.assertIn("No se pudo actualizar la victoria.", textos())
            self.assertNotIn("detalle privado", textos())


if __name__ == "__main__":
    unittest.main()
