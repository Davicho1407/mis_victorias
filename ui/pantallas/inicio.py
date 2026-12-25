"""Pantalla Inicio (propuesta D): frase del día, anillo del día, cifras,
prioridades, hábitos para tocar, siguiente tarea y evento, y al final las
victorias adicionales y el cierre diario plegados. El botón flotante "+"
abre la ventana "Nueva victoria"."""

from datetime import datetime, time, timedelta

import flet as ft

from logica import DIAS_RACHA, ZONA, contadores, fecha_hoy, programado, racha_general, racha_habito
from logica_aprendizaje import formato_duracion, segundos_por_dia
from services.errores_datos import mensaje_error_datos
from services.paralelo import en_paralelo
from services.repositorio_eventos import convertir_instante
from ui.carrusel_frases import CarruselFrases
from ui.componentes_avisos import crear_aviso
from ui.componentes_estados import crear_estado_vacio
from ui.componentes_inicio import (anillo_dia, barra_tramos, circulo_habito, encabezado_seccion,
                                   fila_prioridad, tarjeta, tarjeta_cifra, tarjeta_mini)
from ui.diseno_premium import fecha_legible, saludo_por_hora
from ui.pantallas.contexto import PANTALLA_AGENDA
from ui.tema import Colores


class PantallaInicio:
    def __init__(self, ctx, acciones):
        self.ctx = ctx
        self.acciones = acciones
        self.reiniciar()

    def reiniciar(self):
        """Olvida borradores y secciones abiertas (al cerrar sesión)."""
        self.carrusel = None
        self.borrador_cierre = None
        self.campos_cierre = None
        self.plegables = {"cierre": False, "adicionales": False}

    def encabezado(self):
        """Título y subtítulo de la barra superior en Inicio."""
        return saludo_por_hora(datetime.now(ZONA).hour), fecha_legible(fecha_hoy())

    def boton_flotante(self):
        return ft.FloatingActionButton(icon=ft.Icons.ADD, tooltip="Nueva victoria",
                                       bgcolor=Colores.PROGRESO, foreground_color=Colores.FONDO,
                                       shape=ft.RoundedRectangleBorder(radius=20),
                                       on_click=self.acciones.crear_victoria)

    def guardar_borradores(self):
        """Antes de redibujar, conserva lo que el usuario estaba escribiendo."""
        if self.campos_cierre is not None:
            valores = (self.campos_cierre[0].value or "", self.campos_cierre[1].value or "")
            if valores != self.campos_cierre[2]:
                self.borrador_cierre = valores
            self.campos_cierre = None

    # ----------------------------------------------------------------- datos
    def _consultas(self):
        """Todas las consultas de Inicio, para lanzarlas a la vez."""
        ctx, usuario_id, hoy = self.ctx, self.ctx.usuario_id, self.ctx.hoy()
        desde = datetime.combine(fecha_hoy(), time.min, ZONA)
        return en_paralelo(
            victorias=lambda: ctx.repo.consultar_victorias(usuario_id, hoy, hoy),
            habitos=lambda: ctx.repo.consultar_habitos(usuario_id, solo_activos=True),
            marcas=lambda: ctx.repo.consultar_marcas(  # también para las rachas
                usuario_id, (fecha_hoy() - timedelta(days=DIAS_RACHA - 1)).isoformat(), hoy),
            cierre=lambda: ctx.repo.consultar_cierre(usuario_id, hoy),
            tareas=lambda: ctx.repo_tareas.consultar(usuario_id, fecha=fecha_hoy(), estado=False),
            eventos=lambda: ctx.repo_eventos.proximos(usuario_id),
            estudio=lambda: ctx.repo_aprendizaje.sesiones_entre(usuario_id, desde, desde + timedelta(days=1)),
        )

    def _estudio_hoy(self, resultado):
        """Tiempo de estudio de hoy, o "—" si no se puede consultar."""
        try:
            return formato_duracion(segundos_por_dia(resultado.valor(), fecha_hoy())[0])
        except Exception:
            return "—"

    def _tarjeta_tareas(self, ir_agenda, resultado):
        ctx = self.ctx

        def completar(item_id, valor):
            try:
                ctx.repo_tareas.completar(ctx.usuario_id, item_id, valor)
                ctx.notificar("Tarea actualizada correctamente.")
            except Exception as error:
                ctx.notificar(mensaje_error_datos(error, "No se pudo actualizar la tarea."), True)
            ctx.renderizar()

        try:
            tareas_hoy, hay_mas = resultado.valor()
            valor = str(len(tareas_hoy)) + ("+" if hay_mas else "")
            if tareas_hoy:
                t = tareas_hoy[0]
                controles = [ft.Row(spacing=4, controls=[
                    ft.Checkbox(value=False, on_change=lambda e, i=t["id"]: completar(i, bool(e.control.value))),
                    ft.Text(t["titulo"], size=14, weight=ft.FontWeight.W_600, expand=True),
                ])]
            else:
                controles = [crear_estado_vacio("No hay tareas pendientes para hoy.")]
        except Exception as error:
            valor = "Error"
            controles = [crear_aviso(mensaje_error_datos(error, "No se pudieron consultar las tareas."), tipo="error")]
        etiqueta = "Tareas de hoy" + (f" · {valor}" if valor not in ("0", "Error") else "")
        return valor, tarjeta_mini(etiqueta, controles, ft.TextButton(content="Ver Agenda", on_click=ir_agenda))

    def _tarjeta_evento(self, ir_agenda, resultado):
        try:
            eventos, _ = resultado.valor()
            if eventos:
                ev = eventos[0]
                inicio = convertir_instante(ev["inicio"]).astimezone(ZONA)
                cuando = inicio.strftime("%H:%M") if inicio.date() == fecha_hoy() else inicio.strftime("%d/%m %H:%M")
                controles = [ft.Text(ev["titulo"], size=14, weight=ft.FontWeight.W_600),
                             ft.Text(cuando + (f" · {ev['ubicacion']}" if ev.get("ubicacion") else ""),
                                     size=12, color=Colores.PRIORIDAD)]
            else:
                controles = [crear_estado_vacio("No hay próximos eventos.")]
        except Exception as error:
            controles = [crear_aviso(mensaje_error_datos(error, "No se pudieron consultar los eventos."), tipo="error")]
        return tarjeta_mini("Próximo evento", controles, ft.TextButton(content="Abrir Agenda", on_click=ir_agenda))

    # ------------------------------------------------------------- pantalla
    def construir(self):
        ctx, acciones = self.ctx, self.acciones
        repo, usuario_id, hoy = ctx.repo, ctx.usuario_id, ctx.hoy()
        if self.carrusel is None or self.carrusel.usuario != usuario_id:
            self.carrusel = CarruselFrases(ctx.page, usuario_id, ctx.renderizar)

        def alternar(nombre, e):
            self.plegables[nombre] = bool(e.control.expanded)

        def ir_agenda(e):
            ctx.ir_a(PANTALLA_AGENDA)

        datos = self._consultas()
        victorias = datos["victorias"].valor()
        principales = [t for t in victorias if t["es_prioridad"]]
        extras = [t for t in victorias if not t["es_prioridad"]]
        pri_hechas, _ = contadores(principales)
        ctx.registrar_progreso("prioridades", pri_hechas, 3)
        extras_hechas, _ = contadores(extras)
        activos = datos["habitos"].valor()
        rutinas = [h for h in activos if programado(h, fecha_hoy())]
        marcas = datos["marcas"].valor()
        racha = racha_general(activos, marcas, fecha_hoy())
        hab_hechos = sum((h["id"], hoy) in marcas for h in rutinas)
        ctx.registrar_progreso("habitos", hab_hechos, len(rutinas), racha)
        cierre = datos["cierre"].valor()
        valor_tareas, tarjeta_tareas = self._tarjeta_tareas(ir_agenda, datos["tareas"])

        prioridades = tarjeta([
            encabezado_seccion("Tus 3 prioridades", f"{pri_hechas} de 3", Colores.PRIORIDAD),
            barra_tramos(pri_hechas, 3, Colores.PRIORIDAD),
            *(fila_prioridad(
                str(t.get("titulo") or "(Sin título)"), str(t.get("categoria") or "Personal"),
                bool(t.get("completada", False)),
                lambda e, item=t: acciones.cambiar_estado_victoria(item["id"], bool(e.control.value)),
                lambda e, item=t: acciones.cambiar_prioridad(item["id"], False),
                lambda e, item=t: acciones.editar_victoria(item["id"], str(item.get("titulo") or "(Sin título)")),
                lambda e, item=t: acciones.eliminar_victoria(item["id"], str(item.get("titulo") or "(Sin título)")))
              for t in principales),
            *([crear_estado_vacio("Toca + para elegir hasta tres resultados importantes para hoy.")]
              if not principales else []),
        ])

        habitos = [
            encabezado_seccion("Hábitos de hoy",
                               f"{hab_hechos} de {len(rutinas)}" + (f" · 🔥 {racha}" if racha else ""),
                               Colores.PROGRESO),
            ft.Row(scroll=ft.ScrollMode.AUTO, spacing=8, controls=[
                circulo_habito(h["id"], h["nombre"], (h["id"], hoy) in marcas, acciones.cambiar_estado_habito,
                               racha_habito(h, marcas, fecha_hoy()))
                for h in rutinas
            ]) if rutinas else crear_estado_vacio("Crea tus hábitos recurrentes en la pestaña Hábitos."),
        ]

        logros = ft.TextField(
            label="¿Qué conseguí hoy?", hint_text="Una victoria concreta, incluso si fue pequeña",
            value=self.borrador_cierre[0] if self.borrador_cierre is not None else cierre.get("logros", ""),
            multiline=True, min_lines=2, max_lines=4, max_length=2000, scroll_padding=80)
        siguiente = ft.TextField(
            label="¿Qué voy a mejorar mañana?", hint_text="Escribe un siguiente paso alcanzable",
            value=self.borrador_cierre[1] if self.borrador_cierre is not None else cierre.get("siguiente_paso", ""),
            multiline=True, min_lines=2, max_lines=4, max_length=2000, scroll_padding=80)
        self.campos_cierre = (logros, siguiente, (logros.value or "", siguiente.value or ""))

        def guardar_cierre(e):
            try:
                repo.guardar_cierre(usuario_id=usuario_id, fecha=ctx.hoy(),
                                    logros=logros.value, siguiente_paso=siguiente.value)
                self.borrador_cierre = None
                self.campos_cierre = None
                ctx.notificar("Cierre diario guardado correctamente.")
            except Exception as error:
                self.borrador_cierre = (logros.value, siguiente.value)
                ctx.notificar(mensaje_error_datos(error, "No se pudo guardar el cierre diario."), True)
            ctx.renderizar()

        def plegable(clave, titulo, subtitulo, icono, controles):
            forma = ft.RoundedRectangleBorder(radius=24)
            return ft.ExpansionTile(
                title=titulo, subtitle=subtitulo, leading=icono, bgcolor=Colores.SUPERFICIE,
                collapsed_bgcolor=Colores.SUPERFICIE, icon_color=Colores.PROGRESO,
                collapsed_icon_color=Colores.PROGRESO, maintain_state=True, shape=forma, collapsed_shape=forma,
                expanded=self.plegables[clave], on_change=lambda e: alternar(clave, e),
                controls_padding=16, controls=controles)

        return [
            self.carrusel.construir(),
            anillo_dia(hab_hechos, len(rutinas), pri_hechas),
            ft.Row(spacing=10, controls=[
                tarjeta_cifra(ft.Icons.STAR_OUTLINE, Colores.PRIORIDAD, Colores.PRIORIDAD_SUAVE,
                              str(len(victorias)), "Victorias"),
                tarjeta_cifra(ft.Icons.CHECK_BOX_OUTLINED, Colores.PROGRESO, Colores.PROGRESO_SUAVE,
                              valor_tareas, "Tareas"),
                tarjeta_cifra(ft.Icons.SCHEDULE, Colores.PRIORIDAD, Colores.PRIORIDAD_SUAVE,
                              self._estudio_hoy(datos["estudio"]), "Estudio"),
            ]),
            prioridades,
            *habitos,
            ft.Row(spacing=10, vertical_alignment=ft.CrossAxisAlignment.START,
                   controls=[tarjeta_tareas, self._tarjeta_evento(ir_agenda, datos["eventos"])]),
            plegable("adicionales", f"Victorias adicionales · {extras_hechas}/{len(extras)}",
                     "Logros de hoy fuera de tus prioridades", ft.Icons.STAR_OUTLINE, [
                *(acciones.tarjeta_victoria(t) for t in extras),
                *([crear_estado_vacio("Aún no agregaste victorias adicionales.")] if not extras else []),
            ]),
            plegable("cierre", "Cierre diario · 2 minutos", "Reflexiona y planifica mañana", ft.Icons.EDIT_NOTE,
                     [logros, siguiente, ft.Button(content="Guardar reflexión", on_click=guardar_cierre)]),
        ]
