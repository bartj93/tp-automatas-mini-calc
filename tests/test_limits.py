import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXITO = "El análisis sintáctico finalizó exitosamente sin errores."
MSG_RECURSION = (
    "]: Expresión demasiado extensa o anidada: se superó el límite de "
    "recursión del analizador."
)


class TestLimits(unittest.TestCase):
    def _correr(self, contenido):
        fd, ruta = tempfile.mkstemp(suffix=".calc")
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
                f.write(contenido)
            proc = subprocess.run(
                [sys.executable, "src/main.py", ruta],
                cwd=str(ROOT),
                capture_output=True,
            )
        finally:
            os.remove(ruta)
        out = proc.stdout.decode("utf-8").replace("\r\n", "\n")
        err = proc.stderr.decode("utf-8", "replace").replace("\r\n", "\n")
        return proc.returncode, out, err

    def _assert_exito(self, contenido):
        codigo, out, err = self._correr(contenido)
        self.assertEqual(codigo, 0, err[-500:])
        self.assertEqual(out.rstrip("\n").split("\n")[-1], EXITO)
        self.assertEqual(err, "")

    def test_muchas_sentencias(self):
        self._assert_exito("x = 1;\n" * 5000)

    def test_expresion_larga(self):
        self._assert_exito("print 1" + " + 1" * 5000 + ";\n")

    def test_producto_largo(self):
        self._assert_exito("print 1" + " * 2" * 5000 + ";\n")

    def test_expresion_extremadamente_larga(self):
        codigo, out, err = self._correr("print 1" + " + 1" * 20000 + ";\n")
        self.assertEqual(codigo, 1)
        self.assertEqual(err, "")
        ultima = out.rstrip("\n").split("\n")[-1]
        self.assertTrue(ultima.startswith("Error [Línea 1, Columna "), ultima)
        self.assertTrue(ultima.endswith(MSG_RECURSION), ultima)

    def test_parentesis_profundos(self):
        codigo, out, err = self._correr("print " + "(" * 5000 + "1" + ")" * 5000 + ";\n")
        self.assertEqual(codigo, 1)
        self.assertEqual(err, "")
        ultima = out.rstrip("\n").split("\n")[-1]
        self.assertTrue(ultima.startswith("Error [Línea 1, Columna "), ultima)
        self.assertTrue(ultima.endswith(MSG_RECURSION), ultima)

    def test_parentesis_moderados(self):
        self._assert_exito("print " + "(" * 50 + "1" + ")" * 50 + ";\n")


if __name__ == "__main__":
    unittest.main()
