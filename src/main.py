"""Punto de entrada CLI del compilador Mini-Calc.

Pipeline (fail-fast, dos fases; implementado en ``analizador.analizar``):

1. Fase lexica: el AFD de ``Lexer`` tokeniza el archivo completo ANTES de
   imprimir nada. Si falla (``LexicalError``), se imprime solo el mensaje de
   error y se devuelve 1.
2. Fase sintactica: se imprimen los encabezados y los tokens (sin EOF) y el
   ``Parser`` (descenso recursivo LL(1) sobre la GLC transformada) verifica el
   programa. Si falla (``SyntacticError``), se imprime el mensaje de error y se
   devuelve 1; si no, se imprime el mensaje de exito y se devuelve 0.

Errores de uso (argumentos, extension, lectura) van a stderr con codigo 2.
"""

import sys
from pathlib import Path

from analizador import analizar


def _leer_fuente(argv: list[str]) -> tuple[str | None, int]:
    """Valida los argumentos y lee el archivo .calc.

    Devuelve ``(fuente, 0)`` si todo esta bien, o ``(None, 2)`` tras escribir
    el error de uso correspondiente en stderr.
    """
    if len(argv) != 1:
        print("Uso: python src/main.py <archivo.calc>", file=sys.stderr)
        return None, 2
    ruta = argv[0]
    if Path(ruta).suffix != ".calc":
        print("Error: el archivo debe tener extensión .calc.", file=sys.stderr)
        return None, 2
    try:
        with open(ruta, "r", encoding="utf-8-sig") as f:
            return f.read(), 0
    except (OSError, UnicodeDecodeError):
        print(f"Error: no se pudo leer el archivo '{ruta}'.", file=sys.stderr)
        return None, 2


def main(argv: list[str]) -> int:
    """Ejecuta el pipeline lexico -> sintactico y devuelve el codigo de salida."""
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

    fuente, codigo = _leer_fuente(argv)
    if fuente is None:
        return codigo

    # El pipeline (fase lexica y sintactica) vive en analizador.py; la CLI
    # solo imprime las lineas resultantes.
    resultado = analizar(fuente)
    for linea in resultado.lineas:
        print(linea)
    return resultado.codigo


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
