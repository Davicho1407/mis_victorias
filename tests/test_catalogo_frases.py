import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from ui.catalogo_frases import CatalogoFrases, catalogo_inicial


class CatalogoFrasesTest(unittest.TestCase):
    def test_persistencia_orden_y_aislamiento(self):
        with tempfile.TemporaryDirectory() as directorio:
            uno = CatalogoFrases(directorio, "usuario-1")
            dos = CatalogoFrases(directorio, "usuario-2")
            frases = uno.cargar()
            frases[0]["titulo"] = "Frase personalizada"
            frases.reverse()
            uno.guardar(frases)
            self.assertEqual(CatalogoFrases(directorio, "usuario-1").cargar(), frases)
            self.assertEqual(dos.cargar(), catalogo_inicial())

    def test_error_guardado_no_pierde_catalogo(self):
        with tempfile.TemporaryDirectory() as directorio:
            catalogo = CatalogoFrases(directorio, "usuario")
            anterior = catalogo.cargar()
            catalogo.guardar(anterior)
            cambios = catalogo.cargar()
            cambios[0]["titulo"] = "Cambio"
            with patch("ui.catalogo_frases.os.replace", side_effect=OSError):
                with self.assertRaises(OSError):
                    catalogo.guardar(cambios)
            self.assertEqual(catalogo.cargar(), anterior)
            self.assertFalse(list(catalogo.directorio.glob("*.tmp")))

    def test_imagen_privada_y_validacion(self):
        with tempfile.TemporaryDirectory() as directorio:
            catalogo = CatalogoFrases(directorio, "usuario")
            imagen = b"\x89PNG\r\n\x1a\ncontenido de prueba"
            nombre = catalogo.guardar_imagen(imagen)
            self.assertEqual((catalogo.directorio / nombre).read_bytes(), imagen)
            frases = catalogo.cargar()
            frases[0]["imagen"] = nombre
            catalogo.guardar(frases)
            with self.assertRaises(ValueError):
                catalogo.guardar_imagen(b"contenido no reconocido")
            frases[0]["imagen"] = "../../archivo.png"
            with self.assertRaises(ValueError):
                catalogo.guardar(frases)

    def test_no_permite_catalogo_vacio(self):
        with tempfile.TemporaryDirectory() as directorio:
            with self.assertRaises(ValueError):
                CatalogoFrases(directorio, "usuario").guardar([])
