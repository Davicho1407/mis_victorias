"""Registro de usuarios, confirmación por código, recuperación de contraseña y presentación."""
import asyncio
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import flet as ft
from supabase_auth.errors import AuthApiError, AuthWeakPasswordError

import main
import test_errores_datos
from services.autenticacion import ErrorAutenticacion, ServicioAutenticacion
from ui.pantallas.presentacion import PAGINAS, mostrar_presentacion

SESION = SimpleNamespace(access_token="acceso", refresh_token="renovacion", expires_at=None)


def respuesta(usuario="nuevo", sesion=SESION):
    return SimpleNamespace(user=SimpleNamespace(id=usuario), session=sesion)


class ServicioRegistroTest(unittest.TestCase):
    def setUp(self):
        self.db = Mock()
        self.auth = ServicioAutenticacion(self.db)
        self.almacen = Mock(guardar=AsyncMock())

    def categoria(self, corrutina):
        with self.assertRaises(ErrorAutenticacion) as contexto:
            asyncio.run(corrutina)
        return contexto.exception.categoria

    def test_validaciones_antes_de_llamar_a_supabase(self):
        self.assertEqual(self.categoria(self.auth.registrar("sin-arroba", "clave1234", "clave1234")), "correo_invalido")
        self.assertEqual(self.categoria(self.auth.registrar("a@b.co", "corta", "corta")), "clave_corta")
        self.assertEqual(self.categoria(self.auth.registrar("a@b.co", "clave1234", "clave9999")), "claves_distintas")
        self.db.auth.sign_up.assert_not_called()

    def test_registro_con_y_sin_confirmacion_de_correo(self):
        self.db.auth.sign_up.return_value = respuesta(sesion=None)
        self.assertFalse(asyncio.run(self.auth.registrar(" a@b.co ", "clave1234", "clave1234")))
        self.db.auth.sign_up.assert_called_once_with({"email": "a@b.co", "password": "clave1234"})
        self.db.auth.sign_up.return_value = respuesta()
        self.assertTrue(asyncio.run(self.auth.registrar("a@b.co", "clave1234", "clave1234")))
        self.db.auth.sign_out.assert_called_once()  # la sesión del registro no queda a medias

    def test_errores_de_supabase_con_mensaje_claro(self):
        casos = [(AuthApiError("x", 429, "over_email_send_rate_limit"), "limite_correos"),
                 (AuthApiError("x", 422, "signup_disabled"), "registro_cerrado"),
                 (AuthWeakPasswordError("x", 422, ["length"]), "clave_debil")]
        for error, categoria in casos:
            self.db.auth.sign_up.side_effect = error
            self.assertEqual(self.categoria(self.auth.registrar("a@b.co", "clave1234", "clave1234")), categoria)
        self.db.auth.sign_in_with_password.side_effect = AuthApiError("x", 400, "email_not_confirmed")
        self.assertEqual(self.categoria(self.auth.iniciar_y_guardar("a@b.co", "clave1234", self.almacen)),
                         "correo_sin_confirmar")

    def test_confirmar_cuenta_con_codigo_guarda_la_sesion(self):
        self.db.auth.verify_otp.return_value = respuesta()
        usuario, guardada = asyncio.run(self.auth.verificar_y_guardar("a@b.co", "123 456", "signup", self.almacen))
        self.assertEqual((usuario, guardada), ("nuevo", True))
        self.db.auth.verify_otp.assert_called_once_with({"email": "a@b.co", "token": "123456", "type": "signup"})
        self.almacen.guardar.assert_awaited_once_with("acceso", "renovacion")
        self.db.auth.verify_otp.side_effect = AuthApiError("x", 403, "otp_expired")
        self.assertEqual(self.categoria(self.auth.verificar_y_guardar("a@b.co", "999999", "signup", self.almacen)),
                         "codigo_invalido")
        self.assertEqual(self.categoria(self.auth.verificar_y_guardar("a@b.co", "12ab", "signup", self.almacen)),
                         "codigo_invalido")

    def test_recuperar_cambia_la_clave_y_no_gasta_el_codigo_si_es_corta(self):
        self.assertEqual(self.categoria(self.auth.verificar_y_guardar(
            "a@b.co", "123456", "recovery", self.almacen, nueva_clave="corta")), "clave_corta")
        self.db.auth.verify_otp.assert_not_called()
        self.db.auth.verify_otp.return_value = respuesta("yo")
        usuario, _ = asyncio.run(self.auth.verificar_y_guardar(
            "a@b.co", "123456", "recovery", self.almacen, nueva_clave="nueva-clave-1"))
        self.assertEqual(usuario, "yo")
        self.db.auth.update_user.assert_called_once_with({"password": "nueva-clave-1"})
        # Si el servidor rechaza la clave nueva, no queda una sesión a medias.
        self.db.auth.update_user.side_effect = AuthWeakPasswordError("x", 422, ["characters"])
        self.assertEqual(self.categoria(self.auth.verificar_y_guardar(
            "a@b.co", "123456", "recovery", self.almacen, nueva_clave="nueva-clave-1")), "clave_debil")
        self.db.auth.sign_out.assert_called_with({"scope": "local"})
        self.almacen.guardar.assert_awaited_once()  # solo la primera vez


class PresentacionTest(unittest.TestCase):
    def test_paginas_y_destinos(self):
        page = test_errores_datos.Pagina()
        destinos = []
        mostrar_presentacion(page, destinos.append)
        textos = lambda: " ".join(str(c.value) for c in test_errores_datos.recorrer(page.controls[0])
                                  if isinstance(c, ft.Text))  # noqa: E731
        self.assertIn("Bienvenido a Mis Victorias", textos())
        test_errores_datos.accion(page.controls[0], "Saltar").on_click(None)
        self.assertEqual(destinos, ["entrar"])
        for _ in range(len(PAGINAS) - 1):
            test_errores_datos.accion(page.controls[0], "Siguiente").on_click(None)
        self.assertIn("Tu segundo cerebro", textos())
        test_errores_datos.accion(page.controls[0], "Crear mi cuenta").on_click(None)
        self.assertEqual(destinos, ["entrar", "registro"])


class Preferencias:
    def __init__(self, datos=None): self.datos = dict(datos or {})
    async def get(self, clave): return self.datos.get(clave)
    async def set(self, clave, valor): self.datos[clave] = valor; return True


class AccesoInterfazTest(unittest.TestCase):
    """La app real, desde la pantalla de acceso, con Supabase simulado."""

    def abrir(self, preferencias=None):
        self.db = Mock()
        self.repo = Mock()
        self.repo.consultar_victorias.return_value = []
        self.repo.consultar_habitos.return_value = []
        self.repo.consultar_marcas.return_value = set()
        self.page = test_errores_datos.Pagina()
        self.prefs = Preferencias(preferencias if preferencias is not None else {"presentacion.v1": "1"})
        parches = [patch.object(main, "crear_cliente", return_value=self.db),
                   patch.object(main, "Repositorio", return_value=self.repo),
                   patch.object(main.ft, "SharedPreferences", return_value=self.prefs),
                   patch.object(main.AlmacenSesion, "leer_estado", new_callable=AsyncMock, return_value=("ausente", None)),
                   patch.object(main.AlmacenSesion, "guardar", new_callable=AsyncMock),
                   patch.object(main.AlmacenSesion, "eliminar", new_callable=AsyncMock)]
        for parche in parches:
            parche.start()
            self.addCleanup(parche.stop)
        main.main(self.page)

    def elementos(self):
        return list(test_errores_datos.recorrer(self.page.controls[0]))

    def campo(self, etiqueta):
        return next(c for c in self.elementos() if isinstance(c, ft.TextField) and c.label == etiqueta)

    def pulsar(self, texto):
        boton = test_errores_datos.accion(self.elementos(), texto)
        resultado = boton.on_click(SimpleNamespace(control=boton))
        if asyncio.iscoroutine(resultado):
            asyncio.run(resultado)

    def textos(self):
        return " ".join(str(c.value) for c in self.elementos() if isinstance(c, ft.Text))

    def test_primera_vez_muestra_la_presentacion_y_lleva_al_registro(self):
        self.abrir(preferencias={})
        self.assertIn("Bienvenido a Mis Victorias", self.textos())
        for _ in range(len(PAGINAS) - 1):
            self.pulsar("Siguiente")
        with patch("asyncio.create_task", side_effect=lambda c: (c.close(), Mock())[1]):  # marcar como vista va en segundo plano
            self.pulsar("Crear mi cuenta")
        self.assertIn("Crea tu cuenta", self.textos())
        self.assertIsNotNone(self.campo("Repite la contraseña"))

    def test_crear_cuenta_y_confirmar_con_codigo(self):
        self.abrir()
        self.assertIn("¿Qué es Mis Victorias?", [c.content for c in self.elementos() if isinstance(c, ft.TextButton)])
        self.pulsar("Crear cuenta")
        self.campo("Correo electrónico").value = "nueva@correo.com"
        self.campo("Contraseña").value = "clave-segura-1"
        self.campo("Repite la contraseña").value = "clave-segura-1"
        self.db.auth.sign_up.return_value = respuesta(sesion=None)
        self.pulsar("Crear cuenta")
        self.assertIn("Escribe el código que enviamos a nueva@correo.com", self.textos())
        self.assertIn("Revisa tu correo", self.textos())

        self.db.auth.verify_otp.return_value = respuesta("nuevo")
        self.campo("Código del correo").value = "654321"
        self.pulsar("Confirmar y entrar")
        self.db.auth.verify_otp.assert_called_once_with(
            {"email": "nueva@correo.com", "token": "654321", "type": "signup"})
        self.assertIsNotNone(self.page.navigation_bar)  # ya dentro de la app

    def test_error_queda_en_la_misma_pantalla(self):
        self.abrir()
        self.pulsar("Crear cuenta")
        self.campo("Correo electrónico").value = "nueva@correo.com"
        self.campo("Contraseña").value = "clave-segura-1"
        self.campo("Repite la contraseña").value = "otra-clave-22"
        self.pulsar("Crear cuenta")
        self.assertIn("Las contraseñas no coinciden.", self.textos())
        self.assertEqual(self.campo("Correo electrónico").value, "nueva@correo.com")  # no se pierde lo escrito
        self.db.auth.sign_up.assert_not_called()

    def test_recuperar_contrasena_con_codigo(self):
        self.abrir()
        self.pulsar("¿Olvidaste tu contraseña?")
        self.campo("Correo electrónico").value = "yo@correo.com"
        self.pulsar("Enviar código")
        self.db.auth.reset_password_for_email.assert_called_once_with("yo@correo.com")
        self.assertIn("Nueva contraseña", self.textos())

        self.db.auth.verify_otp.return_value = respuesta("yo")
        self.campo("Código del correo").value = "112233"
        self.campo("Nueva contraseña").value = "mi-clave-nueva"
        self.campo("Repite la contraseña").value = "mi-clave-nueva"
        self.pulsar("Cambiar contraseña y entrar")
        self.db.auth.update_user.assert_called_once_with({"password": "mi-clave-nueva"})
        self.assertIsNotNone(self.page.navigation_bar)


if __name__ == "__main__":
    unittest.main()
