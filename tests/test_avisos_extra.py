"""Más avisos al celular: antes de cada evento, hábitos pendientes y tarjetas de repaso."""
import asyncio
import unittest
from datetime import datetime, timedelta
from types import SimpleNamespace
from unittest.mock import Mock, patch

import flet as ft

import test_errores_datos
from logica import ZONA
from services.avisos_extra import (
    CARGA_HABITOS, CARGA_REPASO, ID_EVENTOS, ID_HABITOS, ID_REPASO, TODOS_LOS_IDS, AvisosExtra, normalizar,
    planificar,
)
from services.resumen_manana import CARGA_AGENDA
from test_atencion import Preferencias, notificaciones
from ui.pantallas.ajustes import mostrar_ajustes

AHORA = datetime(2026, 12, 23, 9, 0, tzinfo=ZONA)  # miércoles 9:00
HOY = AHORA.date()


def preferencias(**activos):
    datos = normalizar(None)
    for tipo, valor in activos.items():
        datos[tipo]["activo"] = valor
    return datos


class PlanificarTest(unittest.TestCase):
    def test_normalizar_descarta_valores_invalidos(self):
        datos = normalizar({"eventos": {"activo": True, "minutos": 7}, "habitos": {"activo": "sí", "hora": "25:00"}})
        self.assertEqual(datos["eventos"], {"activo": True, "minutos": 15})
        self.assertEqual(datos["habitos"], {"activo": False, "hora": "19:00"})
        self.assertFalse(normalizar("basura")["repaso"]["activo"])

    def test_eventos_avisan_antes_y_omiten_los_que_ya_pasaron(self):
        eventos = [{"titulo": "Reunión", "inicio": "2026-12-23T15:00:00+00:00", "ubicacion": "Sala 2"},  # 10:00 local
                   {"titulo": "Pasado", "inicio": "2026-12-23T14:05:00+00:00"},                           # 9:05 local
                   {"titulo": "Lejano", "inicio": "2027-01-20T15:00:00+00:00"}]
        avisos = planificar(preferencias(eventos=True), eventos, [], set(), [], AHORA)
        self.assertEqual(len(avisos), 1)
        identificador, cuando, titulo, cuerpo, carga = avisos[0]
        self.assertEqual((identificador, carga), (ID_EVENTOS, CARGA_AGENDA))
        self.assertEqual(cuando, datetime(2026, 12, 23, 9, 45, tzinfo=ZONA))
        self.assertEqual((titulo, cuerpo), ("En 15 min: Reunión", "A las 10:00 · Sala 2"))

    def test_habitos_solo_si_faltan_hoy(self):
        habitos = [{"id": "a", "nombre": "Leer", "dias_semana": [3], "activo": True},
                   {"id": "b", "nombre": "Correr", "dias_semana": [3, 4], "activo": True}]
        avisos = planificar(preferencias(habitos=True), [], habitos, {("a", HOY.isoformat())}, [], AHORA)
        hoy = [a for a in avisos if a[1].date() == HOY]
        self.assertEqual(hoy[0][0], ID_HABITOS)
        self.assertEqual(hoy[0][2], "Te falta 1 hábito 🔥")
        self.assertIn("Correr", hoy[0][3])
        self.assertNotIn("Leer", hoy[0][3])
        self.assertEqual(hoy[0][4], CARGA_HABITOS)
        # Mañana (jueves) solo toca Correr; los días sin hábitos no tienen aviso.
        self.assertEqual([a[1].date() for a in avisos], [HOY, HOY + timedelta(days=1)])  # 7 días: hasta el martes
        todos = {("a", HOY.isoformat()), ("b", HOY.isoformat())}
        self.assertFalse(any(a[1].date() == HOY for a in planificar(preferencias(habitos=True), [], habitos, todos, [], AHORA)))

    def test_repaso_acumula_tarjetas_pendientes(self):
        tarjetas = [{"proxima_revision": "2026-12-20"}, {"proxima_revision": "2026-12-24"},
                    {"proxima_revision": "2027-03-01"}]
        avisos = planificar(preferencias(repaso=True), [], [], set(), tarjetas, AHORA)
        self.assertEqual(avisos[0][:3], (ID_REPASO, datetime(2026, 12, 23, 18, 0, tzinfo=ZONA),
                                         "🧠 Tienes 1 tarjeta para repasar"))
        self.assertEqual(avisos[1][2], "🧠 Tienes 2 tarjetas para repasar")
        self.assertEqual(avisos[0][4], CARGA_REPASO)
        self.assertEqual(len(avisos), 7)


class ServicioAvisosTest(unittest.TestCase):
    def setUp(self):
        parche = patch("services.avisos_extra.fecha_hoy", return_value=HOY)
        parche.start()
        self.addCleanup(parche.stop)
        self.ctx = SimpleNamespace(usuario_id="u", repo=Mock(), repo_eventos=Mock(), repo_aprendizaje=Mock())
        self.ctx.repo.consultar_habitos.return_value = [{"id": "a", "nombre": "Leer", "dias_semana": [1, 2, 3, 4, 5, 6, 7]}]
        self.ctx.repo.consultar_marcas.return_value = set()
        self.prefs, self.notif = Preferencias(), notificaciones()
        self.avisos = AvisosExtra(self.prefs, self.notif, android=True, ahora=lambda: AHORA)

    def test_configurar_programa_y_solo_consulta_lo_activo(self):
        quedo = asyncio.run(self.avisos.configurar(self.ctx, preferencias(habitos=True)))
        self.assertTrue(quedo["habitos"]["activo"])
        self.assertEqual(self.notif.schedule.await_count, 7)
        self.ctx.repo_eventos.consultar.assert_not_called()
        self.ctx.repo_aprendizaje.listar_tarjetas.assert_not_called()
        self.assertEqual(asyncio.run(self.avisos.leer("u")), quedo)
        # Sin cambios en los datos no se reprograma; si marcas el hábito, se reprograma sin el de hoy.
        self.assertFalse(asyncio.run(self.avisos.actualizar(self.ctx)))
        self.ctx.repo.consultar_marcas.return_value = {("a", HOY.isoformat())}
        self.assertTrue(asyncio.run(self.avisos.actualizar(self.ctx)))
        self.assertEqual(self.notif.schedule.await_count, 7 + 6)

    def test_permiso_denegado_y_desactivar(self):
        self.notif.request_permissions.return_value = False
        quedo = asyncio.run(self.avisos.configurar(self.ctx, preferencias(eventos=True, repaso=True)))
        self.assertFalse(any(p["activo"] for p in quedo.values()))
        self.notif.schedule.assert_not_awaited()
        self.notif.cancel.reset_mock()
        asyncio.run(self.avisos.configurar(self.ctx, preferencias()))
        self.assertEqual(self.notif.cancel.await_count, len(TODOS_LOS_IDS))

    def test_en_windows_no_se_activan(self):
        windows = AvisosExtra(self.prefs, self.notif, android=False)
        with self.assertRaises(RuntimeError):
            asyncio.run(windows.configurar(self.ctx, preferencias(habitos=True)))
        self.assertFalse(asyncio.run(windows.actualizar(self.ctx)))


class AjustesAvisosTest(unittest.TestCase):
    def test_seccion_mas_avisos_guarda(self):
        page = test_errores_datos.Pagina()
        ctx = SimpleNamespace(page=page, usuario_id="u", notificar=Mock(), renderizar=Mock())
        recordatorio, resumen = Mock(android=True), Mock(android=True)
        async def leer_recordatorio(u): return {"activo": False, "hora": "21:00"}
        async def leer_resumen(u): return {"activo": False, "hora": "07:30"}
        recordatorio.leer, resumen.leer = leer_recordatorio, leer_resumen
        avisos = AvisosExtra(Preferencias(), notificaciones(), android=True)
        configurados = []
        async def configurar(c, pedido):
            configurados.append(pedido)
            return normalizar(pedido)
        avisos.configurar = configurar
        asyncio.run(mostrar_ajustes(ctx, recordatorio, notificaciones(), resumen, avisos))
        elementos = list(test_errores_datos.recorrer(page.controls[0]))
        textos = " ".join(str(c.value) for c in elementos if isinstance(c, ft.Text))
        self.assertIn("Más avisos", textos)
        interruptor = next(c for c in elementos if isinstance(c, ft.Switch) and c.label == "Hábitos pendientes")
        interruptor.value = True
        boton = test_errores_datos.accion(elementos, "Guardar avisos")
        asyncio.run(boton.on_click(SimpleNamespace(control=boton)))
        self.assertTrue(configurados[0]["habitos"]["activo"])
        self.assertEqual(configurados[0]["habitos"]["hora"], "19:00")
        self.assertIn("Listo: 1 aviso activado.", " ".join(str(c.value) for c in elementos if isinstance(c, ft.Text)))


if __name__ == "__main__":
    unittest.main()
