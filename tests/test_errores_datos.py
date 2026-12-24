from logica import fecha_hoy
import asyncio
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import flet as ft
import httpx
from postgrest.exceptions import APIError

import main
from services.errores_datos import (
    ErrorValidacionDatos, LimitePrioridades, RegistroNoEncontrado,
    mensaje_error_datos,
)
from services.repositorio import Repositorio


SECRETO = "dato_sensible_simulado"


class Pagina:
    def __init__(self):
        self.services = []
        self.emergentes = []

    def clean(self):
        self.controls = []
        self.emergentes = []  # avisos emergentes mostrados desde el último redibujado

    def show_dialog(self, dialogo):
        self.emergentes.append(dialogo)

    def pop_dialog(self):
        if self.emergentes:
            self.emergentes.pop()

    def add(self, control):
        self.controls.append(control)

    def update(self):
        pass

    def run_task(self, handler):
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            return asyncio.run(handler())
        self.pending = loop.create_task(handler())
        return self.pending


def recorrer(control):
    yield control
    for hijo in getattr(control, "controls", []) or []:
        yield from recorrer(hijo)
    contenido = getattr(control, "content", None)
    if contenido is not None and not isinstance(contenido, str):
        yield from recorrer(contenido)
    for item in getattr(control, "items", None) or []:  # menú de la barra superior
        yield from recorrer(item)
    for accion_ in getattr(control, "actions", None) or []:  # botones de una ventana
        yield from recorrer(accion_)


def accion(raiz_o_elementos, texto):
    """Botón con ese texto, icono con ese tooltip u opción de menú con ese texto."""
    elementos = raiz_o_elementos if isinstance(raiz_o_elementos, list) else list(recorrer(raiz_o_elementos))
    for c in elementos:
        if isinstance(c, (ft.Button, ft.TextButton, ft.PopupMenuItem)) and c.content == texto:
            return c
        if isinstance(c, ft.IconButton) and c.tooltip == texto:
            return c
    raise StopIteration(texto)


class MensajesTest(unittest.TestCase):
    def test_categorias_y_ausencia_de_detalles(self):
        solicitud = httpx.Request("GET", "https://example.invalid")
        casos = [
            (httpx.ConnectError(SECRETO, request=solicitud), "conectar"),
            (APIError({"code": "42501", "message": SECRETO}), "autorización"),
            (APIError({"code": "23514", "message": SECRETO}), "no son válidos"),
            (ErrorValidacionDatos(SECRETO), "no son válidos"),
            (RegistroNoEncontrado(SECRETO), "No se encontró"),
            (LimitePrioridades(SECRETO), "3 prioridades"),
            (ValueError(SECRETO), "operación"),
            (RuntimeError(SECRETO), "operación"),
        ]
        for error, esperado in casos:
            with self.subTest(tipo=type(error).__name__):
                mensaje = mensaje_error_datos(error, "No se pudo completar la operación.")
                self.assertIn(esperado, mensaje)
                self.assertNotIn(SECRETO, mensaje)

    def test_repositorio_consulta_filtro_y_validaciones(self):
        cliente = Mock()
        consulta = cliente.table.return_value
        consulta.select.return_value.eq.return_value.gte.return_value.lte.return_value.order.return_value.execute.return_value.data = [{"id": "id-ficticio"}]
        repo = Repositorio(cliente)
        self.assertEqual(repo.consultar_victorias("usuario", "2026-01-01", "2026-01-02"), [{"id": "id-ficticio"}])
        consulta.select.return_value.eq.assert_called_once_with("user_id", "usuario")
        with self.assertRaises(ErrorValidacionDatos):
            repo.crear_victoria("usuario", "2026-01-01", "  ", "Personal")
        with patch.object(repo, "consultar_victorias", return_value=[]):
            with self.assertRaises(RegistroNoEncontrado):
                repo.actualizar_prioridad_victoria("usuario", "id", "2026-01-01", True)


class InterfazTest(unittest.TestCase):
    def setUp(self):
        self.db = Mock()
        self.db.auth.sign_in_with_password.return_value = SimpleNamespace(user=SimpleNamespace(id="usuario"), session=SimpleNamespace(access_token="a", refresh_token="r"))
        self.repo = Mock()
        self.repo.consultar_victorias.return_value = []
        self.repo.consultar_habitos.return_value = []
        self.repo.consultar_marcas.return_value = set()
        self.repo.consultar_cierre.return_value = {}
        self.page = Pagina()
        patches = [patch.object(main, "crear_cliente", return_value=self.db), patch.object(main, "Repositorio", return_value=self.repo), patch.object(main.AlmacenSesion, "leer_estado", new_callable=AsyncMock, return_value=("ausente", None)), patch.object(main.AlmacenSesion, "guardar", new_callable=AsyncMock), patch.object(main.AlmacenSesion, "eliminar", new_callable=AsyncMock)]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        main.main(self.page)
        self.buscar(ft.TextField, label="Correo electrónico").value = "a@example.invalid"
        self.buscar(ft.TextField, label="Contraseña").value = "clave-ficticia"
        self.entrar()

    def entrar(self):
        boton = self.boton("Iniciar sesión")
        asyncio.run(boton.on_click(SimpleNamespace(control=boton)))

    def cerrar(self):
        boton = self.boton("Cerrar sesión")
        asyncio.run(boton.on_click(SimpleNamespace(control=boton)))

    def nueva_victoria(self):
        """Abre la ventana "Nueva victoria" con el botón flotante de Inicio."""
        self.page.floating_action_button.on_click(None)

    def habito(self, nombre):
        """Círculo de un hábito en Inicio (se toca para marcar o desmarcar)."""
        return self.buscar(ft.IconButton, tooltip=nombre)

    def elementos(self):
        emergentes = [x for d in getattr(self.page, "emergentes", []) for x in recorrer(d)]
        return list(recorrer(self.page.controls[0])) + emergentes

    def buscar(self, tipo, **atributos):
        return next(c for c in self.elementos() if isinstance(c, tipo) and all(getattr(c, k, None) == v for k, v in atributos.items()))

    def boton(self, texto):
        return accion(self.elementos(), texto)

    def textos(self):
        return " ".join(str(c.value) for c in self.elementos() if isinstance(c, ft.Text))

    def test_crear_victoria_fallida_no_muestra_exito(self):
        self.repo.crear_victoria.side_effect = RuntimeError(SECRETO)
        self.nueva_victoria()
        self.buscar(ft.TextField, label="Resultado concreto").value = "Una victoria"
        self.boton("Añadir victoria").on_click(None)
        self.assertIn("No se pudo guardar la victoria.", self.textos())
        self.assertNotIn(SECRETO, self.textos())
        self.assertNotIn("guardada.", self.textos())

    def test_guardar_cierre_fallido_conserva_borrador(self):
        self.repo.guardar_cierre.side_effect = RuntimeError(SECRETO)
        self.buscar(ft.TextField, label="¿Qué conseguí hoy?").value = "Logro escrito"
        self.buscar(ft.TextField, label="¿Qué voy a mejorar mañana?").value = "Siguiente paso"
        self.boton("Guardar reflexión").on_click(None)
        self.assertEqual(self.buscar(ft.TextField, label="¿Qué conseguí hoy?").value, "Logro escrito")
        self.assertEqual(self.buscar(ft.TextField, label="¿Qué voy a mejorar mañana?").value, "Siguiente paso")
        self.assertIn("No se pudo guardar el cierre diario.", self.textos())
        self.assertNotIn(SECRETO, self.textos())

    def test_borrador_se_limpia_al_cerrar_sesion(self):
        self.repo.guardar_cierre.side_effect = RuntimeError(SECRETO)
        self.buscar(ft.TextField, label="¿Qué conseguí hoy?").value = "Borrador privado"
        self.boton("Guardar reflexión").on_click(None)
        self.cerrar()
        self.buscar(ft.TextField, label="Correo electrónico").value = "otro@example.invalid"
        self.buscar(ft.TextField, label="Contraseña").value = "clave-ficticia"
        self.entrar()
        self.assertEqual(self.buscar(ft.TextField, label="¿Qué conseguí hoy?").value, "")

    def test_error_carga_no_expone_detalles(self):
        self.repo.consultar_victorias.side_effect = RuntimeError(SECRETO)
        self.boton("Actualizar pantalla").on_click(None)
        self.assertIn("No se pudieron cargar los datos.", self.textos())
        self.assertNotIn(SECRETO, self.textos())
        self.assertNotIn("RuntimeError", self.textos())

    def test_prioridad_fallida_no_muestra_exito(self):
        self.repo.consultar_victorias.return_value = [{"id": "id", "titulo": "Tarea", "categoria": "Personal", "es_prioridad": False, "completada": False}]
        self.repo.actualizar_prioridad_victoria.side_effect = RuntimeError(SECRETO)
        self.boton("Actualizar pantalla").on_click(None)
        self.boton("☆ Priorizar").on_click(None)
        self.assertIn("No se pudo cambiar la prioridad.", self.textos())
        self.assertNotIn("Prioridad actualizada correctamente.", self.textos())
        self.assertNotIn(SECRETO, self.textos())

    def test_habito_fallido_no_muestra_exito(self):
        from datetime import date
        self.repo.consultar_habitos.return_value = [{"id": "id", "nombre": "Hábito", "categoria": "Personal", "dias_semana": [fecha_hoy().isoweekday()], "activo": True}]
        self.repo.guardar_marca_habito.side_effect = RuntimeError(SECRETO)
        self.boton("Actualizar pantalla").on_click(None)
        self.habito("Hábito").on_click(None)
        self.assertIn("No se pudo actualizar el hábito.", self.textos())
        self.assertNotIn("Hábito completado correctamente.", self.textos())
        self.assertNotIn(SECRETO, self.textos())


if __name__ == "__main__":
    unittest.main()
