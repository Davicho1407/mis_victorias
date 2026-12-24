"""Campana «Lo que necesita tu atención» y resumen de la mañana."""
import asyncio
import json
import unittest
from datetime import date, datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import flet as ft
import flet_notifications as ftn

import test_errores_datos
from logica import ZONA
from services import atencion as modulo_atencion
from services.atencion import AGENDA, APRENDER, HABITOS, Atencion, cantidad, componer_resumen, recopilar
from services.resumen_manana import CARGA_AGENDA, ID_BASE, ResumenManana

HOY = date(2026, 12, 23)  # miércoles
AHORA = datetime(2026, 12, 23, 9, 0, tzinfo=ZONA).astimezone(timezone.utc)


def local(dia, hora, minuto=0):
    return datetime(dia.year, dia.month, dia.day, hora, minuto, tzinfo=ZONA).isoformat()


def contexto(vencidas=(), de_hoy=(), eventos=(), habitos=(), marcas=(), tarjetas=(), sesion=None):
    tareas = Mock()

    def consultar(usuario, **filtros):
        return (list(vencidas), False) if "antes" in filtros else (list(de_hoy), False)
    tareas.consultar.side_effect = consultar
    repo_eventos = Mock()
    repo_eventos.del_dia.return_value = (list(eventos), False)
    repo = Mock()
    repo.consultar_habitos.return_value = list(habitos)
    repo.consultar_marcas.return_value = set(marcas)
    aprendizaje = Mock()
    aprendizaje.tarjetas_pendientes.return_value = list(tarjetas)
    aprendizaje.sesion_abierta.return_value = sesion
    return SimpleNamespace(usuario_id="u", repo=repo, repo_tareas=tareas, repo_eventos=repo_eventos,
                           repo_aprendizaje=aprendizaje)


class RecopilarTest(unittest.TestCase):
    def setUp(self):
        parche = patch.object(modulo_atencion, "fecha_hoy", return_value=HOY)
        parche.start()
        self.addCleanup(parche.stop)

    def test_reune_todo_lo_pendiente_en_orden(self):
        ctx = contexto(
            vencidas=[{"titulo": "Pagar luz", "fecha_objetivo": "2026-12-20"}],
            de_hoy=[{"titulo": "Enviar informe"}],
            eventos=[{"titulo": "Pasado", "inicio": local(HOY, 7), "fin": local(HOY, 8)},
                     {"titulo": "Reunión", "inicio": local(HOY, 10), "ubicacion": "Sala 2"},
                     {"titulo": "Clase", "inicio": local(HOY, 8, 30), "fin": local(HOY, 9, 30)}],
            habitos=[{"id": "a", "nombre": "Leer", "dias_semana": [3], "activo": True},
                     {"id": "b", "nombre": "Correr", "dias_semana": [3], "activo": True},
                     {"id": "c", "nombre": "Nadar", "dias_semana": [1], "activo": True}],
            marcas={("b", HOY.isoformat())},
            tarjetas=[{"id": 1}, {"id": 2}],
            sesion={"inicio": local(HOY, 6)})
        elementos, completo = recopilar(ctx, ahora=AHORA)
        self.assertTrue(completo)
        self.assertEqual([e.tipo for e in elementos],
                         ["vencida", "tarea", "evento", "evento", "habitos", "repaso", "sesion"])
        vencida, tarea, reunion, clase, habitos, repaso, sesion = elementos
        self.assertEqual((vencida.titulo, vencida.detalle, vencida.urgente), ("Pagar luz", "Vencida · 2026-12-20", True))
        self.assertEqual(tarea.pantalla, AGENDA)
        self.assertEqual(reunion.detalle, "Hoy a las 10:00 · Sala 2")
        self.assertEqual((clase.detalle, clase.urgente), ("En curso", True))
        self.assertEqual((habitos.titulo, habitos.detalle, habitos.pantalla), ("Te faltan 1 hábito", "Leer", HABITOS))
        self.assertEqual((repaso.titulo, repaso.pantalla), ("2 tarjetas para repasar", APRENDER))
        self.assertIn("06:00", sesion.detalle)
        self.assertEqual(cantidad(elementos), 7)

    def test_muchas_tareas_se_resumen_y_cuentan(self):
        ctx = contexto(de_hoy=[{"titulo": f"T{i}"} for i in range(8)])
        elementos, _ = recopilar(ctx, ahora=AHORA)
        self.assertEqual([e.titulo for e in elementos][-2:], ["T4", "y 3 más"])
        self.assertEqual(cantidad(elementos), 8)

    def test_un_fallo_no_oculta_lo_demas_ni_muestra_detalles(self):
        ctx = contexto(de_hoy=[{"titulo": "Visible"}])
        ctx.repo_eventos.del_dia.side_effect = RuntimeError("detalle privado")
        ctx.repo_aprendizaje.tarjetas_pendientes.return_value = Mock()  # respuesta con forma inválida
        elementos, completo = recopilar(ctx, ahora=AHORA)
        self.assertFalse(completo)
        self.assertEqual([e.titulo for e in elementos], ["Visible"])

    def test_sin_pendientes_lista_vacia(self):
        elementos, completo = recopilar(contexto(), ahora=AHORA)
        self.assertEqual((elementos, completo, cantidad(elementos)), ([], True, 0))


class CacheTest(unittest.TestCase):
    def test_reutiliza_hasta_que_caduca_o_se_invalida(self):
        tiempo = [0.0]
        cache = Atencion(vigencia=120, reloj_segundos=lambda: tiempo[0])
        ctx = contexto()
        with patch.object(modulo_atencion, "recopilar", return_value=([], True)) as rec:
            self.assertTrue(cache.obtener(ctx)[2])
            self.assertFalse(cache.obtener(ctx)[2])
            tiempo[0] = 121
            self.assertTrue(cache.obtener(ctx)[2])
            cache.invalidar()
            self.assertTrue(cache.obtener(ctx)[2])
            ctx.usuario_id = "otro"
            self.assertTrue(cache.obtener(ctx)[2])
        self.assertEqual(rec.call_count, 4)


class ComponerResumenTest(unittest.TestCase):
    def test_dia_completo(self):
        tareas = [{"titulo": "Informe", "fecha_objetivo": "2026-12-24"},
                  {"titulo": "Pagar luz", "fecha_objetivo": "2026-12-20"},
                  {"titulo": "Otra semana", "fecha_objetivo": "2026-12-30"}]
        eventos = [{"titulo": "Cena", "inicio": local(date(2026, 12, 24), 20)},
                   {"titulo": "Reunión", "inicio": local(date(2026, 12, 24), 10)}]
        habitos = [{"id": "a", "nombre": "Leer", "dias_semana": [4]}, {"id": "b", "nombre": "Nadar", "dias_semana": [1]}]
        titulo, cuerpo, lineas = componer_resumen(date(2026, 12, 24), HOY, tareas, eventos, habitos)
        self.assertEqual(titulo, "Buenos días · tu plan de hoy")
        self.assertEqual(cuerpo, "1 tarea · 1 vencida · Reunión 10:00 (+1) · 1 hábito")
        self.assertEqual(lineas, ["10:00 · Reunión", "20:00 · Cena", "Vencida: Pagar luz", "Tarea: Informe",
                                  "Hábitos: Leer"])

    def test_dias_lejanos_no_repiten_vencidas_y_dia_libre(self):
        tareas = [{"titulo": "Pagar luz", "fecha_objetivo": "2026-12-20"}]
        _, cuerpo, lineas = componer_resumen(date(2026, 12, 27), HOY, tareas, [], [])
        self.assertEqual(cuerpo, "Día libre de pendientes. Elige tus 3 prioridades.")
        self.assertEqual(lineas, [])


class Preferencias:
    def __init__(self):
        self.datos = {}

    async def get(self, clave):
        return self.datos.get(clave)

    async def set(self, clave, valor):
        self.datos[clave] = valor
        return True


def notificaciones(permitido=True):
    n = Mock()
    n.schedule, n.cancel = AsyncMock(), AsyncMock()
    n.request_permissions = AsyncMock(return_value=permitido)
    n.are_notifications_enabled = AsyncMock(return_value=permitido)
    return n


class ResumenMananaTest(unittest.TestCase):
    def setUp(self):
        for objetivo in ("services.resumen_manana.fecha_hoy", "services.atencion.fecha_hoy"):
            parche = patch(objetivo, return_value=HOY)
            parche.start()
            self.addCleanup(parche.stop)
        self.ctx = SimpleNamespace(usuario_id="u", repo=Mock(), repo_tareas=Mock(), repo_eventos=Mock())
        self.ctx.repo_tareas.consultar.return_value = ([{"titulo": "Informe", "fecha_objetivo": "2026-12-24"}], False)
        self.ctx.repo_eventos.consultar.return_value = ([], False)
        self.ctx.repo.consultar_habitos.return_value = []
        self.prefs, self.notif = Preferencias(), notificaciones()
        self.resumen = ResumenManana(self.prefs, self.notif, android=True,
                                     ahora=lambda: datetime(2026, 12, 23, 9, 0, tzinfo=ZONA))

    def test_configura_siete_dias_privados_que_abren_agenda(self):
        self.assertTrue(asyncio.run(self.resumen.configurar(self.ctx, True, "07:30")))
        llamadas = self.notif.schedule.call_args_list
        self.assertEqual(len(llamadas), 7)
        primera = llamadas[0]
        self.assertEqual(primera.args[0], ID_BASE)
        # Hoy a las 07:30 ya pasó: el primero es mañana.
        self.assertEqual(primera.kwargs["when"], datetime(2026, 12, 24, 7, 30, tzinfo=ZONA))
        self.assertEqual(primera.kwargs["body"], "1 tarea")
        self.assertEqual(primera.kwargs["payload"], CARGA_AGENDA)
        android = primera.kwargs["options"].android
        self.assertEqual(android.visibility, ftn.AndroidVisibility.PRIVATE)
        self.assertEqual(android.style.lines, ["Tarea: Informe"])
        self.assertEqual(llamadas[-1].args[0], ID_BASE + 6)
        self.assertEqual(json.loads(next(iter(self.prefs.datos.values()))), {"activo": True, "hora": "07:30"})

    def test_no_reprograma_si_nada_cambio_y_si_cuando_cambia(self):
        asyncio.run(self.resumen.configurar(self.ctx, True, "07:30"))
        self.notif.schedule.reset_mock()
        self.assertFalse(asyncio.run(self.resumen.actualizar(self.ctx)))
        self.notif.schedule.assert_not_called()
        self.ctx.repo_tareas.consultar.return_value = ([], False)
        self.assertTrue(asyncio.run(self.resumen.actualizar(self.ctx)))
        self.assertEqual(self.notif.schedule.call_count, 7)

    def test_desactivar_permiso_denegado_y_windows(self):
        self.assertFalse(asyncio.run(self.resumen.configurar(self.ctx, False, "07:30")))
        self.assertEqual(self.notif.cancel.await_count, 7)
        denegado = ResumenManana(Preferencias(), notificaciones(permitido=False), android=True)
        self.assertFalse(asyncio.run(denegado.configurar(self.ctx, True, "07:30")))
        windows = ResumenManana(Preferencias(), notificaciones(), android=False)
        with self.assertRaises(RuntimeError):
            asyncio.run(windows.configurar(self.ctx, True, "07:30"))
        self.assertFalse(asyncio.run(windows.actualizar(self.ctx)))
        with self.assertRaises(ValueError):
            asyncio.run(self.resumen.configurar(self.ctx, True, "7:30"))

    def test_inactivo_no_programa(self):
        self.assertFalse(asyncio.run(self.resumen.actualizar(self.ctx)))
        self.notif.schedule.assert_not_called()


class CampanaInterfazTest(unittest.TestCase):
    def setUp(self):
        self.caso = test_errores_datos.InterfazTest(methodName="runTest")
        self.caso.setUp()
        self.addCleanup(self.caso.doCleanups)

    def campana(self):
        return self.caso.buscar(ft.IconButton, tooltip="Lo que necesita tu atención")

    def test_campana_cuenta_abre_panel_y_navega(self):
        dia = datetime.now(ZONA).isoweekday()
        self.caso.repo.consultar_habitos.return_value = [
            {"id": "a", "nombre": "Leer", "categoria": "Personal", "dias_semana": [dia], "activo": True}]
        self.caso.boton("Actualizar pantalla").on_click(None)
        campana = self.campana()
        self.assertEqual(campana.badge.label, "1")
        campana.on_click(None)
        panel = self.caso.page.emergentes[-1]
        self.assertIsInstance(panel, ft.BottomSheet)
        fila = next(c for c in test_errores_datos.recorrer(panel) if isinstance(c, ft.ListTile))
        self.assertEqual((fila.title.value, fila.subtitle.value), ("Te faltan 1 hábito", "Leer"))
        fila.on_click(None)
        self.assertEqual(self.caso.page.navigation_bar.selected_index, HABITOS)
        self.assertNotIn(panel, self.caso.page.emergentes)

    def test_sin_pendientes_no_hay_numero_y_panel_lo_dice(self):
        campana = self.campana()
        self.assertIsNone(campana.badge)
        campana.on_click(None)
        self.assertIn("Todo al día. Nada pendiente por ahora.", self.caso.textos())

    def test_guardar_algo_refresca_la_campana(self):
        self.assertIsNone(self.campana().badge)
        dia = datetime.now(ZONA).isoweekday()
        self.caso.repo.consultar_habitos.return_value = [
            {"id": "a", "nombre": "Leer", "categoria": "Personal", "dias_semana": [dia], "activo": True}]
        # Sin cambios guardados, se reutilizan los datos anteriores…
        self.caso.page.navigation_bar.on_change(SimpleNamespace(control=SimpleNamespace(selected_index=3)))
        self.assertIsNone(self.campana().badge)
        # …y un aviso de éxito (algo se guardó) hace que se vuelva a consultar.
        self.caso.page.floating_action_button.on_click(None)
        self.caso.buscar(ft.TextField, label="Resultado concreto").value = "Algo"
        self.caso.repo.crear_victoria.return_value = {"titulo": "Algo"}
        self.caso.boton("Añadir victoria").on_click(None)
        self.assertEqual(self.campana().badge.label, "1")


if __name__ == "__main__":
    unittest.main()
