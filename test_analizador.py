import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TESTS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from analizador import analizar  # noqa: E402


def _leer(ruta, encoding="utf-8-sig"):
    with open(ruta, "r", encoding=encoding) as f:
        return f.read()


class TestAnalizador(unittest.TestCase):
    # Los metodos test_<carpeta>_<caso> se generan al importar el modulo (ver abajo).

    def _verificar_caso(self, calc, codigo_esperado):
        resultado = analizar(_leer(calc))
        esperado = _leer(calc.with_suffix(".expected"), "utf-8").replace("\r\n", "\n")
        self.assertEqual("\n".join(resultado.lineas) + "\n", esperado)
        self.assertEqual(resultado.codigo, codigo_esperado)
        self.assertEqual(resultado.error is None, codigo_esperado == 0)

    def test_fase_lexica(self):
        resultado = analizar(_leer(TESTS_DIR / "invalid" / "caracter_invalido.calc"))
        self.assertEqual(resultado.fase, "lexica")
        self.assertEqual(resultado.tokens, [])
        self.assertIsNotNone(resultado.error)

    def test_fase_sintactica(self):
        resultado = analizar(_leer(TESTS_DIR / "invalid" / "falta_punto_y_coma.calc"))
        self.assertEqual(resultado.fase, "sintactica")
        self.assertEqual(len(resultado.tokens), 6)
        self.assertEqual((resultado.error.line, resultado.error.column), (2, 1))

    def test_exito_sin_fase(self):
        resultado = analizar(_leer(TESTS_DIR / "valid" / "ejemplo.calc"))
        self.assertIsNone(resultado.fase)
        self.assertIsNone(resultado.error)

    def test_cantidad_de_tokens_del_ejemplo(self):
        resultado = analizar(_leer(TESTS_DIR / "valid" / "ejemplo.calc"))
        self.assertEqual(len(resultado.tokens), 21)


def _crear_prueba(calc, codigo_esperado):
    def prueba(self):
        self._verificar_caso(calc, codigo_esperado)
    return prueba


for _carpeta, _codigo in (("valid", 0), ("invalid", 1)):
    for _calc in sorted((TESTS_DIR / _carpeta).glob("*.calc")):
        setattr(TestAnalizador, "test_" + _carpeta + "_" + _calc.stem, _crear_prueba(_calc, _codigo))


if __name__ == "__main__":
    unittest.main()
