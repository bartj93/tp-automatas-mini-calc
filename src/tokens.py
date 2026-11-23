"""Definiciones de tokens del lenguaje Mini-Calc.

Rol teórico:
    * ``TokenType`` representa las categorías léxicas: el alfabeto de
      terminales de la GLC (ver la gramática en ``parser.py``). Cada miembro es un
      símbolo terminal que el Parser consume con ``match()``.
    * ``Token`` es la tupla <TIPO, LEXEMA, LÍNEA, COLUMNA> que el AFD del
      Lexer produce al reconocer una cadena aceptada por un estado final.
"""

from dataclasses import dataclass
from enum import Enum, auto


class TokenType(Enum):
    """Categorías léxicas (terminales de la GLC).

    El ``name`` de cada miembro es el texto que se imprime en la salida.
    El miembro ``EOF`` es el marcador de fin de entrada, no un lexema real.
    """

    KW_PRINT = auto()
    ID = auto()
    NUM = auto()
    OP_ASSIGN = auto()
    OP_ADD = auto()
    OP_SUB = auto()
    OP_MUL = auto()
    OP_DIV = auto()
    PUNCT_LPAREN = auto()
    PUNCT_RPAREN = auto()
    PUNCT_SEMI = auto()
    EOF = auto()


@dataclass(frozen=True)
class Token:
    """Token reconocido por el AFD: <TIPO, LEXEMA, LÍNEA, COLUMNA>.

    Atributos:
        type: categoría léxica del token (``TokenType``).
        lexeme: cadena exacta del código fuente. Vacía para ``EOF``.
        line: número de línea donde comienza el lexema (empieza en 1).
        column: número de columna donde comienza el lexema (empieza en 1).
    """

    type: TokenType
    lexeme: str
    line: int
    column: int

    def __str__(self) -> str:
        """Devuelve la representación <TIPO, "LEXEMA", LÍNEA, COLUMNA>."""
        return f'<{self.type.name}, "{self.lexeme}", {self.line}, {self.column}>'
