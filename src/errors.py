"""Excepciones del compilador Mini-Calc.

Rol teórico:
    Los errores léxicos son detectados por el AFD del Lexer (estado de
    error sin transición válida). Los errores sintácticos son detectados por
    el Parser de descenso recursivo LL(1) cuando el token actual no coincide
    con los conjuntos FIRST/FOLLOW de la producción que se intenta aplicar.
    Ambos se reportan con el mismo formato exacto:
    ``Error [Línea L, Columna C]: Mensaje descriptivo del error``.
"""


class CompilerError(Exception):
    """Error base del compilador con posición en el código fuente.

    Atributos:
        line: línea donde ocurrió el error (empieza en 1).
        column: columna donde ocurrió el error (empieza en 1).
        message: descripción del error.
    """

    def __init__(self, line: int, column: int, message: str):
        self.line = line
        self.column = column
        self.message = message
        super().__init__(f"Error [Línea {line}, Columna {column}]: {message}")

    def __str__(self) -> str:
        """Devuelve exactamente ``Error [Línea L, Columna C]: mensaje``."""
        return f"Error [Línea {self.line}, Columna {self.column}]: {self.message}"


class LexicalError(CompilerError):
    """Error detectado por el Analizador Léxico (AFD)."""


class SyntacticError(CompilerError):
    """Error detectado por el Analizador Sintáctico (descenso recursivo)."""
