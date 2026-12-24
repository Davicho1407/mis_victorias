"""Subsección Repaso de Aprender: tarjetas con repetición espaciada (SM-2).

La cola no se guarda en memoria: en cada render se piden las tarjetas que
tocan hoy. Al responder, la tarjeta se reprograma hacia el futuro y sale
sola de la cola, así que siempre se muestra la primera pendiente.
"""
import flet as ft

from logica_aprendizaje import CALIFICACIONES, formato_intervalo, programar_repaso
from ui.componentes_estados import crear_estado_vacio
from ui.tema import Colores, Tipografia


def _fecha_corta(valor):
    anio, mes, dia = str(valor)[:10].split("-")
    return f"{dia}/{mes}/{anio}"


class VistaRepaso:
    def __init__(self, ctrl):
        self.c = ctrl
        self.mostrar_respuesta = False
        self.tarjeta_visible = None
        self.lista_abierta = False

    def construir(self):
        c = self.c
        hoy = c.hoy()
        pendientes = c.repo.tarjetas_pendientes(c.usuario, hoy)
        todas = c.repo.listar_tarjetas(c.usuario)
        temas = c.repo.listar_temas(c.usuario)
        titulos = {t["id"]: t["titulo"] for t in temas}

        controles = [
            ft.Button(content="Nueva tarjeta", icon=ft.Icons.ADD, on_click=lambda e: self.formulario(temas)),
            ft.Text(f"Para hoy: {len(pendientes)} · Total: {len(todas)}", weight=Tipografia.PESO_TITULO),
        ]
        if pendientes:
            controles.append(self._tarjeta_activa(pendientes[0], titulos, hoy))
        elif todas:
            proxima = min(str(t["proxima_revision"]) for t in todas)
            controles.append(crear_estado_vacio(
                f"Estás al día: no hay tarjetas para hoy. El próximo repaso es el {_fecha_corta(proxima)}."))
        else:
            controles.append(crear_estado_vacio(
                "Crea tarjetas de pregunta y respuesta, o conviértelas desde tus notas."))
        if todas:
            controles.append(self._lista(todas, titulos, temas))
        return controles

    # ------------------------------------------------------------ repasar
    def _tarjeta_activa(self, tarjeta, titulos, hoy):
        if self.tarjeta_visible != tarjeta["id"]:
            self.tarjeta_visible, self.mostrar_respuesta = tarjeta["id"], False
        contenido = [
            ft.Text(titulos.get(tarjeta.get("tema_id"), "Sin tema").upper(), size=12, color=Colores.PRIORIDAD,
                    weight=Tipografia.PESO_TITULO),
            ft.Text(tarjeta["frente"], size=20, weight=Tipografia.PESO_TITULO, selectable=True),
        ]
        if self.mostrar_respuesta:
            botones = []
            for etiqueta, calidad in CALIFICACIONES:
                *_, intervalo, _ = programar_repaso(tarjeta["facilidad"], int(tarjeta["repeticiones"]),
                                                    int(tarjeta["intervalo_dias"]), calidad, hoy)
                botones.append(ft.Button(
                    content=f"{etiqueta} · {formato_intervalo(intervalo)}", data=calidad,
                    bgcolor=Colores.PROGRESO if calidad >= 4 else Colores.SUPERFICIE,
                    color=Colores.FONDO if calidad >= 4 else Colores.TEXTO,
                    on_click=lambda e, q=calidad: self._responder(tarjeta, q)))
            contenido += [ft.Divider(color=Colores.SUPERFICIE),
                          ft.Text(tarjeta["reverso"], selectable=True),
                          ft.Text("¿Qué tal la recordaste?", size=12, color=Colores.TEXTO_SECUNDARIO),
                          ft.Row(wrap=True, spacing=6, run_spacing=6, controls=botones)]
        else:
            contenido.append(ft.Button(content="Mostrar respuesta", icon=ft.Icons.VISIBILITY_OUTLINED,
                                       on_click=lambda e: self._revelar()))
        return ft.Container(bgcolor=Colores.SUPERFICIE_ELEVADA, border_radius=24, padding=18,
                            border=ft.Border.all(1, Colores.PRIORIDAD),
                            content=ft.Column(spacing=10, controls=contenido))

    def _revelar(self):
        self.mostrar_respuesta = True
        self.c.renderizar()

    def _responder(self, tarjeta, calidad):
        c = self.c
        try:
            c.repo.responder_tarjeta(c.usuario, tarjeta, calidad, c.hoy())
        except Exception as error:
            c.avisar(c.mensaje_error(error, "No se pudo guardar tu respuesta."), True)
            return
        self.mostrar_respuesta = False
        c.avisar("")  # limpia avisos anteriores sin mostrar uno por tarjeta

    # --------------------------------------------------------- gestionar
    def _lista(self, todas, titulos, temas):
        filas = []
        for t in todas:
            menu = ft.PopupMenuButton(icon=ft.Icons.MORE_VERT, tooltip=f"Opciones de {t['frente'][:40]}", items=[
                ft.PopupMenuItem(content="Editar", on_click=lambda e, x=t: self.formulario(temas, x)),
                ft.PopupMenuItem(content="Eliminar", on_click=lambda e, x=t: self._confirmar_eliminar(x)),
            ])
            filas.append(ft.Row(vertical_alignment=ft.CrossAxisAlignment.CENTER, controls=[
                ft.Column(expand=True, spacing=0, controls=[
                    ft.Text(t["frente"], max_lines=2),
                    ft.Text(f"{titulos.get(t.get('tema_id'), 'Sin tema')} · próximo repaso "
                            f"{_fecha_corta(t['proxima_revision'])}", size=12, color=Colores.TEXTO_SECUNDARIO)]),
                menu]))

        def alternar(e):
            self.lista_abierta = bool(e.control.expanded)

        return ft.ExpansionTile(title=f"Mis tarjetas ({len(todas)})", expanded=self.lista_abierta,
                                on_change=alternar, bgcolor=Colores.SUPERFICIE_ELEVADA,
                                collapsed_bgcolor=Colores.SUPERFICIE_ELEVADA, maintain_state=True,
                                shape=ft.RoundedRectangleBorder(radius=18),
                                collapsed_shape=ft.RoundedRectangleBorder(radius=18),
                                controls_padding=12, controls=filas)

    def formulario(self, temas, tarjeta=None, desde_nota=None):
        """Crear o editar una tarjeta. desde_nota rellena pregunta y respuesta con una nota."""
        c = self.c
        tarjeta = tarjeta or {}
        nota = desde_nota or {}
        frente = ft.TextField(label="Pregunta", value=tarjeta.get("frente") or nota.get("titulo", ""),
                              multiline=True, max_length=500)
        reverso = ft.TextField(label="Respuesta", value=tarjeta.get("reverso") or (nota.get("contenido") or "")[:2000],
                               multiline=True, min_lines=3, max_lines=10, max_length=2000)
        tema = c.selector_tema(temas, tarjeta.get("tema_id") or nota.get("tema_id") or c.SIN_TEMA)
        nota_id = tarjeta.get("nota_id") or nota.get("id")

        def guardar():
            tema_id = None if tema.value in (None, c.SIN_TEMA) else tema.value
            if tarjeta.get("id"):
                c.repo.editar_tarjeta(c.usuario, tarjeta["id"], frente.value, reverso.value, tema_id, nota_id)
            else:
                c.repo.crear_tarjeta(c.usuario, frente.value, reverso.value, c.hoy(), tema_id, nota_id)

        c.dialogo("Editar tarjeta" if tarjeta.get("id") else "Nueva tarjeta", [frente, reverso, tema],
                  guardar, "Tarjeta guardada correctamente.")

    def _confirmar_eliminar(self, tarjeta):
        c = self.c
        c.confirmar("Eliminar tarjeta", "¿Eliminar esta tarjeta y su historial de repasos?", "Eliminar",
                    lambda: c.repo.eliminar_tarjeta(c.usuario, tarjeta["id"]), "Tarjeta eliminada.")
