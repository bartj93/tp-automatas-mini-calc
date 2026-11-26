"""Pipeline compartido del compilador Mini-Calc (CLI y GUI).

Es la unica fuente de verdad de la salida del analisis. Funciona en dos fases
y es *fail-fast* (se detiene en el primer error):

1. Fase lexica: el AFD de ``Lexer`` (tabla de transicion delta: Q x Sigma -> Q)
   tokeniza el programa completo ANTES de producir salida alguna. Si falla
   (``LexicalError``), la salida es solo la linea ``Error [...]`` (6.3.1) y no
   hay tokens.
2. Fase sintactica: ``Parser`` (descenso recursivo predictivo LL(1), una
   funcion por no terminal de la GLC transformada) verifica los tokens. Si
   falla (``SyntacticError``), la salida contiene encabezados, tokens y la
   linea ``Error [...]`` (6.3.2); si no, el mensaje de exito.

Este modulo no imprime nada: devuelve un ``ResultadoAnalisis`` y cada cliente
(``main.py`` o ``gui.py``) decide como mostrarlo.
"""

import sys
from dataclasses import dataclass, field

from errors import CompilerError, LexicalError
from lexer import Lexer
from parser import Parser
from tokens import Token, TokenType

ENCABEZADO_LEXICO = "=== INICIO DE ANÁLISIS LÉXICO ==="
ENCABEZADO_SINTACTICO = "=== INICIO DE ANÁLISIS SINTÁCTICO ==="
MENSAJE_EXITO = "El análisis sintáctico finalizó exitosamente sin errores."


@dataclass
class ResultadoAnalisis:
    """Resultado de analizar un programa Mini-Calc.

    Atributos:
        lineas: exactamente las lineas que imprime la CLI (6.1 / 6.3).
        codigo: 0 si el analisis fue exitoso, 1 si hubo error lexico o sintactico.
        tokens: tokens reconocidos, sin ``EOF``; vacia si hubo error lexico.
        error: el ``CompilerError`` ocurrido, o ``None`` si no hubo error.
        fase: ``"lexica"``, ``"sintactica"`` o ``None`` si no hubo error.
    """

    lineas: list[str] = field(default_factory=list)
    codigo: int = 0
    tokens: list[Token] = field(default_factory=list)
    error: CompilerError | None = None
    fase: str | None = None


def analizar(fuente: str) -> ResultadoAnalisis:
    """Ejecuta el pipeline lexico -> sintactico sobre ``fuente``.

    Eleva el limite de recursion de Python porque ``expresion_prima`` y
    ``termino_prima`` son recursivas literalmente (como la GLC). No imprime.
    """
    sys.setrecursionlimit(10_000)

    # Fase lexica (AFD): tokeniza todo antes de generar salida.
    try:
        todos = Lexer(fuente).tokenize()
    except LexicalError as err:
        return ResultadoAnalisis(
            lineas=[str(err)], codigo=1, tokens=[], error=err, fase="lexica"
        )
    except CompilerError as err:  # defensa: cualquier error del lexer es lexico
        return ResultadoAnalisis(
            lineas=[str(err)], codigo=1, tokens=[], error=err, fase="lexica"
        )

    tokens = [t for t in todos if t.type != TokenType.EOF]
    lineas = [ENCABEZADO_LEXICO]
    lineas.extend(str(t) for t in tokens)
    lineas.append(ENCABEZADO_SINTACTICO)

    # Fase sintactica (descenso recursivo LL(1) sobre la GLC transformada).
    try:
        Parser(todos).parse()
    except CompilerError as err:
        lineas.append(str(err))
        return ResultadoAnalisis(
            lineas=lineas, codigo=1, tokens=tokens, error=err, fase="sintactica"
        )

    lineas.append(MENSAJE_EXITO)
    return ResultadoAnalisis(lineas=lineas, codigo=0, tokens=tokens)
