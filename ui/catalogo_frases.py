"""Catálogo local aislado por usuario; no utiliza servicios de red."""
import hashlib
import json
import os
from pathlib import Path
import tempfile
import uuid
import re

from ui.diseno_premium import FRASES

IMAGEN_INICIAL = "amanecer_andino.png"
MAX_IMAGEN = 5 * 1024 * 1024


def catalogo_inicial():
    return [{"id": f"inicial-{i}", "encabezado": "UN PASO A LA VEZ",
             "titulo": "Cada pequeño avance cuenta.", "secundario": frase,
             "imagen": IMAGEN_INICIAL} for i, frase in enumerate(FRASES)]


class CatalogoFrases:
    def __init__(self, directorio, usuario):
        if not usuario:
            raise ValueError("Se requiere un usuario autenticado")
        identidad = hashlib.sha256(str(usuario).encode("utf-8")).hexdigest()
        self.directorio = Path(directorio) / "frases" / identidad
        self.archivo = self.directorio / "catalogo.json"

    def cargar(self):
        if not self.archivo.exists():
            return catalogo_inicial()
        with self.archivo.open(encoding="utf-8") as archivo:
            contenido = json.load(archivo)
        return validar_catalogo(contenido)

    def guardar(self, contenido):
        contenido = validar_catalogo(contenido)
        self.directorio.mkdir(parents=True, exist_ok=True)
        temporal = None
        try:
            with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=self.directorio,
                                             delete=False, suffix=".tmp") as archivo:
                temporal = Path(archivo.name)
                json.dump(contenido, archivo, ensure_ascii=False)
                archivo.flush()
                os.fsync(archivo.fileno())
            os.replace(temporal, self.archivo)
        finally:
            if temporal and temporal.exists():
                temporal.unlink()

    def guardar_imagen(self, datos):
        if not datos or len(datos) > MAX_IMAGEN:
            raise ValueError("La imagen debe tener un tamaño de hasta 5 MB")
        if datos.startswith(b"\x89PNG\r\n\x1a\n"):
            extension = ".png"
        elif datos.startswith(b"\xff\xd8\xff"):
            extension = ".jpg"
        else:
            raise ValueError("La imagen debe ser PNG o JPEG")
        self.directorio.mkdir(parents=True, exist_ok=True)
        nombre = uuid.uuid4().hex + extension
        with (self.directorio / nombre).open("xb") as archivo:
            archivo.write(datos)
        return nombre

    def limpiar_imagenes(self, contenido):
        """Elimina solo imágenes generadas por este catálogo y sin referencias."""
        referencias = {item["imagen"] for item in validar_catalogo(contenido)}
        if not self.directorio.is_dir():
            return
        for ruta in self.directorio.iterdir():
            if (re.fullmatch(r"[0-9a-f]{32}\.(?:png|jpg)", ruta.name)
                    and ruta.name not in referencias and ruta.is_file() and not ruta.is_symlink()):
                ruta.unlink()


def validar_catalogo(contenido):
    if not isinstance(contenido, list) or not contenido or len(contenido) > 100:
        raise ValueError("El catálogo debe contener entre 1 y 100 frases")
    resultado = []
    ids = set()
    for item in contenido:
        if not isinstance(item, dict):
            raise ValueError("Frase inválida")
        datos = {}
        for nombre, limite in (("id", 80), ("encabezado", 40), ("titulo", 100),
                               ("secundario", 140), ("imagen", 100)):
            valor = item.get(nombre, "")
            if not isinstance(valor, str) or len(valor.strip()) > limite:
                raise ValueError("Contenido inválido")
            datos[nombre] = valor.strip()
        if not datos["id"] or datos["id"] in ids or not datos["titulo"]:
            raise ValueError("Se requiere un título y un identificador único")
        imagen = datos["imagen"]
        if imagen != IMAGEN_INICIAL and (len(imagen) not in (36, 37) or
                Path(imagen).name != imagen or imagen[-4:] not in (".png", ".jpg")):
            raise ValueError("Referencia de imagen inválida")
        if imagen != IMAGEN_INICIAL and any(c not in "0123456789abcdef" for c in imagen[:-4]):
            raise ValueError("Referencia de imagen inválida")
        ids.add(datos["id"])
        resultado.append(datos)
    return resultado
