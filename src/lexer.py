"""Analizador Léxico de Mini-Calc basado en un AFD explícito con tabla de transición.

Definición formal del autómata  M = (Q, Σ, δ, q0, F)
=====================================================

Σ (alfabeto, agrupado en clases de caracteres -- ver ``CharClass``):
    P, R, I, N, T      las letras 'p', 'r', 'i', 'n', 't' por separado
                       (necesarias para reconocer la palabra reservada ``print``)
    LETTER             cualquier otra letra minúscula a-z
    DIGIT              0-9
    PLUS, MINUS, STAR, SLASH, EQUALS, LPAREN, RPAREN, SEMI
                       '+', '-', '*', '/', '=', '(', ')', ';'
    SPACE              ' ', '\\t', '\\r'
    NEWLINE            '\\n'
    OTHER              todo carácter fuera de Σ (mayúsculas, '.', '$', 'ñ', ...)

Q (estados, ver ``State``):
    Q0                 estado inicial
    Q_P                leyó 'p'            (ID de una letra; también prefijo de print)
    Q_PR, Q_PRI, Q_PRIN                    prefijos de 'print' (NO son de aceptación)
    Q_PRINT            leyó 'print'
    Q_ID               leyó una letra a-z distinta de 'p'
    Q_BAD              palabra inválida: 2+ letras que no forman 'print' (NO acepta)
    Q_NUM              leyó uno o más dígitos (bucle en DIGIT)
    Q_ASSIGN, Q_ADD, Q_SUB, Q_MUL, Q_DIV, Q_LPAREN, Q_RPAREN, Q_SEMI
                       un estado de aceptación por cada operador/delimitador
    Q_WS               un carácter de espacio en blanco o salto de línea

q0 = Q0

F (estados de aceptación) y token que devuelve cada uno (``ACCEPTING``):
    Q_P, Q_ID   -> ID            Q_PRINT   -> KW_PRINT       Q_NUM    -> NUM
    Q_ASSIGN    -> OP_ASSIGN     Q_ADD     -> OP_ADD         Q_SUB    -> OP_SUB
    Q_MUL       -> OP_MUL        Q_DIV     -> OP_DIV
    Q_LPAREN    -> PUNCT_LPAREN  Q_RPAREN  -> PUNCT_RPAREN   Q_SEMI   -> PUNCT_SEMI
    Q_WS        -> (ninguno: el lexema se descarta)

δ : Q x Σ -> Q  es el diccionario ``DELTA``. Una transición ausente significa
"fin del lexema" (principio de la coincidencia más larga / maximal munch):
    * si el estado actual es de aceptación se emite su token;
    * si no lo es (Q_PR, Q_PRI, Q_PRIN, Q_BAD) hay un error léxico de
      identificador inválido;
    * si es Q0 con clase OTHER, hay un error léxico de carácter no reconocido.
"""

from enum import Enum, auto

from errors import LexicalError
from tokens import Token, TokenType


class CharClass(Enum):
    """Clases de caracteres: los símbolos de Σ que lee la tabla δ."""

    P = auto()
    R = auto()
    I = auto()
    N = auto()
    T = auto()
    LETTER = auto()  # cualquier otra letra a-z
    DIGIT = auto()
    PLUS = auto()
    MINUS = auto()
    STAR = auto()
    SLASH = auto()
    EQUALS = auto()
    LPAREN = auto()
    RPAREN = auto()
    SEMI = auto()
    SPACE = auto()  # ' ', '\t', '\r'
    NEWLINE = auto()  # '\n'
    OTHER = auto()  # fuera de Σ


class State(Enum):
    """Conjunto de estados Q del AFD."""

    Q0 = auto()  # estado inicial
    Q_P = auto()  # "p"      -> ID
    Q_PR = auto()  # "pr"
    Q_PRI = auto()  # "pri"
    Q_PRIN = auto()  # "prin"
    Q_PRINT = auto()  # "print"  -> KW_PRINT
    Q_ID = auto()  # una letra a-z distinta de 'p' -> ID
    Q_BAD = auto()  # palabra inválida (2+ letras que no forman 'print')
    Q_NUM = auto()  # [0-9]+   -> NUM
    Q_ASSIGN = auto()
    Q_ADD = auto()
    Q_SUB = auto()
    Q_MUL = auto()
    Q_DIV = auto()
    Q_LPAREN = auto()
    Q_RPAREN = auto()
    Q_SEMI = auto()
    Q_WS = auto()  # espacio en blanco / salto de línea (se descarta)


# Mapa de clasificación: carácter -> clase (los caracteres no listados son OTHER).
_SINGLE_CHARS = {
    "p": CharClass.P,
    "r": CharClass.R,
    "i": CharClass.I,
    "n": CharClass.N,
    "t": CharClass.T,
    "+": CharClass.PLUS,
    "-": CharClass.MINUS,
    "*": CharClass.STAR,
    "/": CharClass.SLASH,
    "=": CharClass.EQUALS,
    "(": CharClass.LPAREN,
    ")": CharClass.RPAREN,
    ";": CharClass.SEMI,
    " ": CharClass.SPACE,
    "\t": CharClass.SPACE,
    "\r": CharClass.SPACE,
    "\n": CharClass.NEWLINE,
}

_ASCII_LOWER = "abcdefghijklmnopqrstuvwxyz"
_ASCII_DIGITS = "0123456789"


def classify(char: str) -> CharClass:
    """Función de clasificación de Σ: asigna una ``CharClass`` a cada carácter."""
    if char in _SINGLE_CHARS:
        return _SINGLE_CHARS[char]
    if char in _ASCII_LOWER:  # solo ASCII a-z (no 'ñ', 'á', ...)
        return CharClass.LETTER
    if char in _ASCII_DIGITS:  # solo ASCII 0-9 (str.isdigit aceptaría otros)
        return CharClass.DIGIT
    return CharClass.OTHER


# Clases que son letras a-z (para los estados que aceptan "cualquier letra").
_LETTER_CLASSES = (
    CharClass.P,
    CharClass.R,
    CharClass.I,
    CharClass.N,
    CharClass.T,
    CharClass.LETTER,
)


def _build_delta() -> dict[tuple[State, CharClass], State]:
    """Construye la tabla de transición δ: Q x Σ -> Q como diccionario explícito."""
    delta: dict[tuple[State, CharClass], State] = {}

    # --- Desde el estado inicial Q0 ---
    delta[(State.Q0, CharClass.P)] = State.Q_P
    for cls in (CharClass.R, CharClass.I, CharClass.N, CharClass.T, CharClass.LETTER):
        delta[(State.Q0, cls)] = State.Q_ID
    delta[(State.Q0, CharClass.DIGIT)] = State.Q_NUM
    delta[(State.Q0, CharClass.EQUALS)] = State.Q_ASSIGN
    delta[(State.Q0, CharClass.PLUS)] = State.Q_ADD
    delta[(State.Q0, CharClass.MINUS)] = State.Q_SUB
    delta[(State.Q0, CharClass.STAR)] = State.Q_MUL
    delta[(State.Q0, CharClass.SLASH)] = State.Q_DIV
    delta[(State.Q0, CharClass.LPAREN)] = State.Q_LPAREN
    delta[(State.Q0, CharClass.RPAREN)] = State.Q_RPAREN
    delta[(State.Q0, CharClass.SEMI)] = State.Q_SEMI
    delta[(State.Q0, CharClass.SPACE)] = State.Q_WS
    delta[(State.Q0, CharClass.NEWLINE)] = State.Q_WS

    # --- Cadena de la palabra reservada: p -> pr -> pri -> prin -> print ---
    # Cualquier otra letra en Q_P, Q_PR, Q_PRI, Q_PRIN, Q_PRINT, Q_ID desvía a Q_BAD.
    chain = (
        (State.Q_P, CharClass.R, State.Q_PR),
        (State.Q_PR, CharClass.I, State.Q_PRI),
        (State.Q_PRI, CharClass.N, State.Q_PRIN),
        (State.Q_PRIN, CharClass.T, State.Q_PRINT),
    )
    for src, cls, dst in chain:
        delta[(src, cls)] = dst
    for src in (State.Q_P, State.Q_PR, State.Q_PRI, State.Q_PRIN, State.Q_PRINT,
                State.Q_ID, State.Q_BAD):
        for cls in _LETTER_CLASSES:
            delta.setdefault((src, cls), State.Q_BAD)

    # --- Números: bucle en dígitos ---
    delta[(State.Q_NUM, CharClass.DIGIT)] = State.Q_NUM

    return delta


DELTA: dict[tuple[State, CharClass], State] = _build_delta()

# F: estados de aceptación y el token que cada uno devuelve (None = se descarta).
ACCEPTING: dict[State, TokenType | None] = {
    State.Q_P: TokenType.ID,
    State.Q_ID: TokenType.ID,
    State.Q_PRINT: TokenType.KW_PRINT,
    State.Q_NUM: TokenType.NUM,
    State.Q_ASSIGN: TokenType.OP_ASSIGN,
    State.Q_ADD: TokenType.OP_ADD,
    State.Q_SUB: TokenType.OP_SUB,
    State.Q_MUL: TokenType.OP_MUL,
    State.Q_DIV: TokenType.OP_DIV,
    State.Q_LPAREN: TokenType.PUNCT_LPAREN,
    State.Q_RPAREN: TokenType.PUNCT_RPAREN,
    State.Q_SEMI: TokenType.PUNCT_SEMI,
    State.Q_WS: None,
}

START_STATE = State.Q0


class Lexer:
    """Ejecuta el AFD sobre el texto fuente y produce la lista de tokens."""

    def __init__(self, source: str):
        self.source = source
        self.pos = 0  # índice del próximo carácter a leer
        self.line = 1
        self.column = 1

    def _advance(self, char: str) -> None:
        """Consume ``char`` actualizando línea/columna ('\\n' reinicia la columna)."""
        self.pos += 1
        if char == "\n":
            self.line += 1
            self.column = 1
        else:  # incluye '\t': una tabulación cuenta como una columna
            self.column += 1

    def tokenize(self) -> list[Token]:
        """Devuelve todos los tokens, terminando en un único ``EOF``.

        Lanza ``LexicalError`` ante el primer error léxico.
        """
        tokens: list[Token] = []
        source = self.source
        length = len(source)

        while self.pos < length:
            # Se inicia un nuevo lexema: el autómata vuelve a q0.
            state = START_STATE
            start_line, start_col = self.line, self.column
            lexeme_chars: list[str] = []

            # Ejecución del AFD: avanza mientras exista δ(estado, clase).
            while self.pos < length:
                char = source[self.pos]
                next_state = DELTA.get((state, classify(char)))
                if next_state is None:  # fin del lexema (maximal munch)
                    break
                state = next_state
                lexeme_chars.append(char)
                self._advance(char)

            lexeme = "".join(lexeme_chars)

            if state in ACCEPTING:
                token_type = ACCEPTING[state]
                if token_type is not None:
                    tokens.append(Token(token_type, lexeme, start_line, start_col))
            elif state is START_STATE:
                # Q0 sin transición: el carácter no pertenece a Σ.
                raise LexicalError(
                    start_line, start_col, f"Carácter no reconocido '{source[self.pos]}'."
                )
            else:
                # Q_PR, Q_PRI, Q_PRIN, Q_BAD: estados que no son de aceptación.
                raise LexicalError(
                    start_line,
                    start_col,
                    f"Identificador inválido '{lexeme}': las variables deben ser "
                    "de una sola letra minúscula [a-z].",
                )

        # Fin de entrada: EOF en la posición posterior al último carácter.
        tokens.append(Token(TokenType.EOF, "", self.line, self.column))
        return tokens
