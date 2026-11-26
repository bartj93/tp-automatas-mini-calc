import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class TestUsage(unittest.TestCase):
    """Errores de uso: stdout vacio, codigo 2 y mensaje exacto en stderr."""

    def _ejecutar(self, args):
        proc = subprocess.run(
            [sys.executable, "src/main.py", *args],
            cwd=str(ROOT),
            capture_output=True,
        )
        stdout = proc.stdout.decode("utf-8").replace("\r\n", "\n")
        stderr = proc.stderr.decode("utf-8").replace("\r\n", "\n")
        return proc.returncode, stdout, stderr

    def _verificar(self, args, mensaje):
        codigo, stdout, stderr = self._ejecutar(args)
        self.assertEqual(codigo, 2, "stderr: " + repr(stderr))
        self.assertEqual(stdout, "")
        self.assertEqual(stderr, mensaje + "\n")

    def test_sin_argumentos(self):
        self._verificar([], "Uso: python src/main.py <archivo.calc>")

    def test_dos_argumentos(self):
        self._verificar(["a.calc", "b.calc"], "Uso: python src/main.py <archivo.calc>")

    def test_extension_incorrecta(self):
        self._verificar(
            ["tests/no_existe.txt"],
            "Error: el archivo debe tener extensión .calc.",
        )

    def test_archivo_inexistente(self):
        self._verificar(
            ["tests/no_existe.calc"],
            "Error: no se pudo leer el archivo 'tests/no_existe.calc'.",
        )


if __name__ == "__main__":
    unittest.main()
