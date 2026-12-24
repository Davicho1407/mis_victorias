"""Subsección Notas de Aprender: notas ligadas a temas, con búsqueda sin tildes."""
import flet as ft

from logica import ZONA
from logica_aprendizaje import filtrar_notas, instante
from ui.componentes_estados import crear_estado_vacio
from ui.tema import Colores, Tipografia

TODOS = "todos"
LONGITUD_VISTA_PREVIA = 180


class VistaNotas:
    def __init__(self, ctrl):
        self.c = ctrl
        self.busqueda = ""
        self.filtro_tema = TODOS  # TODOS, SIN_TEMA o el id de un tema

    def filtrar_por_tema(self, tema_id):
        """Llamado desde la Ruta («Ver notas»)."""
        self.filtro_tema, self.busqueda = tema_id, ""

    def _aplicar(self, texto, tema):
        self.busqueda, self.filtro_tema = (texto or "").strip(), tema or TODOS
        self.c.renderizar()

    def construir(self):
        c = self.c
        notas = c.repo.listar_notas(c.usuario)
        temas = c.repo.listar_temas(c.usuario)
        titulos = {t["id"]: t["titulo"] for t in temas}
        if self.filtro_tema not in (TODOS, c.SIN_TEMA) and self.filtro_tema not in titulos:
            self.filtro_tema = TODOS

        tema_filtro = None if self.filtro_tema == TODOS else ("" if self.filtro_tema == c.SIN_TEMA else self.filtro_tema)
        visibles = filtrar_notas(notas, self.busqueda, tema_filtro)
        filtrando = bool(self.busqueda) or self.filtro_tema != TODOS

        buscador = ft.TextField(label="Buscar en mis notas", value=self.busqueda, prefix_icon=ft.Icons.SEARCH,
                                on_submit=lambda e: self._aplicar(buscador.value, filtro.value))
        filtro = ft.Dropdown(label="Tema", value=self.filtro_tema, expand=True,
                             options=[ft.DropdownOption(key=TODOS, text="Todos los temas"),
                                      *c.opciones_tema(temas)])
        acciones = [ft.Button(content="Buscar", icon=ft.Icons.SEARCH,
                              on_click=lambda e: self._aplicar(buscador.value, filtro.value))]
        if filtrando:
            acciones.append(ft.TextButton(content="Limpiar", on_click=lambda e: self._aplicar("", TODOS)))

        controles = [
            ft.Button(content="Nueva nota", icon=ft.Icons.ADD,
                      on_click=lambda e: self._formulario(temas)),
            buscador,
            ft.Row(wrap=True, vertical_alignment=ft.CrossAxisAlignment.CENTER, controls=[filtro, *acciones]),
            ft.Text(f"{len(visibles)} de {len(notas)} notas" if filtrando
                    else ("1 nota" if len(notas) == 1 else f"{len(notas)} notas"),
                    size=12, color=Colores.TEXTO_SECUNDARIO),
        ]
        controles.extend(self._tarjeta(n, titulos, temas) for n in visibles)
        if not notas:
            controles.append(crear_estado_vacio(
                "Aún no tienes notas. Escribe lo que aprendas y conéctalo con un tema de tu ruta."))
        elif not visibles:
            controles.append(crear_estado_vacio("Ninguna nota coincide con tu búsqueda."))
        return controles

    def _tarjeta(self, nota, titulos, temas):
        contenido = nota.get("contenido") or ""
        vista_previa = contenido[:LONGITUD_VISTA_PREVIA] + ("…" if len(contenido) > LONGITUD_VISTA_PREVIA else "")
        fecha = instante(nota["updated_at"]).astimezone(ZONA).strftime("%d/%m/%Y")
        tema = titulos.get(nota.get("tema_id"), "Sin tema")
        menu = ft.PopupMenuButton(icon=ft.Icons.MORE_VERT, tooltip=f"Opciones de {nota['titulo']}", items=[
            ft.PopupMenuItem(content="Editar", on_click=lambda e: self._formulario(temas, nota)),
            ft.PopupMenuItem(content="Crear tarjeta de repaso",
                             on_click=lambda e: self.c.repaso.formulario(temas, desde_nota=nota)),
            ft.PopupMenuItem(content="Eliminar", on_click=lambda e: self._confirmar_eliminar(nota)),
        ])
        return ft.Container(bgcolor=Colores.SUPERFICIE_ELEVADA, border_radius=16, padding=12,
            content=ft.Column(spacing=4, controls=[
                ft.Row(vertical_alignment=ft.CrossAxisAlignment.START, controls=[
                    ft.Column(expand=True, spacing=2, controls=[
                        ft.Text(nota["titulo"], size=16, weight=Tipografia.PESO_TITULO),
                        ft.Text(f"{tema} · {fecha}", size=12, color=Colores.TEXTO_SECUNDARIO)]),
                    menu]),
                *([ft.Text(vista_previa, color=Colores.TEXTO_SECUNDARIO)] if vista_previa else []),
            ]))

    def _formulario(self, temas, nota=None):
        c = self.c
        nota = nota or {}
        tema_inicial = nota.get("tema_id") or (self.filtro_tema if self.filtro_tema != TODOS else c.SIN_TEMA)
        titulo = ft.TextField(label="Título", value=nota.get("titulo", ""), max_length=160)
        tema = c.selector_tema(temas, tema_inicial)
        contenido = ft.TextField(label="Contenido", value=nota.get("contenido", ""), multiline=True,
                                 min_lines=6, max_lines=14, max_length=20000)

        def guardar():
            tema_id = None if tema.value in (None, c.SIN_TEMA) else tema.value
            if nota.get("id"):
                c.repo.editar_nota(c.usuario, nota["id"], titulo.value, contenido.value, tema_id)
            else:
                c.repo.crear_nota(c.usuario, titulo.value, contenido.value, tema_id)

        c.dialogo("Editar nota" if nota.get("id") else "Nueva nota", [titulo, tema, contenido], guardar,
                  "Nota guardada correctamente.")

    def _confirmar_eliminar(self, nota):
        c = self.c
        c.confirmar("Eliminar nota", f"¿Eliminar «{nota['titulo']}»? Sus tarjetas de repaso se conservan.",
                    "Eliminar", lambda: c.repo.eliminar_nota(c.usuario, nota["id"]), "Nota eliminada.")
