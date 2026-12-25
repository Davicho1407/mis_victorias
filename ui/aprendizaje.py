"""Pestaña Aprender: subnavegación interna y contenido de cada sección.

El controlador vive mientras dura la sesión del usuario (como CarruselFrases)
y conserva su estado (subsección, fases abiertas, borradores) entre los
renderizados completos de render_app() en main.py.

Temporizador: el instante de inicio se guarda en Supabase (sesión con
fin = null), así que el reloj sobrevive a cambiar de pestaña o cerrar la
app. Mientras la subsección Sesión está visible, una tarea asíncrona
actualiza solo el texto del reloj cada segundo, sin re-renderizar.
"""
import asyncio
from datetime import datetime, time, timedelta, timezone

import flet as ft
from postgrest.exceptions import APIError

from logica import ZONA, fecha_hoy, programado
from logica_aprendizaje import (
    CATEGORIA_VICTORIA_ESTUDIO, SEGUNDOS_MINIMOS_VICTORIA, XP_TEMA_DOMINADO, merece_victoria,
    titulo_victoria_estudio, ESTADOS_TEMA, ETIQUETAS_ESTADO, calcular_xp, formato_duracion, formato_reloj,
    estadisticas_logros, evaluar_insignias, instante, lunes_de, minutos_por_tema, nivel_de, progreso_temas,
    racha_estudio, rango_semana, ritmo_diario, segundos_por_dia,
)
from services.errores_datos import mensaje_error_datos
from services.meta_estudio import META_POR_DEFECTO, MetaEstudio
from services.paralelo import en_paralelo
from ui.componentes_avisos import crear_aviso
from ui.componentes_estados import crear_estado_vacio
from ui.diseno_premium import crear_pestanas, cuadricula_metricas, progreso_inicio, seccion_inicio
from ui.aprendizaje_juego import (
    dias_restantes_semana, meta_semanal, mostrar_logros, simulador, tarjeta_nivel, vitrina_insignias,
)
from ui.aprendizaje_notas import VistaNotas
from ui.aprendizaje_repaso import VistaRepaso
from ui.tema import Colores, Tipografia

# (clave, etiqueta, icono, descripción)
SECCIONES = (
    ("ruta", "Ruta", ft.Icons.ROUTE, "Organiza tu estudio en fases, semanas y temas."),
    ("sesion", "Sesión", ft.Icons.TIMER_OUTLINED, "Estudia con temporizador y registra tus horas."),
    ("notas", "Notas", ft.Icons.STICKY_NOTE_2_OUTLINED, "Guarda ideas ligadas a cada tema."),
    ("repaso", "Repaso", ft.Icons.STYLE_OUTLINED, "Repasa con tarjetas en el momento justo."),
    ("panel", "Panel", ft.Icons.INSIGHTS, "Tus horas de estudio de la semana."),
)
CLAVES = tuple(s[0] for s in SECCIONES)

ICONOS_ESTADO = {
    "pendiente": (ft.Icons.RADIO_BUTTON_UNCHECKED, Colores.TEXTO_SECUNDARIO),
    "en_curso": (ft.Icons.TIMELAPSE, Colores.PRIORIDAD),
    "dominado": (ft.Icons.CHECK_CIRCLE, Colores.PROGRESO),
}
DIAS_CORTOS = ("Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom")
SIN_TEMA = "sin_tema"
SIN_HABITO = "sin_habito"
CODIGOS_SIN_TABLA = {"PGRST205", "42P01"}


def mensaje_error(error, contexto):
    """Como mensaje_error_datos, pero explica si faltan las tablas del módulo."""
    if isinstance(error, APIError) and str(error.code or "") in CODIGOS_SIN_TABLA:
        return "Falta preparar la base de datos de Aprender: ejecuta la migración pendiente en Supabase."
    return mensaje_error_datos(error, contexto)


def plural(n, singular, plural_):
    return f"{n} {singular if n == 1 else plural_}"


class ControladorAprendizaje:
    SIN_TEMA = SIN_TEMA
    mensaje_error = staticmethod(mensaje_error)

    def __init__(self, page, usuario, repo, renderizar, notificar=None, reloj=None, repo_app=None,
                 preferencias=None):
        """repo_app: el Repositorio de victorias y hábitos de la app. Si falta, las
        sesiones se guardan igual pero sin victoria automática ni hábito.
        preferencias: almacén del dispositivo para la meta semanal (si falta, 5 h)."""
        self.page, self.usuario, self.repo, self.renderizar = page, usuario, repo, renderizar
        self.repo_app = repo_app
        self.habito_elegido = SIN_HABITO
        self._selector_habito = None
        self._nombres_habito = {}
        self.notificar = notificar or (lambda texto, error=False: None)
        self.reloj = reloj or (lambda: datetime.now(timezone.utc))
        self.seccion = "ruta"
        self.fases_abiertas = None  # None: abrir la primera fase activa
        self.desplazamiento_semana = 0  # 0 = semana actual, -1 = anterior…
        self.tema_elegido = SIN_TEMA
        self.borrador_nota = ""
        self._selector_tema = None
        self._sesion = None
        self._texto_reloj = None
        self._generacion_reloj = 0
        self._reloj_activo = False
        self.notas = VistaNotas(self)
        self.repaso = VistaRepaso(self)
        # Juego: nivel visto (para festejar al subir), meta semanal y simulador.
        self.juego = None
        self._nivel_visto = None
        self._insignias_vistas = None  # claves ya ganadas la última vez (None: aún no se calculó)
        self.metas = MetaEstudio(preferencias) if preferencias is not None else None
        self.meta_minutos = META_POR_DEFECTO
        self._meta_pedida = False
        self.minutos_simulados = None
        self.fase_simulada = None

    # ------------------------------------------------------------ general
    def elegir(self, clave):
        if clave in CLAVES and clave != self.seccion:
            self.seccion = clave
            self.renderizar()

    def detener(self):
        """Detiene el temporizador; main lo llama al cerrar sesión."""
        self._parar_reloj()

    def avisar(self, texto, error=False):
        self.notificar(texto, error)
        self.renderizar()

    def hoy(self):
        """Fecha local de la app según el reloj del controlador (inyectable en pruebas)."""
        return self.reloj().astimezone(ZONA).date()

    def opciones_tema(self, temas):
        return [ft.DropdownOption(key=SIN_TEMA, text="Sin tema concreto"),
                *(ft.DropdownOption(key=t["id"], text=t["titulo"]) for t in temas)]

    def selector_tema(self, temas, valor=SIN_TEMA, etiqueta="Tema"):
        claves = {SIN_TEMA, *(t["id"] for t in temas)}
        return ft.Dropdown(label=etiqueta, value=valor if valor in claves else SIN_TEMA,
                           options=self.opciones_tema(temas))

    def confirmar(self, titulo, texto, boton, accion, exito):
        """Diálogo de confirmación para acciones destructivas."""
        def ejecutar(e):
            self.page.pop_dialog()
            try:
                accion()
            except Exception as error:
                self.avisar(mensaje_error(error, "No se pudo completar la acción."), True)
                return
            self.avisar(exito)

        self.page.show_dialog(ft.AlertDialog(
            modal=True, bgcolor=Colores.SUPERFICIE, title=ft.Text(titulo), content=ft.Text(texto),
            actions=[ft.TextButton(content="Cancelar", on_click=lambda e: self.page.pop_dialog()),
                     ft.Button(content=boton, on_click=ejecutar)]))

    def subnavegacion(self):
        return crear_pestanas([(clave, etiqueta, icono) for clave, etiqueta, icono, _ in SECCIONES],
                              self.seccion, self.elegir)

    def construir(self):
        """Controles de la pestaña (sin la cabecera común de pantalla)."""
        _, etiqueta, icono, descripcion = next(s for s in SECCIONES if s[0] == self.seccion)
        if self.seccion != "sesion":
            self._parar_reloj()
        vistas = {"ruta": self._vista_ruta, "sesion": self._vista_sesion, "notas": self.notas.construir,
                  "repaso": self.repaso.construir, "panel": self._vista_panel}
        self._pedir_meta()
        cabecera = self._tarjeta_juego()
        try:
            cuerpo = vistas[self.seccion]()
        except Exception as error:
            self._parar_reloj()
            cuerpo = [crear_aviso(mensaje_error(error, "No se pudieron cargar los datos de Aprender."),
                                  tipo="error")]
        return [
            *cabecera,
            self.subnavegacion(),
            seccion_inicio(etiqueta, icono, Colores.PROGRESO, [
                ft.Text(descripcion, color=Colores.TEXTO_SECUNDARIO, size=Tipografia.AUXILIAR),
                *cuerpo,
            ]),
        ]

    # -------------------------------------------------------------- juego
    def _cargar_juego(self):
        """Datos para XP, nivel y ritmo: todo en paralelo y calculado, sin tablas nuevas."""
        consultas = dict(sesiones=lambda: self.repo.sesiones_terminadas(self.usuario),
                         temas=lambda: self.repo.listar_temas(self.usuario),
                         semanas=lambda: self.repo.listar_semanas(self.usuario),
                         repasos=lambda: self.repo.contar_repasos(self.usuario))
        if self.repo_app is not None:
            consultas["victorias"] = lambda: self.repo_app.consultar_victorias(
                self.usuario, "2000-01-01", self.hoy().isoformat())
        datos = en_paralelo(**consultas)
        sesiones, temas = datos["sesiones"].valor(), datos["temas"].valor()
        repasos = datos["repasos"].valor()
        victorias = None
        if "victorias" in datos and datos["victorias"].error is None:
            victorias = sum(1 for v in datos["victorias"].valor() or []
                            if v.get("categoria") == CATEGORIA_VICTORIA_ESTUDIO and v.get("completada"))
        segundos = sum(int(s.get("duracion_seg") or 0) for s in sesiones)
        dominados, _ = progreso_temas(temas)
        lunes = lunes_de(self.hoy())
        segundos_semana = sum(segundos_por_dia(sesiones, lunes))
        insignias = evaluar_insignias(estadisticas_logros(sesiones, temas, datos["semanas"].valor(), repasos))
        return dict(sesiones=sesiones, temas=temas, segundos=segundos, dominados=dominados,
                    victorias=victorias, segundos_semana=segundos_semana, insignias=insignias,
                    racha=racha_estudio(sesiones, self.hoy()),
                    info=nivel_de(calcular_xp(segundos, dominados, repasos)))

    def _tarjeta_juego(self):
        try:
            self.juego = self._cargar_juego()
        except Exception:
            self.juego = None  # sin datos de juego, Aprender funciona igual
            return []
        info, insignias = self.juego["info"], self.juego["insignias"]
        ganadas = {i["clave"] for i in insignias if i["ganada"]}
        subio = self._nivel_visto is not None and info["nivel"] > self._nivel_visto
        nuevas = ([i for i in insignias if i["clave"] in ganadas - self._insignias_vistas]
                  if self._insignias_vistas is not None else [])
        if subio or nuevas:
            mostrar_logros(self.page, info if subio else None, nuevas)
        self._nivel_visto, self._insignias_vistas = info["nivel"], ganadas
        return [tarjeta_nivel(info, self.juego["segundos_semana"] // 60, self.juego["victorias"],
                              (len(ganadas), len(insignias)), lambda: self.elegir("panel"),
                              self.juego["racha"])]

    def _pedir_meta(self):
        """Lee una vez la meta semanal guardada en el dispositivo."""
        if self.metas is None or self._meta_pedida:
            return
        self._meta_pedida = True

        async def cargar():
            try:
                minutos = await self.metas.leer(self.usuario)
            except Exception:
                return
            if minutos != self.meta_minutos:
                self.meta_minutos = minutos
                self.renderizar()

        self.page.run_task(cargar)

    def _cambiar_meta(self, minutos):
        self.meta_minutos = max(30, minutos)
        if self.metas is not None:
            async def guardar():
                try:
                    await self.metas.guardar(self.usuario, self.meta_minutos)
                except Exception:
                    self.notificar("No se pudo guardar la meta en este dispositivo.", True)

            self.page.run_task(guardar)
        self.avisar(f"Meta semanal: {self.meta_minutos / 60:g} h.")

    def _recordar_simulacion(self, minutos, fase_id):
        self.minutos_simulados, self.fase_simulada = minutos, fase_id

    def _seccion_simulador(self):
        fases = self.repo.listar_fases(self.usuario)
        semanas = self.repo.listar_semanas(self.usuario, [f["id"] for f in fases])
        fase_de_semana = {s["id"]: s["fase_id"] for s in semanas}
        pendientes = {}
        for tema in self.juego["temas"]:
            fase_id = fase_de_semana.get(tema.get("semana_id"))
            if fase_id and tema.get("estado") != "dominado":
                pendientes[fase_id] = pendientes.get(fase_id, 0) + 1
        opciones = [(f["id"], f["nombre"], pendientes[f["id"]]) for f in fases if pendientes.get(f["id"])]
        opciones.sort(key=lambda o: o[0] != self.fase_simulada)  # la última elegida, primero
        hoy = self.hoy()
        ritmo = ritmo_diario(self.juego["sesiones"], hoy)
        minutos = self.minutos_simulados or max(15, min(240, round(ritmo / 5) * 5 or 30))
        return seccion_inicio("Simulador de meta", ft.Icons.AUTO_GRAPH, Colores.PRIORIDAD, [
            ft.Text("Mueve el control y descubre cuándo terminarías una fase.", size=Tipografia.AUXILIAR,
                    color=Colores.TEXTO_SECUNDARIO),
            *simulador(opciones, self.juego["info"]["xp"],
                       minutos_por_tema(self.juego["segundos"], self.juego["dominados"]),
                       ritmo, hoy, minutos, self._recordar_simulacion),
        ])

    def dialogo(self, titulo, campos, guardar, exito):
        """Formulario modal: guardar() lanza excepción si algo falla."""
        error = ft.Text("", color=Colores.ERROR)

        def al_guardar(e):
            try:
                guardar()
            except Exception as ex:
                error.value = mensaje_error(ex, "No se pudo guardar. Revisa los datos e inténtalo nuevamente.")
                self.page.update()
                return
            self.page.pop_dialog()
            self.avisar(exito)

        self.page.show_dialog(ft.AlertDialog(
            modal=True, scrollable=True, bgcolor=Colores.SUPERFICIE, title=ft.Text(titulo),
            content=ft.Column(tight=True, controls=[*campos, error]),
            actions=[ft.TextButton(content="Cancelar", on_click=lambda e: self.page.pop_dialog()),
                     ft.Button(content="Guardar", on_click=al_guardar,
                               bgcolor=Colores.PROGRESO, color=Colores.FONDO)]))

    # --------------------------------------------------------------- ruta
    def _vista_ruta(self):
        fases = self.repo.listar_fases(self.usuario)
        semanas = self.repo.listar_semanas(self.usuario, [f["id"] for f in fases])
        temas = self.repo.listar_temas(self.usuario, [s["id"] for s in semanas])

        controles = [ft.Button(content="Nueva fase", icon=ft.Icons.ADD,
                               on_click=lambda e: self._formulario_fase(len(fases)))]
        if not fases:
            controles.append(crear_estado_vacio(
                "Aún no tienes una ruta. Crea tu primera fase, por ejemplo «Fundamentos de Python»."))
            return controles

        if self.fases_abiertas is None:
            primera = next((f for f in fases if f.get("activa", True)), fases[0])
            self.fases_abiertas = {primera["id"]}
        semanas_por_fase, temas_por_semana = {}, {}
        for semana in semanas:
            semanas_por_fase.setdefault(semana["fase_id"], []).append(semana)
        for tema in temas:
            temas_por_semana.setdefault(tema["semana_id"], []).append(tema)

        for fase in fases:
            propias = semanas_por_fase.get(fase["id"], [])
            temas_fase = [t for s in propias for t in temas_por_semana.get(s["id"], [])]
            dominados, total = progreso_temas(temas_fase)
            n_semanas = len(propias)
            cuerpo = [ft.Row(spacing=0, wrap=True, controls=[
                ft.TextButton(content="Editar fase", icon=ft.Icons.EDIT_OUTLINED,
                              tooltip=f"Editar {fase['nombre']}",
                              on_click=lambda e, f=fase: self._formulario_fase(f.get("orden", 0), f)),
                ft.TextButton(content="Eliminar fase", icon=ft.Icons.DELETE_OUTLINE,
                              tooltip=f"Eliminar {fase['nombre']}",
                              on_click=lambda e, f=fase, s=n_semanas, n=total: self._eliminar_fase(f, s, n)),
            ])]
            if fase.get("descripcion"):
                cuerpo.append(ft.Text(fase["descripcion"], color=Colores.TEXTO_SECUNDARIO))
            cuerpo.append(progreso_inicio(dominados / total if total else 0, Colores.PROGRESO,
                                          f"Progreso de {fase['nombre']}", f"{dominados} de {total} temas dominados"))
            cuerpo.extend(self._tarjeta_semana(s, temas_por_semana.get(s["id"], [])) for s in propias)
            if not propias:
                cuerpo.append(crear_estado_vacio("Agrega la primera semana de esta fase."))
            siguiente = max((s["numero"] for s in propias), default=0) + 1
            cuerpo.append(ft.TextButton(content="Agregar semana", icon=ft.Icons.ADD,
                                        tooltip=f"Agregar semana a {fase['nombre']}",
                                        on_click=lambda e, f=fase, n=siguiente: self._formulario_semana(f, n)))
            controles.append(ft.ExpansionTile(
                title=fase["nombre"],
                subtitle=f"{plural(len(propias), 'semana', 'semanas')} · {dominados}/{total} temas dominados",
                leading=ft.Icons.ROUTE, expanded=fase["id"] in self.fases_abiertas,
                on_change=lambda e, i=fase["id"]: self._alternar_fase(i, e),
                bgcolor=Colores.SUPERFICIE_ELEVADA, collapsed_bgcolor=Colores.SUPERFICIE_ELEVADA,
                icon_color=Colores.PROGRESO, collapsed_icon_color=Colores.PROGRESO,
                shape=ft.RoundedRectangleBorder(radius=18), collapsed_shape=ft.RoundedRectangleBorder(radius=18),
                maintain_state=True, controls_padding=12, controls=cuerpo))
        return controles

    def _alternar_fase(self, fase_id, e):
        if e.control.expanded:
            self.fases_abiertas.add(fase_id)
        else:
            self.fases_abiertas.discard(fase_id)

    def _tarjeta_semana(self, semana, temas):
        titulo = f"Semana {semana['numero']}" + (f" · {semana['objetivo']}" if semana.get("objetivo") else "")
        menu = ft.PopupMenuButton(icon=ft.Icons.MORE_VERT, tooltip=f"Opciones de la semana {semana['numero']}", items=[
            ft.PopupMenuItem(content="Editar objetivo", icon=ft.Icons.EDIT_OUTLINED,
                             on_click=lambda e: self._formulario_editar_semana(semana)),
            ft.PopupMenuItem(content="Eliminar semana", icon=ft.Icons.DELETE_OUTLINE,
                             on_click=lambda e: self._eliminar_semana(semana, len(temas))),
        ])
        filas = [ft.Row(spacing=4, vertical_alignment=ft.CrossAxisAlignment.CENTER, controls=[
            ft.Text(titulo, weight=Tipografia.PESO_TITULO, expand=True), menu])]
        filas.extend(self._fila_tema(t) for t in temas)
        if not temas:
            filas.append(crear_estado_vacio("Sin temas todavía.", color=Colores.TEXTO_SECUNDARIO))
        filas.append(ft.TextButton(content="Agregar tema", icon=ft.Icons.ADD,
                                   tooltip=f"Agregar tema a la semana {semana['numero']}",
                                   on_click=lambda e, s=semana, n=len(temas): self._formulario_tema(s, n)))  # noqa: B008 (captura el valor)
        return ft.Container(bgcolor=Colores.SUPERFICIE, border_radius=16, padding=12,
                            content=ft.Column(spacing=4, controls=filas))

    def _fila_tema(self, tema):
        icono, color = ICONOS_ESTADO.get(tema["estado"], ICONOS_ESTADO["pendiente"])
        opciones = [ft.PopupMenuItem(content="Estudiar ahora", on_click=lambda e, t=tema: self._estudiar(t)),
                    ft.PopupMenuItem(content="Ver notas", on_click=lambda e, t=tema: self._ver_notas(t))]
        opciones.extend(
            ft.PopupMenuItem(content=f"Marcar como {ETIQUETAS_ESTADO[estado].lower()}",
                             on_click=lambda e, t=tema, s=estado: self._cambiar_estado(t, s))
            for estado in ESTADOS_TEMA if estado != tema["estado"])
        opciones += [ft.PopupMenuItem(content="Editar título", icon=ft.Icons.EDIT_OUTLINED,
                                      on_click=lambda e, t=tema: self._formulario_editar_tema(t)),
                     ft.PopupMenuItem(content="Eliminar tema", icon=ft.Icons.DELETE_OUTLINE,
                                      on_click=lambda e, t=tema: self._eliminar_tema(t))]
        return ft.Row(spacing=6, vertical_alignment=ft.CrossAxisAlignment.CENTER, controls=[
            ft.Icon(icono, color=color, size=20),
            ft.Column(expand=True, spacing=0, controls=[
                ft.Text(tema["titulo"]),
                ft.Text(ETIQUETAS_ESTADO.get(tema["estado"], ""), size=12, color=Colores.TEXTO_SECUNDARIO)]),
            ft.PopupMenuButton(icon=ft.Icons.MORE_VERT, tooltip=f"Opciones de {tema['titulo']}", items=opciones),
        ])

    def _ver_notas(self, tema):
        self.notas.filtrar_por_tema(tema["id"])
        self.seccion = "notas"
        self.renderizar()

    def _cambiar_estado(self, tema, estado):
        try:
            self.repo.cambiar_estado_tema(self.usuario, tema["id"], estado)
        except Exception as error:
            self.avisar(mensaje_error(error, "No se pudo actualizar el tema."), True)
            return
        premio = f" +{XP_TEMA_DOMINADO} XP." if estado == "dominado" else ""
        self.avisar(f"«{tema['titulo']}» ahora está {ETIQUETAS_ESTADO[estado].lower()}.{premio}")

    def _formulario_fase(self, orden, fase=None):
        """Crea una fase o, si se pasa ``fase``, la edita."""
        nombre = ft.TextField(label="Nombre de la fase", hint_text="Ej. Fundamentos de Python", max_length=160,
                              value=(fase or {}).get("nombre", ""))
        descripcion = ft.TextField(label="Descripción (opcional)", multiline=True, max_length=2000,
                                   value=(fase or {}).get("descripcion") or "")

        def guardar():
            if fase:
                self.repo.editar_fase(self.usuario, fase["id"], nombre.value, descripcion.value)
                return
            fila = self.repo.crear_fase(self.usuario, nombre.value, descripcion.value, orden=orden)
            self.fases_abiertas = (self.fases_abiertas or set()) | {fila["id"]}

        if fase:
            self.dialogo("Editar fase", [nombre, descripcion], guardar, "Fase actualizada.")
        else:
            self.dialogo("Nueva fase", [nombre, descripcion], guardar, "Fase creada correctamente.")

    def _eliminar_fase(self, fase, semanas, temas):
        detalle = (f"Se borrarán también sus {plural(semanas, 'semana', 'semanas')} y "
                   f"{plural(temas, 'tema', 'temas')}. " if semanas else "")
        self.confirmar("Eliminar fase", f"¿Eliminar «{fase['nombre']}»? {detalle}"
                       "Tus sesiones, notas y tarjetas se conservan, sin tema asignado.", "Eliminar",
                       lambda: self.repo.eliminar_fase(self.usuario, fase["id"]), "Fase eliminada.")

    def _formulario_editar_semana(self, semana):
        objetivo = ft.TextField(label="Objetivo de la semana (opcional)", max_length=500,
                                value=semana.get("objetivo") or "")
        self.dialogo(f"Editar semana {semana['numero']}", [objetivo],
                     lambda: self.repo.editar_semana(self.usuario, semana["id"], objetivo.value),
                     "Semana actualizada.")

    def _eliminar_semana(self, semana, temas):
        detalle = f"Se borrarán también sus {plural(temas, 'tema', 'temas')}. " if temas else ""
        self.confirmar("Eliminar semana", f"¿Eliminar la semana {semana['numero']}? {detalle}"
                       "Tus sesiones, notas y tarjetas se conservan, sin tema asignado.", "Eliminar",
                       lambda: self.repo.eliminar_semana(self.usuario, semana["id"]), "Semana eliminada.")

    def _formulario_editar_tema(self, tema):
        titulo = ft.TextField(label="Tema", max_length=160, value=tema["titulo"])
        self.dialogo("Editar tema", [titulo],
                     lambda: self.repo.editar_tema(self.usuario, tema["id"], titulo.value),
                     "Tema actualizado.")

    def _eliminar_tema(self, tema):
        self.confirmar("Eliminar tema", f"¿Eliminar «{tema['titulo']}»? Sus sesiones, notas y tarjetas "
                       "se conservan, sin tema asignado.", "Eliminar",
                       lambda: self.repo.eliminar_tema(self.usuario, tema["id"]), "Tema eliminado.")

    def _formulario_semana(self, fase, numero):
        objetivo = ft.TextField(label="Objetivo de la semana (opcional)",
                                hint_text="Ej. Dominar listas y diccionarios", max_length=500)
        self.dialogo(f"Semana {numero} · {fase['nombre']}", [objetivo],
                      lambda: self.repo.crear_semana(self.usuario, fase["id"], numero, objetivo.value),
                      "Semana agregada correctamente.")

    def _formulario_tema(self, semana, orden):
        titulo = ft.TextField(label="Tema", hint_text="Ej. Comprensión de listas", max_length=160)
        self.dialogo(f"Nuevo tema · Semana {semana['numero']}", [titulo],
                      lambda: self.repo.crear_tema(self.usuario, semana["id"], titulo.value, orden=orden),
                      "Tema agregado correctamente.")

    # ------------------------------------------------------------- sesión
    def _estudiar(self, tema):
        """Desde la Ruta: inicia la sesión con ese tema y abre la subsección Sesión."""
        self.tema_elegido = tema["id"]
        self.seccion = "sesion"
        self._iniciar()

    def _iniciar_desde_selector(self):
        if self._selector_tema is not None:
            self.tema_elegido = self._selector_tema.value or SIN_TEMA
        self._iniciar()

    def _iniciar(self):
        tema_id = None if self.tema_elegido == SIN_TEMA else self.tema_elegido
        try:
            if self.repo.sesion_abierta(self.usuario):
                self.avisar("Ya tienes una sesión de estudio en curso.", True)
                return
            self.repo.iniciar_sesion(self.usuario, tema_id, ahora=self.reloj())
        except Exception as error:
            if isinstance(error, APIError) and str(error.code or "") == "23505":
                self.avisar("Ya tienes una sesión de estudio en curso.", True)
            else:
                self.avisar(mensaje_error(error, "No se pudo iniciar la sesión de estudio."), True)
            return
        self.borrador_nota = ""
        self.avisar("Sesión de estudio iniciada.")

    def _vista_sesion(self):
        sesion = self.repo.sesion_abierta(self.usuario)
        temas = self.repo.listar_temas(self.usuario)
        titulos = {t["id"]: t["titulo"] for t in temas}
        desde = datetime.combine(fecha_hoy(), time.min, ZONA)
        de_hoy = [s for s in self.repo.sesiones_entre(self.usuario, desde, desde + timedelta(days=1))
                  if s.get("fin") and s.get("duracion_seg")]

        if sesion:
            controles = self._sesion_en_curso(sesion, titulos)
        else:
            self._parar_reloj()
            controles = self._preparar_sesion(temas)

        total = sum(int(s["duracion_seg"]) for s in de_hoy)
        controles.append(ft.Divider(color=Colores.SUPERFICIE_ELEVADA))
        controles.append(ft.Text(f"Hoy: {formato_duracion(total)} · {plural(len(de_hoy), 'sesión', 'sesiones')}",
                                 weight=Tipografia.PESO_TITULO))
        for s in reversed(de_hoy):
            hora = instante(s["inicio"]).astimezone(ZONA).strftime("%H:%M")
            detalle = [ft.Text(f"{hora} · {titulos.get(s.get('tema_id'), 'Sin tema concreto')}"),
                       ft.Text(formato_duracion(s["duracion_seg"]), size=12, color=Colores.TEXTO_SECUNDARIO)]
            if s.get("nota"):
                detalle.append(ft.Text(s["nota"], size=12, color=Colores.TEXTO_SECUNDARIO))
            controles.append(ft.Container(bgcolor=Colores.SUPERFICIE_ELEVADA, border_radius=14, padding=10,
                                          content=ft.Row(controls=[
                                              ft.Column(spacing=2, expand=True, controls=detalle),
                                              self._menu_sesion(s, temas, hora)])))
        if not de_hoy:
            controles.append(crear_estado_vacio("Todavía no has registrado sesiones hoy.",
                                                color=Colores.TEXTO_SECUNDARIO))
        return controles

    def _menu_sesion(self, sesion, temas, hora):
        return ft.PopupMenuButton(icon=ft.Icons.MORE_VERT, tooltip=f"Opciones de la sesión de las {hora}", items=[
            ft.PopupMenuItem(content="Editar", icon=ft.Icons.EDIT_OUTLINED,
                             on_click=lambda e: self._formulario_editar_sesion(sesion, temas)),
            ft.PopupMenuItem(content="Eliminar", icon=ft.Icons.DELETE_OUTLINE,
                             on_click=lambda e: self._eliminar_sesion(sesion, hora)),
        ])

    def _formulario_editar_sesion(self, sesion, temas):
        tema = self.selector_tema(temas, sesion.get("tema_id") or SIN_TEMA)
        nota = ft.TextField(label="Nota (opcional)", multiline=True, max_length=2000, value=sesion.get("nota") or "")

        def guardar():
            tema_id = None if tema.value in (None, SIN_TEMA) else tema.value
            self.repo.editar_sesion(self.usuario, sesion["id"], nota.value, tema_id)

        self.dialogo("Editar sesión", [tema, nota], guardar, "Sesión actualizada.")

    def _eliminar_sesion(self, sesion, hora):
        self.confirmar("Eliminar sesión",
                       f"¿Eliminar la sesión de las {hora} ({formato_duracion(sesion['duracion_seg'])})? "
                       "Dejará de contar en tus horas de estudio. La victoria que generó se conserva.",
                       "Eliminar", lambda: self.repo.eliminar_sesion(self.usuario, sesion["id"]),
                       "Sesión eliminada.")

    def _preparar_sesion(self, temas):
        self._selector_tema = self.selector_tema(temas, self.tema_elegido, "¿Qué vas a estudiar?")
        self.tema_elegido = self._selector_tema.value
        controles = [self._selector_tema]
        if not temas:
            controles.append(ft.Text("Consejo: crea temas en Ruta para ver en qué inviertes tu tiempo.",
                                     size=12, color=Colores.TEXTO_SECUNDARIO))
        controles.append(ft.Button(content="Empezar a estudiar", icon=ft.Icons.PLAY_ARROW,
                                   bgcolor=Colores.PROGRESO, color=Colores.FONDO,
                                   on_click=lambda e: self._iniciar_desde_selector()))
        return controles

    def _sesion_en_curso(self, sesion, titulos):
        self._selector_tema = None
        self._sesion = sesion
        inicio = instante(sesion["inicio"])
        self._texto_reloj = ft.Text(self._texto_transcurrido(), size=40, weight=ft.FontWeight.BOLD,
                                    color=Colores.TEXTO)
        nota = ft.TextField(label="Nota breve (opcional)", hint_text="¿Qué aprendiste en esta sesión?",
                            value=self.borrador_nota, multiline=True, max_length=2000,
                            on_change=lambda e: setattr(self, "borrador_nota", e.control.value or ""))
        self._iniciar_reloj()
        return [
            ft.Text("SESIÓN EN CURSO", size=12, color=Colores.PROGRESO, weight=Tipografia.PESO_TITULO),
            ft.Text(titulos.get(sesion.get("tema_id"), "Sin tema concreto"), size=18,
                    weight=Tipografia.PESO_TITULO),
            # Reloj dentro de un círculo verde, como el anillo de Inicio.
            ft.Row(alignment=ft.MainAxisAlignment.CENTER, controls=[ft.Container(
                width=200, height=200, border_radius=100, bgcolor=Colores.PROGRESO_SUAVE,
                border=ft.Border.all(10, Colores.PROGRESO), alignment=ft.Alignment.CENTER,
                content=ft.Column(tight=True, spacing=2, horizontal_alignment=ft.CrossAxisAlignment.CENTER, controls=[
                    ft.Semantics(label="Tiempo de estudio transcurrido", content=self._texto_reloj),
                    ft.Text(f"desde las {inicio.astimezone(ZONA):%H:%M}", size=12,
                            color=Colores.TEXTO_SOBRE_VERDE),
                ]))]),
            nota,
            *self._integracion_al_terminar(),
            ft.Row(wrap=True, controls=[
                ft.Button(content="Terminar y guardar", icon=ft.Icons.STOP, bgcolor=Colores.PROGRESO,
                          color=Colores.FONDO,
                          on_click=lambda e: self._terminar(sesion, nota.value, titulos.get(sesion.get("tema_id")))),
                ft.TextButton(content="Descartar", icon=ft.Icons.DELETE_OUTLINE,
                              on_click=lambda e: self._confirmar_descarte(sesion)),
            ]),
        ]

    def _integracion_al_terminar(self):
        """Selector de hábito y explicación de la victoria automática."""
        self._selector_habito = None
        if self.repo_app is None:
            return []
        controles = [ft.Text(f"Al terminar, si estudiaste {SEGUNDOS_MINIMOS_VICTORIA // 60} min o más, "
                             f"se sumará una victoria en {CATEGORIA_VICTORIA_ESTUDIO}.",
                             size=12, color=Colores.TEXTO_SECUNDARIO)]
        try:
            hoy = self.hoy()
            habitos = [h for h in self.repo_app.consultar_habitos(self.usuario, solo_activos=True)
                       if programado(h, hoy)]
        except Exception:
            return controles  # Sin hábitos disponibles la sesión se guarda igual.
        if habitos:
            claves = {h["id"] for h in habitos}
            self._selector_habito = ft.Dropdown(
                label="Al terminar, marcar el hábito",
                value=self.habito_elegido if self.habito_elegido in claves else SIN_HABITO,
                options=[ft.DropdownOption(key=SIN_HABITO, text="Ninguno"),
                         *(ft.DropdownOption(key=h["id"], text=h["nombre"]) for h in habitos)])
            self._nombres_habito = {h["id"]: h["nombre"] for h in habitos}
            controles.insert(0, self._selector_habito)
        return controles

    def _terminar(self, sesion, nota, tema_titulo=None):
        habito_id = None
        if self._selector_habito is not None:
            self.habito_elegido = self._selector_habito.value or SIN_HABITO
            habito_id = None if self.habito_elegido == SIN_HABITO else self.habito_elegido
        self._parar_reloj()
        try:
            fila = self.repo.terminar_sesion(self.usuario, sesion, nota or "", ahora=self.reloj())
        except Exception as error:
            self.avisar(mensaje_error(error, "No se pudo guardar la sesión de estudio."), True)
            return
        self.borrador_nota = ""
        duracion = int(fila["duracion_seg"])
        mensajes, fallos = [f"Sesión guardada: {formato_duracion(duracion)} de estudio (+{duracion // 60} XP)."], []
        if self.repo_app is not None:
            hoy = self.hoy().isoformat()
            if merece_victoria(duracion):
                try:
                    self.repo_app.crear_victoria(
                        usuario_id=self.usuario, fecha=hoy, titulo=titulo_victoria_estudio(tema_titulo, duracion),
                        categoria=CATEGORIA_VICTORIA_ESTUDIO, es_prioridad=False, completada=True)
                    mensajes.append(f"Nueva victoria en {CATEGORIA_VICTORIA_ESTUDIO}.")
                except Exception:
                    fallos.append("no se pudo crear la victoria")
            if habito_id:
                try:
                    self.repo_app.guardar_marca_habito(usuario_id=self.usuario, habito_id=habito_id,
                                                       fecha=hoy, completado=True)
                    mensajes.append(f"Hábito «{self._nombres_habito.get(habito_id, '')}» marcado.")
                except Exception:
                    fallos.append("no se pudo marcar el hábito")
        if fallos:
            mensajes.append("Pero " + " y ".join(fallos) + "; puedes hacerlo a mano.")
        self.avisar(" ".join(mensajes), bool(fallos))

    def _confirmar_descarte(self, sesion):
        def descartar(e):
            self.page.pop_dialog()
            self._parar_reloj()
            try:
                self.repo.descartar_sesion(self.usuario, sesion["id"])
            except Exception as error:
                self.avisar(mensaje_error(error, "No se pudo descartar la sesión."), True)
                return
            self.borrador_nota = ""
            self.avisar("Sesión descartada; no se guardó tiempo.")

        self.page.show_dialog(ft.AlertDialog(
            modal=True, bgcolor=Colores.SUPERFICIE, title=ft.Text("Descartar sesión"),
            content=ft.Text("Se eliminará esta sesión y no se guardará el tiempo estudiado."),
            actions=[ft.TextButton(content="Cancelar", on_click=lambda e: self.page.pop_dialog()),
                     ft.Button(content="Descartar", on_click=descartar)]))

    # --------------------------------------------------------------- reloj
    def _texto_transcurrido(self):
        if not self._sesion:
            return formato_reloj(0)
        segundos = (self.reloj() - instante(self._sesion["inicio"])).total_seconds()
        return formato_reloj(max(0, int(segundos)))

    def _iniciar_reloj(self):
        if self._reloj_activo:
            return  # La tarea en marcha usará el nuevo texto del reloj.
        self._generacion_reloj += 1
        self._reloj_activo = True
        self.page.run_task(self._latir, self._generacion_reloj)

    def _parar_reloj(self):
        self._generacion_reloj += 1
        self._reloj_activo = False
        self._texto_reloj = None
        self._sesion = None

    async def _latir(self, generacion):
        try:
            while generacion == self._generacion_reloj and self._texto_reloj is not None:
                await asyncio.sleep(1)
                if generacion != self._generacion_reloj or self._texto_reloj is None:
                    return
                self._texto_reloj.value = self._texto_transcurrido()
                try:
                    self._texto_reloj.update()
                except Exception:
                    pass  # El texto ya no está en la página; el siguiente render pone otro.
        finally:
            if generacion == self._generacion_reloj:
                self._reloj_activo = False

    # --------------------------------------------------------------- panel
    def _cambiar_semana(self, delta):
        self.desplazamiento_semana = min(0, self.desplazamiento_semana + delta)
        self.renderizar()

    def _vista_panel(self):
        lunes = lunes_de(fecha_hoy()) + timedelta(weeks=self.desplazamiento_semana)
        desde, hasta = rango_semana(lunes)
        sesiones = self.repo.sesiones_entre(self.usuario, desde, hasta)
        temas = self.repo.listar_temas(self.usuario)
        por_dia = segundos_por_dia(sesiones, lunes)
        total = sum(por_dia)
        cerradas = sum(1 for s in sesiones if s.get("fin"))
        dominados, total_temas = progreso_temas(temas)
        domingo = lunes + timedelta(days=6)
        titulo = ("Esta semana" if self.desplazamiento_semana == 0
                  else f"Del {lunes:%d/%m} al {domingo:%d/%m/%Y}")

        controles = [
            ft.Row(vertical_alignment=ft.CrossAxisAlignment.CENTER, controls=[
                ft.IconButton(icon=ft.Icons.CHEVRON_LEFT, tooltip="Semana anterior",
                              on_click=lambda e: self._cambiar_semana(-1)),
                ft.Text(titulo, expand=True, text_align=ft.TextAlign.CENTER, weight=Tipografia.PESO_TITULO),
                ft.IconButton(icon=ft.Icons.CHEVRON_RIGHT, tooltip="Semana siguiente",
                              disabled=self.desplazamiento_semana == 0,
                              on_click=lambda e: self._cambiar_semana(1)),
            ]),
            cuadricula_metricas([
                ("Tiempo de estudio", formato_duracion(total), ft.Icons.TIMER_OUTLINED, Colores.PROGRESO),
                ("Sesiones", str(cerradas), ft.Icons.PLAY_CIRCLE_OUTLINE, Colores.PROGRESO),
                ("Días con estudio", f"{sum(1 for s in por_dia if s)}/7", ft.Icons.CALENDAR_TODAY, Colores.PRIORIDAD),
                ("Temas dominados", f"{dominados}/{total_temas}", ft.Icons.SCHOOL_OUTLINED, Colores.PRIORIDAD),
            ]),
        ]
        maximo = max(por_dia) or 1
        hoy = fecha_hoy()
        for indice, segundos in enumerate(por_dia):
            dia = lunes + timedelta(days=indice)
            color = Colores.PROGRESO if dia != hoy else Colores.PRIORIDAD
            controles.append(ft.Row(spacing=8, vertical_alignment=ft.CrossAxisAlignment.CENTER, controls=[
                ft.Column(width=56, spacing=0, controls=[
                    ft.Text(DIAS_CORTOS[indice], weight=Tipografia.PESO_TITULO),
                    ft.Text(dia.strftime("%d/%m"), size=11, color=Colores.TEXTO_SECUNDARIO)]),
                ft.Column(expand=True, spacing=4, controls=[
                    ft.Text(formato_duracion(segundos), size=12,
                            color=Colores.TEXTO if segundos else Colores.TEXTO_SECUNDARIO),
                    progreso_inicio(segundos / maximo, color, f"Estudio del {DIAS_CORTOS[indice]}",
                                    formato_duracion(segundos))]),
            ]))
        if not total:
            controles.append(crear_estado_vacio("No hay sesiones registradas en esta semana.",
                                                color=Colores.TEXTO_SECUNDARIO))
        controles.insert(2, seccion_inicio("Meta semanal", ft.Icons.FLAG_OUTLINED, Colores.PROGRESO, [
            meta_semanal(total, self.meta_minutos, dias_restantes_semana(hoy, lunes), self._cambiar_meta)]))
        if self.juego is not None:
            controles.insert(3, seccion_inicio("Insignias", ft.Icons.MILITARY_TECH, Colores.PRIORIDAD,
                                               [vitrina_insignias(self.juego["insignias"])]))
            controles.append(self._seccion_simulador())
        return controles
