import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import config


class ConfigAndroidTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.raiz = Path(self.tmp.name)
        p1 = patch.object(config, "BASE_DIR", self.raiz)
        p2 = patch.dict(config.os.environ, {}, clear=True)
        p3 = patch.object(config, "create_client", return_value="cliente")
        self.cliente = p3.start()
        for p in (p1, p2):
            p.start()
        for p in (p1, p2, p3):
            self.addCleanup(p.stop)

    def escribir(self, datos):
        (self.raiz / "config_publica.json").write_text(json.dumps(datos), encoding="utf-8")

    def test_config_publica_y_precedencia_windows(self):
        self.escribir({"SUPABASE_URL": "https://ejemplo.invalid", "SUPABASE_PUBLISHABLE_KEY": "sb_publishable_ficticia"})
        self.assertEqual(config.crear_cliente(), "cliente")
        self.assertEqual(self.cliente.call_args.args, ("https://ejemplo.invalid", "sb_publishable_ficticia"))
        self.assertFalse(self.cliente.call_args.kwargs["options"].auto_refresh_token)
        with patch.dict(config.os.environ, {"SUPABASE_URL": "https://windows.invalid", "SUPABASE_PUBLISHABLE_KEY": "clave-windows"}):
            config.crear_cliente()
        self.assertEqual(self.cliente.call_args.args, ("https://windows.invalid", "clave-windows"))
        self.assertFalse(self.cliente.call_args.kwargs["options"].auto_refresh_token)

    def test_rechaza_secretos_y_datos_invalidos_sin_exponerlos(self):
        for clave in ("sb_secret_no_publicar", "service_role_falso", ""):
            with self.subTest(tipo=clave):
                self.escribir({"SUPABASE_URL": "https://ejemplo.invalid", "SUPABASE_PUBLISHABLE_KEY": clave})
                with self.assertRaises(RuntimeError) as error:
                    config.crear_cliente()
                self.assertNotIn(clave or "no existente", str(error.exception))
        self.cliente.assert_not_called()


if __name__ == "__main__":
    unittest.main()
