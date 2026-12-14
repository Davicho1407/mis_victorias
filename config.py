
import os
import json
import re
from pathlib import Path
from urllib.parse import urlparse

from dotenv import load_dotenv
from supabase import Client, ClientOptions, create_client


# Encontrar la carpeta principal del proyecto.
BASE_DIR = Path(__file__).resolve().parent

# Cargar las variables del archivo .env.
load_dotenv(BASE_DIR / ".env")


def crear_cliente() -> Client:
    """Crear una conexión independiente con Supabase."""

    url = (
        os.getenv("SUPABASE_URL")
        or os.getenv("NEXT_PUBLIC_SUPABASE_URL")
    )

    clave = (
        os.getenv("SUPABASE_PUBLISHABLE_KEY")
        or os.getenv("NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY")
    )

    # Archivo opcional para empaquetados: exclusivamente valores publicables.
    # Las variables y el .env ya existentes conservan su prioridad en Windows.
    if not url or not clave:
        archivo_publico = BASE_DIR / "config_publica.json"
        if archivo_publico.is_file():
            try:
                datos = json.loads(archivo_publico.read_text(encoding="utf-8"))
                url_publica = datos["SUPABASE_URL"]
                clave_publica = datos["SUPABASE_PUBLISHABLE_KEY"]
                if not isinstance(url_publica, str):
                    raise ValueError
                origen = urlparse(url_publica)
                if (set(datos) != {"SUPABASE_URL", "SUPABASE_PUBLISHABLE_KEY"}
                        or origen.scheme != "https" or not origen.hostname
                        or origen.username or origen.password or origen.query or origen.fragment
                        or not isinstance(clave_publica, str)
                        or not re.fullmatch(r"sb_publishable_[A-Za-z0-9_-]+", clave_publica)):
                    raise ValueError
            except (ValueError, TypeError, KeyError, OSError):
                raise RuntimeError("La configuración pública de Supabase no es válida.") from None
            url = url or url_publica
            clave = clave or clave_publica

    if not url or not clave:
        raise RuntimeError(
            "Falta configurar la URL o clave publicable de Supabase."
        )

    return create_client(url, clave, options=ClientOptions(auto_refresh_token=False))
