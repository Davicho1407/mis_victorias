import time
import unittest

from services.paralelo import en_paralelo


class ParaleloTest(unittest.TestCase):
    def test_consultas_a_la_vez_y_errores_entregados(self):
        def lenta(valor):
            def consulta():
                time.sleep(0.2)
                return valor
            return consulta

        def falla():
            raise RuntimeError("sin red")

        inicio = time.perf_counter()
        r = en_paralelo(a=lenta(1), b=lenta(2), c=lenta(3), d=lenta(4), e=falla)
        transcurrido = time.perf_counter() - inicio
        self.assertLess(transcurrido, 0.6)  # en fila serían 0,8 s
        self.assertEqual([r[k].valor() for k in "abcd"], [1, 2, 3, 4])
        self.assertIsInstance(r["e"].error, RuntimeError)
        with self.assertRaises(RuntimeError):
            r["e"].valor()

    def test_una_sola_consulta_sin_hilos(self):
        self.assertEqual(en_paralelo(x=lambda: 5)["x"].valor(), 5)
        self.assertEqual(en_paralelo(), {})


if __name__ == "__main__":
    unittest.main()
