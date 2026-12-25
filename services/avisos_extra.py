"""Más avisos al celular: antes de cada evento, hábitos pendientes y tarjetas de repaso.

Como el resumen de la mañana, el contenido se calcula con la app abierta y se
programan los próximos días; al abrir la app o cambiar los datos se reprograma.
Así, si marcas todos tus hábitos, el aviso de hábitos de hoy se cancela.
Solo funcionan en Android.
"""
import asyncio
import hashlib
import json
from datetime import date, datetime, time, timedelta, timezone

import flet_notifications as ftn

from logica import ZONA, fecha_hoy, programado
from logica_aprendizaje import instante
from services.resumen_manana import CARGA_AGENDA, validar_hora

DIAS = 7
ID_EVENTOS, MAX_EVENTOS = 913200, 50   # 913200…913249
ID_HABITOS = 913300                     # 913300…913306
ID_REPASO = 913400                      # 913400…913406
TODOS_LOS_IDS = (*range(ID_EVENTOS, ID_EVENTOS + MAX_EVENTOS), *range(ID_HABITOS, ID_HABITOS + DIAS),
                 *range(ID_REPASO, ID_REPASO + DIAS))
CARGA_HABITOS = "habitos"
CARGA_REPASO = "repaso"
MINUTOS_EVENTO = (5, 10, 15, 30, 60)
PREDETERMINADO = {
    "eventos": {"activo": False, "minutos": 15},
    "habitos": {"activo": False, "hora": "19:00"},
    "repaso": {"activo": False, "hora": "18:00"},
}


def normalizar(datos):
    """Preferencias completas y válidas a partir de lo guardado (o de nada)."""
    resultado = json.loads(json.dumps(PREDETERMINADO))
    if not isinstance(datos, dict):
        return resultado
    for tipo, valores in resultado.items():
        guardado = datos.get(tipo)
        if not isinstance(guardado, dict):
            continue
        valores["activo"] = guardado.get("activo") is True
        if tipo == "eventos":
            if guardado.get("minutos") in MINUTOS_EVENTO:
                valores["minutos"] = guardado["minutos"]
        else:
            try:
                validar_hora(guardado.get("hora"))
                valores["hora"] = guardado["hora"]
            except ValueError:
                pass
    return resultado


def _nombres(items, limite=3):
    nombres = [str(i) for i in items]
    texto = ", ".join(nombres[:limite])
    return texto + (f" y {len(nombres) - limite} más" if len(nombres) > limite else "")


def planificar(preferencias, eventos, habitos, marcas_hoy, tarjetas, ahora):
    """Lista de avisos (id, cuándo, título, cuerpo, carga) para los próximos días."""
    hoy = ahora.astimezone(ZONA).date()
    avisos = []

    if preferencias["eventos"]["activo"]:
        antes = timedelta(minutes=preferencias["eventos"]["minutos"])
        proximos = sorted((instante(e["inicio"]).astimezone(ZONA), e) for e in eventos if e.get("inicio"))
        for inicio, evento in proximos:
            cuando = inicio - antes
            if cuando <= ahora or inicio.date() > hoy + timedelta(days=DIAS):
                continue
            if len([a for a in avisos if a[4] == CARGA_AGENDA]) == MAX_EVENTOS:
                break
            minutos = preferencias["eventos"]["minutos"]
            lugar = f" · {evento['ubicacion']}" if evento.get("ubicacion") else ""
            avisos.append((ID_EVENTOS + len(avisos), cuando, f"En {minutos} min: {evento.get('titulo') or 'Evento'}",
                           f"A las {inicio:%H:%M}{lugar}", CARGA_AGENDA))

    if preferencias["habitos"]["activo"]:
        hora = validar_hora(preferencias["habitos"]["hora"])
        for i in range(DIAS):
            dia = hoy + timedelta(days=i)
            cuando = datetime.combine(dia, hora, ZONA)
            if cuando <= ahora:
                continue
            del_dia = [h for h in habitos if h.get("activo", True) and programado(h, dia)]
            if dia == hoy:  # hoy se sabe cuáles faltan; si no falta ninguno, no hay aviso
                del_dia = [h for h in del_dia if (h["id"], dia.isoformat()) not in marcas_hoy]
            if not del_dia:
                continue
            nombres = _nombres(h.get("nombre", "Hábito") for h in del_dia)
            titulo = (f"Te falta{'n' if len(del_dia) != 1 else ''} {len(del_dia)} hábito"
                      f"{'s' if len(del_dia) != 1 else ''} 🔥")
            avisos.append((ID_HABITOS + i, cuando, titulo, f"{nombres}. ¡Aún estás a tiempo de cuidar tu racha!",
                           CARGA_HABITOS))

    if preferencias["repaso"]["activo"]:
        hora = validar_hora(preferencias["repaso"]["hora"])
        for i in range(DIAS):
            dia = hoy + timedelta(days=i)
            cuando = datetime.combine(dia, hora, ZONA)
            if cuando <= ahora:
                continue
            pendientes = sum(1 for t in tarjetas if _fecha(t.get("proxima_revision")) <= dia)
            if not pendientes:
                continue
            avisos.append((ID_REPASO + i, cuando,
                           f"🧠 Tienes {pendientes} tarjeta{'s' if pendientes != 1 else ''} para repasar",
                           "Unos minutos de repaso fijan lo que aprendiste.", CARGA_REPASO))
    return avisos


def _fecha(valor):
    try:
        return date.fromisoformat(str(valor)[:10])
    except ValueError:
        return date.max


class AvisosExtra:
    def __init__(self, preferencias, notificaciones, android=True, ahora=None):
        self.preferencias = preferencias
        self.notificaciones = notificaciones
        self.android = android
        self.ahora = ahora or (lambda: datetime.now(ZONA))
        self._lock = asyncio.Lock()
        self._ultima_firma = None

    def _clave(self, usuario):
        return "avisos_extra.v1." + hashlib.sha256(str(usuario).encode()).hexdigest()

    async def leer(self, usuario):
        valor = await self.preferencias.get(self._clave(usuario))
        try:
            return normalizar(json.loads(valor) if valor else None)
        except (ValueError, TypeError):
            return normalizar(None)

    async def _guardar(self, usuario, preferencias):
        if not await self.preferencias.set(self._clave(usuario), json.dumps(preferencias)):
            raise RuntimeError("No se pudo guardar la preferencia")

    async def _cancelar_todos(self):
        for identificador in TODOS_LOS_IDS:
            await self.notificaciones.cancel(identificador)
        self._ultima_firma = None

    async def cancelar(self):
        async with self._lock:
            await self._cancelar_todos()

    @staticmethod
    def recopilar(ctx, preferencias):
        """Consulta solo lo que necesitan los avisos activos. Lanza excepción si algo falla."""
        hoy = fecha_hoy()
        usuario = ctx.usuario_id
        eventos, habitos, marcas, tarjetas = [], [], set(), []
        if preferencias["eventos"]["activo"]:
            desde = datetime.now(timezone.utc)
            hasta = datetime.combine(hoy + timedelta(days=DIAS + 1), time.min, ZONA).astimezone(timezone.utc)
            eventos, _ = ctx.repo_eventos.consultar(usuario, desde=desde, hasta=hasta, tamano=100)
        if preferencias["habitos"]["activo"]:
            habitos = ctx.repo.consultar_habitos(usuario, solo_activos=True)
            marcas = ctx.repo.consultar_marcas(usuario, hoy.isoformat(), hoy.isoformat())
        if preferencias["repaso"]["activo"]:
            tarjetas = ctx.repo_aprendizaje.listar_tarjetas(usuario)
        if not all(isinstance(x, list) for x in (eventos, habitos, tarjetas)):
            raise TypeError("Respuesta inválida")
        return eventos, habitos, marcas, tarjetas

    async def programar(self, preferencias, datos):
        """Programa los avisos. No hace nada si el contenido no cambió."""
        avisos = planificar(preferencias, *datos, self.ahora())
        firma = json.dumps([(i, c.isoformat(), t, b, p) for i, c, t, b, p in avisos], ensure_ascii=False)
        async with self._lock:
            if firma == self._ultima_firma:
                return False
            await self._cancelar_todos()
            # PRIVATE: con la pantalla bloqueada no se ven los nombres de tus eventos o hábitos.
            opciones = ftn.NotificationOptions(android=ftn.AndroidOptions(visibility=ftn.AndroidVisibility.PRIVATE))
            for identificador, cuando, titulo, cuerpo, carga in avisos:
                await self.notificaciones.schedule(identificador, when=cuando, title=titulo, body=cuerpo,
                                                   payload=carga, options=opciones)
            self._ultima_firma = firma
            return True

    async def configurar(self, ctx, preferencias):
        """Guarda las preferencias y programa (o cancela) los avisos. Devuelve las que quedaron."""
        usuario = ctx.usuario_id
        preferencias = normalizar(preferencias)
        if not any(p["activo"] for p in preferencias.values()):
            await self.cancelar()
            await self._guardar(usuario, preferencias)
            return preferencias
        if not self.android:
            raise RuntimeError("Estos avisos solo están disponibles en Android")
        if not await self.notificaciones.request_permissions():
            for valores in preferencias.values():
                valores["activo"] = False
            await self.cancelar()
            await self._guardar(usuario, preferencias)
            return preferencias
        datos = self.recopilar(ctx, preferencias)
        self._ultima_firma = None
        await self.programar(preferencias, datos)
        try:
            await self._guardar(usuario, preferencias)
        except Exception:
            await self.cancelar()
            raise
        return preferencias

    async def actualizar(self, ctx):
        """Reprograma con los datos actuales (al abrir la app o cuando cambian). Silencioso."""
        if not self.android or ctx.usuario_id is None:
            return False
        usuario = ctx.usuario_id
        preferencias = await self.leer(usuario)
        if not any(p["activo"] for p in preferencias.values()):
            return False
        if not await self.notificaciones.are_notifications_enabled():
            return False
        datos = self.recopilar(ctx, preferencias)
        if ctx.usuario_id != usuario:
            return False
        return await self.programar(preferencias, datos)
