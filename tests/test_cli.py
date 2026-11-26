import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TESTS_DIR = Path(__file__).resolve().parent


class TestCLI(unittest.TestCase):
    # Los metodos test_<carpeta>_<caso> se generan al importar el modulo (ver abajo).

    def _ejecutar_caso(self, calc, codigo_esperado):
        ruta_rel = calc.relative_to(ROOT).as_posix()
        expected_path = calc.with_suffix(".expected")
        esperado = expected_path.read_text(encoding="utf-8").replace("\r\n", "\n")
        proc = subprocess.run(
            [sys.executable, "src/main.py", ruta_rel],
            cwd=str(ROOT),
            capture_output=True,
        )
        obtenido = proc.stdout.decode("utf-8").replace("\r\n", "\n")
        stderr = proc.stderr.decode("utf-8", "replace")
        detalle = (
            "\n--- ESPERADO (" + expected_path.name + ") ---\n" + repr(esperado) +
            "\n--- OBTENIDO ---\n" + repr(obtenido) +
            "\n--- STDERR ---\n" + repr(stderr)
        )
        self.assertEqual(obtenido, esperado, "La salida no coincide con el .expected." + detalle)
        self.assertEqual(
            proc.returncode, codigo_esperado,
            "Codigo de salida " + str(proc.returncode) + ", se esperaba " + str(codigo_esperado) + "." + detalle,
        )


def _crear_prueba(calc, codigo_esperado):
    def prueba(self):
        self._ejecutar_caso(calc, codigo_esperado)
    return prueba


for _carpeta, _codigo in (("valid", 0), ("invalid", 1)):
    for _calc in sorted((TESTS_DIR / _carpeta).glob("*.calc")):
        setattr(TestCLI, "test_" + _carpeta + "_" + _calc.stem, _crear_prueba(_calc, _codigo))


if __name__ == "__main__":
    unittest.main()
