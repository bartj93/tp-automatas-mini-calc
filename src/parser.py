"""Analizador Sintáctico de Mini-Calc: descenso recursivo predictivo LL(1).

Rol teórico:
    Implementa la GLC transformada (sin recursión por la izquierda, ver
    "Gramática" más abajo) con **un método por cada símbolo no terminal**.
    Solo ``lista_sentencias`` se implementa como bucle ``while``;
    ``expresion_prima`` y ``termino_prima`` son recursivas literalmente,
    igual que en la GLC, y el anidamiento de paréntesis
    (factor -> expresion) también usa recursión.
    La decisión de qué producción aplicar se toma con un único token de
    lookahead (``current``) consultando los conjuntos FIRST (y FOLLOW cuando
    interviene epsilon), sin backtracking.

Gramática (GLC LL(1)):
    programa         -> lista_sentencias
    lista_sentencias -> sentencia lista_sentencias | epsilon
    sentencia        -> ID OP_ASSIGN expresion PUNCT_SEMI
                      | KW_PRINT expresion PUNCT_SEMI
    expresion        -> termino expresion_prima
    expresion_prima  -> OP_ADD termino expresion_prima
                      | OP_SUB termino expresion_prima
                      | epsilon
    termino          -> factor termino_prima
    termino_prima    -> OP_MUL factor termino_prima
                      | OP_DIV factor termino_prima
                      | epsilon
    factor           -> PUNCT_LPAREN expresion PUNCT_RPAREN | ID | NUM

Conjuntos FIRST y FOLLOW:
    No terminal        FIRST                          FOLLOW
    programa           {ID, KW_PRINT, epsilon}        {EOF}
    lista_sentencias   {ID, KW_PRINT, epsilon}        {EOF}
    sentencia          {ID, KW_PRINT}                 {ID, KW_PRINT, EOF}
    expresion          {PUNCT_LPAREN, ID, NUM}        {PUNCT_SEMI, PUNCT_RPAREN}
    expresion_prima    {OP_ADD, OP_SUB, epsilon}      {PUNCT_SEMI, PUNCT_RPAREN}
    termino            {PUNCT_LPAREN, ID, NUM}        {OP_ADD, OP_SUB, PUNCT_SEMI,
                                                       PUNCT_RPAREN}
    termino_prima      {OP_MUL, OP_DIV, epsilon}      {OP_ADD, OP_SUB, PUNCT_SEMI,
                                                       PUNCT_RPAREN}
    factor             {PUNCT_LPAREN, ID, NUM}        {OP_MUL, OP_DIV, OP_ADD,
                                                       OP_SUB, PUNCT_SEMI,
                                                       PUNCT_RPAREN}

El parser solo reconoce la cadena: no evalúa ni construye un AST.
"""

from errors import SyntacticError
from tokens import Token, TokenType

# Lexema canónico de los terminales de lexema fijo (para mensajes de error).
CANONICAL_LEXEMES: dict[TokenType, str] = {
    TokenType.KW_PRINT: "print",
    TokenType.OP_ASSIGN: "=",
    TokenType.OP_ADD: "+",
    TokenType.OP_SUB: "-",
    TokenType.OP_MUL: "*",
    TokenType.OP_DIV: "/",
    TokenType.PUNCT_LPAREN: "(",
    TokenType.PUNCT_RPAREN: ")",
    TokenType.PUNCT_SEMI: ";",
}

# Conjuntos FIRST usados en las decisiones predictivas.
FIRST_SENTENCIA = frozenset({TokenType.ID, TokenType.KW_PRINT})
FIRST_EXPRESION_PRIMA = frozenset({TokenType.OP_ADD, TokenType.OP_SUB})
FIRST_TERMINO_PRIMA = frozenset({TokenType.OP_MUL, TokenType.OP_DIV})


class Parser:
    """Parser de descenso recursivo predictivo LL(1) para Mini-Calc."""

    def __init__(self, tokens: list[Token]):
        """Recibe la lista de tokens del Lexer (termina en un único EOF)."""
        self.tokens = tokens
        self.pos = 0

    # ------------------------------------------------------------------
    # Auxiliares
    # ------------------------------------------------------------------
    @property
    def current(self) -> Token:
        """Token de lookahead (el siguiente por consumir)."""
        return self.tokens[self.pos]

    def _found(self) -> str:
        """Descripción del token actual para los mensajes de error."""
        tok = self.current
        if tok.type == TokenType.EOF:
            return "fin de archivo (EOF)"
        return f"'{tok.lexeme}' ({tok.type.name})"

    def _error(self, message: str) -> SyntacticError:
        """Crea un error sintáctico en la posición del token actual."""
        return SyntacticError(self.current.line, self.current.column, message)

    def match(self, tipo: TokenType) -> Token:
        """Consume el terminal ``tipo`` o lanza ``SyntacticError``."""
        tok = self.current
        if tok.type == tipo:
            if tipo != TokenType.EOF:
                self.pos += 1
            return tok
        simbolo = CANONICAL_LEXEMES.get(tipo, tipo.name)
        raise self._error(
            f"Se esperaba '{simbolo}' ({tipo.name}), pero se encontró {self._found()}."
        )

    def _residual_error(self) -> SyntacticError:
        """Error de token residual / sentencia inválida."""
        return self._error(
            "Se esperaba una sentencia (identificador o 'print') o fin de "
            f"archivo (EOF), pero se encontró {self._found()}."
        )

    # ------------------------------------------------------------------
    # Punto de entrada
    # ------------------------------------------------------------------
    def parse(self) -> None:
        """Aplica ``programa`` y verifica que no queden tokens residuales."""
        try:
            self.programa()
        except RecursionError:
            raise self._error(
                "Expresión demasiado extensa o anidada: se superó el límite "
                "de recursión del analizador."
            )
        if self.current.type != TokenType.EOF:
            raise self._residual_error()

    # ------------------------------------------------------------------
    # No terminales (uno por método)
    # ------------------------------------------------------------------
    def programa(self) -> None:
        """programa -> lista_sentencias

        FIRST = {ID, KW_PRINT, epsilon}; FOLLOW = {EOF}.
        """
        self.lista_sentencias()

    def lista_sentencias(self) -> None:
        """lista_sentencias -> sentencia lista_sentencias | epsilon

        FIRST(sentencia lista_sentencias) = {ID, KW_PRINT}.
        Epsilon se aplica cuando current in FOLLOW = {EOF} (o cualquier
        otro token: el residual lo reporta parse()).

        El bucle es la eliminación de la recursión de cola:
        A -> x A | epsilon equivale a repetir x mientras el lookahead
        pertenezca a FIRST(x). Evita agotar la pila en programas largos.
        """
        while self.current.type in FIRST_SENTENCIA:
            self.sentencia()
        # salida del bucle: epsilon

    def sentencia(self) -> None:
        """sentencia -> ID OP_ASSIGN expresion PUNCT_SEMI
                      | KW_PRINT expresion PUNCT_SEMI

        FIRST alternativa 1 = {ID}; FIRST alternativa 2 = {KW_PRINT}
        (disjuntos, por lo tanto LL(1)). FOLLOW = {ID, KW_PRINT, EOF}.
        """
        tipo = self.current.type
        if tipo == TokenType.ID:
            self.match(TokenType.ID)
            self.match(TokenType.OP_ASSIGN)
            self.expresion()
            self.match(TokenType.PUNCT_SEMI)
        elif tipo == TokenType.KW_PRINT:
            self.match(TokenType.KW_PRINT)
            self.expresion()
            self.match(TokenType.PUNCT_SEMI)
        else:
            raise self._residual_error()

    def expresion(self) -> None:
        """expresion -> termino expresion_prima

        FIRST = {PUNCT_LPAREN, ID, NUM}; FOLLOW = {PUNCT_SEMI, PUNCT_RPAREN}.
        """
        self.termino()
        self.expresion_prima()

    def expresion_prima(self) -> None:
        """expresion_prima -> OP_ADD termino expresion_prima
                            | OP_SUB termino expresion_prima
                            | epsilon

        FIRST = {OP_ADD, OP_SUB, epsilon}; epsilon cuando current in
        FOLLOW = {PUNCT_SEMI, PUNCT_RPAREN}.

        Recursión por la derecha: es la forma que se obtiene al eliminar la
        recursión por la izquierda de ``expresion``. La asociatividad por la
        izquierda se conserva en el orden de reconocimiento (los operandos
        se consumen de izquierda a derecha).
        """
        tipo = self.current.type
        if tipo == TokenType.OP_ADD:
            self.match(TokenType.OP_ADD)
            self.termino()
            self.expresion_prima()
        elif tipo == TokenType.OP_SUB:
            self.match(TokenType.OP_SUB)
            self.termino()
            self.expresion_prima()
        # else: epsilon

    def termino(self) -> None:
        """termino -> factor termino_prima

        FIRST = {PUNCT_LPAREN, ID, NUM};
        FOLLOW = {OP_ADD, OP_SUB, PUNCT_SEMI, PUNCT_RPAREN}.
        """
        self.factor()
        self.termino_prima()

    def termino_prima(self) -> None:
        """termino_prima -> OP_MUL factor termino_prima
                          | OP_DIV factor termino_prima
                          | epsilon

        FIRST = {OP_MUL, OP_DIV, epsilon}; epsilon cuando current in
        FOLLOW = {OP_ADD, OP_SUB, PUNCT_SEMI, PUNCT_RPAREN}.

        Recursión por la derecha: es la forma que se obtiene al eliminar la
        recursión por la izquierda de ``termino``. La asociatividad por la
        izquierda se conserva en el orden de reconocimiento (los operandos
        se consumen de izquierda a derecha).
        """
        tipo = self.current.type
        if tipo == TokenType.OP_MUL:
            self.match(TokenType.OP_MUL)
            self.factor()
            self.termino_prima()
        elif tipo == TokenType.OP_DIV:
            self.match(TokenType.OP_DIV)
            self.factor()
            self.termino_prima()
        # else: epsilon

    def factor(self) -> None:
        """factor -> PUNCT_LPAREN expresion PUNCT_RPAREN | ID | NUM

        FIRST = {PUNCT_LPAREN, ID, NUM} (alternativas disjuntas);
        FOLLOW = {OP_MUL, OP_DIV, OP_ADD, OP_SUB, PUNCT_SEMI, PUNCT_RPAREN}.
        """
        tipo = self.current.type
        if tipo == TokenType.PUNCT_LPAREN:
            self.match(TokenType.PUNCT_LPAREN)
            self.expresion()
            self.match(TokenType.PUNCT_RPAREN)
        elif tipo == TokenType.ID:
            self.match(TokenType.ID)
        elif tipo == TokenType.NUM:
            self.match(TokenType.NUM)
        else:
            raise self._error(
                "Se esperaba una expresión ('(', identificador o número), "
                f"pero se encontró {self._found()}."
            )
