"""Carrusel y administración local de frases de Inicio."""
import os
from pathlib import Path
import uuid
import flet as ft

from ui.catalogo_frases import CatalogoFrases, IMAGEN_INICIAL, MAX_IMAGEN, catalogo_inicial, validar_catalogo
from ui.tema import Colores


def directorio_privado():
    ruta = os.environ.get("FLET_APP_STORAGE_DATA")
    if not ruta and os.name == "nt":
        base = os.environ.get("LOCALAPPDATA")
        ruta = str(Path(base) / "MisVictorias" / "data") if base else None
    return ruta


def tarjeta_frase(item, imagen=IMAGEN_INICIAL):
    fondo_alternativo = ft.Image(src=IMAGEN_INICIAL, fit=ft.BoxFit.COVER)
    return ft.Container(height=ALTO_TARJETA, border_radius=28, clip_behavior=ft.ClipBehavior.HARD_EDGE,
        bgcolor=Colores.PROGRESO_SUAVE, content=ft.Stack(fit=ft.StackFit.EXPAND, controls=[
            ft.Image(src=imagen, fit=ft.BoxFit.COVER, error_content=fondo_alternativo),
            ft.Container(bgcolor="#D91E4A3B"),  # velo verde: la frase se lee sobre cualquier foto
            ft.Container(padding=ft.Padding.symmetric(vertical=20, horizontal=22),
                         content=ft.Column(scroll=ft.ScrollMode.AUTO, spacing=10, controls=[
                ft.Text(item.get("encabezado") or "UN PASO A LA VEZ", color=Colores.PRIORIDAD,
                        size=12, weight=ft.FontWeight.W_600),
                ft.Text(item["titulo"], color=Colores.TEXTO, size=20, weight=ft.FontWeight.W_600),
                ft.Text(item.get("secundario", ""), color=Colores.TEXTO_SOBRE_VERDE, size=14),
            ])),
        ]))


ALTO_TARJETA = 190


def estilo_punto(activo):
    """Punto del carrusel: el activo es una pastilla dorada, los demás puntos verdes."""
    return (Colores.PRIORIDAD, 20) if activo else (Colores.PROGRESO, 6)


class CarruselFrases:
    def __init__(self, page, usuario, renderizar, directorio=None):
        self.page, self.usuario, self.renderizar = page, usuario, renderizar
        self.indice = 0
        self.error = ""
        self.catalogo = None
        self.picker = ft.FilePicker()
        ruta = directorio if directorio is not None else directorio_privado()
        try:
            if not ruta:
                raise OSError("Sin directorio privado disponible")
            self.catalogo = CatalogoFrases(ruta, usuario)
            self.frases = self.catalogo.cargar()
        except (OSError, ValueError, TypeError):
            self.catalogo = None
            self.frases = catalogo_inicial()
            self.error = "No se pudo acceder a tus frases guardadas. Inténtalo nuevamente."

    def imagen(self, item):
        nombre = item["imagen"]
        if nombre == IMAGEN_INICIAL or not self.catalogo:
            return IMAGEN_INICIAL
        try:
            ruta = self.catalogo.directorio / nombre
            if ruta.is_symlink() or ruta.stat().st_size > MAX_IMAGEN:
                return IMAGEN_INICIAL
            return ruta.read_bytes()
        except OSError:
            return IMAGEN_INICIAL

    def guardar(self, frases):
        if not self.catalogo:
            raise OSError("Almacenamiento no disponible")
        frases = validar_catalogo(frases)
        self.catalogo.guardar(frases)
        self.frases = frases
        self.indice = min(self.indice, len(frases) - 1)
        try:
            self.catalogo.limpiar_imagenes(frases)
        except OSError:
            pass

    def construir(self):
        self.indice = min(self.indice, len(self.frases) - 1)
        puntos = ft.Row(alignment=ft.MainAxisAlignment.START, spacing=6)
        def cambiar(e):
            try:
                self.indice = max(0, min(len(self.frases) - 1, int(e.data)))
            except (ValueError, TypeError):
                return
            for i, punto in enumerate(puntos.controls):
                punto.bgcolor, punto.width = estilo_punto(i == self.indice)
            self.page.update()
        paginas = ft.PageView(height=ALTO_TARJETA, selected_index=self.indice, horizontal=True,
            controls=[tarjeta_frase(item, self.imagen(item)) for item in self.frases], on_change=cambiar)
        if len(self.frases) > 1:
            puntos.controls = [ft.Container(height=6, border_radius=3) for _ in self.frases]
            for i, punto in enumerate(puntos.controls):
                punto.bgcolor, punto.width = estilo_punto(i == self.indice)
        return ft.Column(spacing=2, controls=[paginas,
            ft.Row(controls=[ft.Container(content=puntos, expand=True),
                ft.IconButton(icon=ft.Icons.SETTINGS_OUTLINED, tooltip="Mis frases", on_click=self.administrar)]),
            *([ft.Text(self.error, color=Colores.TEXTO_SECUNDARIO, size=12)] if self.error else [])])

    def administrar(self, e=None):
        mensaje = ft.Text(self.error, color=Colores.ERROR)
        lista = ft.Column(spacing=4, controls=[])
        def actualizar_lista():
            lista.controls = []
            for i, item in enumerate(self.frases):
                lista.controls.append(ft.Row(controls=[
                    ft.Text(item["titulo"], expand=True),
                    ft.IconButton(icon=ft.Icons.ARROW_UPWARD, tooltip="Subir", disabled=i == 0,
                                  on_click=lambda e, n=i: mover(n, -1)),
                    ft.IconButton(icon=ft.Icons.ARROW_DOWNWARD, tooltip="Bajar", disabled=i == len(self.frases)-1,
                                  on_click=lambda e, n=i: mover(n, 1)),
                    ft.PopupMenuButton(icon=ft.Icons.MORE_VERT, tooltip="Opciones de frase", items=[
                        ft.PopupMenuItem(content="Editar", on_click=lambda e, n=i: self.formulario(n)),
                        ft.PopupMenuItem(content="Eliminar", on_click=lambda e, n=i: confirmar(n)),
                    ]),
                ]))
        def mover(indice, cambio):
            nuevo = [dict(x) for x in self.frases]
            otro = indice + cambio
            nuevo[indice], nuevo[otro] = nuevo[otro], nuevo[indice]
            try:
                self.guardar(nuevo)
                actualizar_lista()
            except (OSError, ValueError):
                mensaje.value = "No se pudo guardar el orden. Inténtalo nuevamente."
            self.page.update()
        def confirmar(indice):
            if len(self.frases) == 1:
                mensaje.value = "Conserva al menos una frase."
                self.page.update()
                return
            def eliminar(e):
                try:
                    self.guardar([x for i, x in enumerate(self.frases) if i != indice])
                    self.page.pop_dialog()
                    actualizar_lista()
                except (OSError, ValueError):
                    mensaje.value = "No se pudo eliminar la frase."
                    self.page.pop_dialog()
                self.page.update()
            self.page.show_dialog(ft.AlertDialog(title="Eliminar frase", content=ft.Text("¿Eliminar esta frase?"),
                actions=[ft.TextButton(content="Cancelar", on_click=lambda e: self.page.pop_dialog()),
                         ft.TextButton(content="Eliminar", on_click=eliminar)]))
        def cerrar(e):
            self.page.pop_dialog()
            self.renderizar()
        actualizar_lista()
        self.page.show_dialog(ft.AlertDialog(title="Mis frases", scrollable=True,
            content=ft.Column(tight=True, controls=[mensaje, lista,
                ft.TextButton(content="+ Nueva frase", on_click=lambda e: self.formulario(None))]),
            actions=[ft.TextButton(content="Cerrar", on_click=cerrar)]))

    def formulario(self, indice):
        item = dict(self.frases[indice]) if indice is not None else {
            "id": uuid.uuid4().hex, "encabezado": "", "titulo": "", "secundario": "", "imagen": IMAGEN_INICIAL}
        encabezado = ft.TextField(label="Encabezado opcional", value=item["encabezado"], max_length=40)
        titulo = ft.TextField(label="Frase principal", value=item["titulo"], max_length=100, multiline=True)
        secundario = ft.TextField(label="Texto secundario opcional", value=item["secundario"], max_length=140, multiline=True)
        mensaje = ft.Text("", color=Colores.ERROR)
        seleccion = {"datos": None, "predeterminada": False}
        async def elegir(e):
            try:
                archivos = await self.picker.pick_files(file_type=ft.FilePickerFileType.CUSTOM,
                    allowed_extensions=["png", "jpg", "jpeg"], with_data=True)
                if not archivos:
                    return
                archivo = archivos[0]
                if archivo.size > MAX_IMAGEN:
                    raise ValueError("La imagen supera 5 MB.")
                datos = archivo.bytes
                if datos is None and archivo.path:
                    with open(archivo.path, "rb") as origen:
                        datos = origen.read(MAX_IMAGEN + 1)
                if not datos or len(datos) > MAX_IMAGEN or not (datos.startswith(b"\x89PNG\r\n\x1a\n") or datos.startswith(b"\xff\xd8\xff")):
                    raise ValueError("Selecciona un PNG o JPEG válido de hasta 5 MB.")
                seleccion.update(datos=datos, predeterminada=False)
                mensaje.value = "Imagen seleccionada."
            except Exception:
                mensaje.value = "No se pudo leer la imagen. Usa PNG o JPEG de hasta 5 MB."
            self.page.update()
        def predeterminada(e):
            seleccion.update(datos=None, predeterminada=True)
            mensaje.value = "Se usará la imagen de montaña."
            self.page.update()
        def datos_actuales():
            return {**item, "encabezado": encabezado.value or "", "titulo": titulo.value or "",
                    "secundario": secundario.value or ""}
        def previsualizar(e):
            actual = datos_actuales()
            imagen = seleccion["datos"] or (IMAGEN_INICIAL if seleccion["predeterminada"] else self.imagen(item))
            self.page.show_dialog(ft.AlertDialog(title="Vista previa", content=tarjeta_frase(actual, imagen),
                actions=[ft.TextButton(content="Cerrar", on_click=lambda e: self.page.pop_dialog())]))
        def guardar(e):
            actual = datos_actuales()
            try:
                validar_catalogo([actual])
                if not self.catalogo:
                    raise OSError("Almacenamiento no disponible")
                if seleccion["datos"]:
                    actual["imagen"] = self.catalogo.guardar_imagen(seleccion["datos"])
                elif seleccion["predeterminada"]:
                    actual["imagen"] = IMAGEN_INICIAL
                nuevo = [dict(x) for x in self.frases]
                if indice is None:
                    nuevo.append(actual)
                else:
                    nuevo[indice] = actual
                self.guardar(nuevo)
                self.page.pop_dialog()
                self.page.pop_dialog()
                self.renderizar()
            except ValueError:
                mensaje.value = "Escribe una frase principal válida y respeta los límites."
                self.page.update()
            except OSError:
                mensaje.value = "No se pudo guardar. Revisa el almacenamiento e inténtalo nuevamente."
                self.page.update()
        self.page.show_dialog(ft.AlertDialog(title="Nueva frase" if indice is None else "Editar frase", scrollable=True,
            content=ft.Column(tight=True, controls=[encabezado, titulo, secundario, mensaje,
                ft.TextButton(content="Elegir imagen", on_click=elegir),
                ft.TextButton(content="Usar montaña", on_click=predeterminada),
                ft.TextButton(content="Vista previa", on_click=previsualizar)]),
            actions=[ft.TextButton(content="Cancelar", on_click=lambda e: self.page.pop_dialog()),
                     ft.TextButton(content="Guardar", on_click=guardar)]))
