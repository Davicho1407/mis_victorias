"""Compara modo APK con .env sin imprimir URL ni claves, sin conexión."""
import json
import os
import re
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlparse

from dotenv import dotenv_values
import config


def main():
    try:
        raiz = Path(__file__).resolve().parent
        publico = json.loads((raiz / 'config_publica.json').read_text(encoding='utf-8'))
        entorno = dotenv_values(raiz / '.env')
        url = entorno.get('SUPABASE_URL') or entorno.get('NEXT_PUBLIC_SUPABASE_URL')
        clave = entorno.get('SUPABASE_PUBLISHABLE_KEY') or entorno.get('NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY')
        if not url or not clave:
            raise ValueError('configuracion_windows_ausente')
        if urlparse(url).scheme != 'https' or not re.fullmatch(r'sb_publishable_[A-Za-z0-9_-]+', clave):
            raise ValueError('configuracion_windows_no_apta')
        with patch.dict(os.environ, {}, clear=True):
            cliente = config.crear_cliente()
        assert cliente.auth is not None
        print('URL:', 'COINCIDE' if publico['SUPABASE_URL'] == url else 'DIFERENTE')
        print('PROYECTO:', 'COINCIDE' if urlparse(publico['SUPABASE_URL']).hostname == urlparse(url).hostname else 'DIFERENTE')
        print('CLAVE:', 'COINCIDE' if publico['SUPABASE_PUBLISHABLE_KEY'] == clave else 'DIFERENTE')
        print('TIPO: PUBLICABLE; CLIENTE: CREADO')
    except (OSError, ValueError, KeyError, TypeError, AssertionError, RuntimeError) as error:
        print('ERROR_CATEGORIA:', type(error).__name__)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
