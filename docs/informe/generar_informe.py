#!/usr/bin/env python3
"""Genera el informe tecnico del TP (HTML + PDF) a partir del codigo real del proyecto.

Uso (desde cualquier directorio):
    python docs/informe/generar_informe.py

Solo biblioteca estandar. Pasos:
  1. Lee los .py de src/ y extrae fragmentos con ``ast`` (no se reescribe codigo).
  2. Importa el Lexer/Parser reales para: construir la tabla delta resumida, calcular
     FIRST/FOLLOW y comprobarlos contra el docstring de parser.py, y construir los árboles de derivación (verificando las hojas contra los tokens).
  3. Ejecuta ``python src/main.py`` sobre casos reales y la suite de pruebas.
  4. Verifica que las flechas del diagrama SVG del AFD coinciden exactamente con DELTA.
  5. Escribe docs/informe/informe.html y llama a Microsoft Edge headless para el PDF.
"""

import ast
import base64
import html
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "src"
TESTS = ROOT / "tests"
OUT_HTML = ROOT / "docs" / "informe" / "informe.html"
# PDF maestro (fuera de git). En la raíz del repo van 6 copias idénticas,
# TP_Automatas_<Apellido>_<Nombre>.pdf, una por integrante.
OUT_PDF = ROOT / "_equipo" / "original" / "Informe_Tecnico_Mini_Calc.pdf"

sys.path.insert(0, str(SRC))
sys.dont_write_bytecode = True
import lexer as lexmod  # noqa: E402
import parser as parsermod  # noqa: E402
from errors import CompilerError, LexicalError  # noqa: E402
from lexer import DELTA, ACCEPTING, CharClass, State, Lexer  # noqa: E402
from parser import Parser  # noqa: E402


def esc(text):
    return html.escape(text, quote=False)


# ----------------------------------------------------------------------------
# Extraccion de fragmentos de codigo real
# ----------------------------------------------------------------------------
class Fragment:
    def __init__(self, text, path, first, last):
        self.text, self.path, self.first, self.last = text, path, first, last

    def caption(self):
        return f"{self.path.name}, líneas {self.first}–{self.last}"


def _slice(path, first, last, drop=()):
    lines = path.read_text(encoding="utf-8").split("\n")
    chosen = [(n, lines[n - 1]) for n in range(first, last + 1) if n not in drop]
    indent = min(len(l) - len(l.lstrip()) for _, l in chosen if l.strip())
    return "\n".join(l[indent:] for _, l in chosen)


def _find(tree, name, cls=None):
    scope = tree
    if cls:
        scope = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == cls)
    for node in scope.body:
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)) and node.name == name:
            return node
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == name for t in node.targets
        ):
            return node
        if isinstance(node, ast.AnnAssign) and getattr(node.target, "id", None) == name:
            return node
    raise KeyError(name)


def fragment(path, name, cls=None, strip_doc=False):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    node = _find(tree, name, cls)
    first = node.lineno
    if getattr(node, "decorator_list", None):
        first = min(d.lineno for d in node.decorator_list)
    drop = set()
    if strip_doc:
        body0 = node.body[0]
        if isinstance(body0, ast.Expr) and isinstance(getattr(body0, "value", None), ast.Constant) \
                and isinstance(body0.value.value, str):
            drop = set(range(body0.lineno, body0.end_lineno + 1))
    return Fragment(_slice(path, first, node.end_lineno, drop), path, first, node.end_lineno)


def fragment_outer_while(path, cls, method):
    """Bucle ``while`` externo (de primer nivel) de un metodo."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    fn = _find(tree, method, cls)
    loop = next(n for n in fn.body if isinstance(n, ast.While))
    return Fragment(_slice(path, loop.lineno, loop.end_lineno), path, loop.lineno, loop.end_lineno)


def fragment_between(path, start_text, end_text, extra=0):
    """Fragmento real acotado: desde la primera línea con start_text hasta la primera línea
    posterior con end_text (inclusive). Los números de línea son los del archivo."""
    lines = path.read_text(encoding="utf-8").split("\n")
    a = next(i for i, l in enumerate(lines, 1) if start_text in l)
    b = next(i for i, l in enumerate(lines, 1) if i >= a and end_text in l)
    b += extra
    return Fragment(_slice(path, a, b), path, a, b)


def code_block(frag, concepto):
    return (
        f'<div class="blk"><pre class="code">{esc(frag.text)}</pre>'
        f'<p class="cap"><b>Fragmento real de <code>{esc(frag.path.name)}</code></b> '
        f'(líneas {frag.first}–{frag.last}). <i>Concepto teórico:</i> {concepto}</p></div>'
    )


# ----------------------------------------------------------------------------
# Ejecucion de comandos reales
# ----------------------------------------------------------------------------
def run_cli(rel):
    proc = subprocess.run(
        [sys.executable, "src/main.py", rel], cwd=str(ROOT), capture_output=True,
    )
    out = proc.stdout.decode("utf-8").replace("\r\n", "\n").rstrip("\n")
    return out, proc.returncode


def run_cli_source(source):
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        f = Path(tmp) / "caso.calc"
        f.write_text(source, encoding="utf-8", newline="\n")
        proc = subprocess.run(
            [sys.executable, str(SRC / "main.py"), str(f)], cwd=str(ROOT), capture_output=True,
        )
    return proc.stdout.decode("utf-8").replace("\r\n", "\n").rstrip("\n"), proc.returncode


def run_suite():
    proc = subprocess.run(
        [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-t", ".", "-v"],
        cwd=str(ROOT), capture_output=True,
    )
    text = proc.stderr.decode("utf-8", "replace").replace("\r\n", "\n")
    per_mod = {}
    # Si la prueba tiene docstring, `unittest -v` lo imprime en una segunda
    # línea antes de "... ok".
    for m in re.finditer(r"\(tests\.(test_\w+)\.\w+\.\w+\)(?:\n[^\n]*?)? \.\.\. (\w+)", text):
        per_mod.setdefault(m.group(1), []).append(m.group(2))
    ran = re.search(r"^Ran (\d+) tests? in ([\d.]+)s$", text, re.M)
    final = text.strip().split("\n")[-1]
    if proc.returncode != 0 or not ran or final != "OK":
        raise SystemExit("La suite de pruebas no pasó:\n" + text)
    if sum(map(len, per_mod.values())) != int(ran.group(1)):
        raise SystemExit("No se pudieron contar las pruebas por módulo:\n" + text)
    return per_mod, int(ran.group(1)), ran.group(2), final


# ----------------------------------------------------------------------------
# FIRST / FOLLOW calculados sobre la GLC LL(1) (docstring de parser.py) y verificados
# ----------------------------------------------------------------------------
EPS = "ε"
GRAMMAR = {
    "programa": [["lista_sentencias"]],
    "lista_sentencias": [["sentencia", "lista_sentencias"], []],
    "sentencia": [["ID", "OP_ASSIGN", "expresion", "PUNCT_SEMI"],
                  ["KW_PRINT", "expresion", "PUNCT_SEMI"]],
    "expresion": [["termino", "expresion_prima"]],
    "expresion_prima": [["OP_ADD", "termino", "expresion_prima"],
                        ["OP_SUB", "termino", "expresion_prima"], []],
    "termino": [["factor", "termino_prima"]],
    "termino_prima": [["OP_MUL", "factor", "termino_prima"],
                      ["OP_DIV", "factor", "termino_prima"], []],
    "factor": [["PUNCT_LPAREN", "expresion", "PUNCT_RPAREN"], ["ID"], ["NUM"]],
}
NT = list(GRAMMAR)
TERM_ORDER = ["ID", "KW_PRINT", "NUM", "OP_ADD", "OP_SUB", "OP_MUL", "OP_DIV",
              "PUNCT_LPAREN", "PUNCT_RPAREN", "PUNCT_SEMI", "EOF", EPS]


def first_of_seq(seq, FIRST):
    res = set()
    for sym in seq:
        if sym not in GRAMMAR:
            res.add(sym)
            return res
        res |= FIRST[sym] - {EPS}
        if EPS not in FIRST[sym]:
            return res
    res.add(EPS)
    return res


def compute_first_follow():
    FIRST = {n: set() for n in NT}
    changed = True
    while changed:
        changed = False
        for n, prods in GRAMMAR.items():
            for p in prods:
                new = first_of_seq(p, FIRST)
                if not new <= FIRST[n]:
                    FIRST[n] |= new
                    changed = True
    FOLLOW = {n: set() for n in NT}
    FOLLOW["programa"].add("EOF")
    changed = True
    while changed:
        changed = False
        for n, prods in GRAMMAR.items():
            for p in prods:
                for i, sym in enumerate(p):
                    if sym not in GRAMMAR:
                        continue
                    rest = first_of_seq(p[i + 1:], FIRST)
                    add = (rest - {EPS}) | (FOLLOW[n] if EPS in rest else set())
                    if not add <= FOLLOW[sym]:
                        FOLLOW[sym] |= add
                        changed = True
    return FIRST, FOLLOW


def docstring_first_follow():
    """Lee la tabla FIRST/FOLLOW del docstring de parser.py."""
    doc = parsermod.__doc__
    start = doc.index("No terminal")
    rows, current = {}, None
    for line in doc[start:].split("\n")[1:]:
        if not line.strip():
            break
        m = re.match(r"^\s{4}(\w+)\s+(\{[^}]*\})\s+(\{.*)$", line)
        if m:
            current = m.group(1)
            rows[current] = [m.group(2), m.group(3)]
        elif current and line.strip():
            rows[current][1] += " " + line.strip()
    out = {}
    for n, (f, fo) in rows.items():
        fset = {s.strip() for s in f.strip("{}").split(",")}
        foset = {s.strip() for s in fo.strip().rstrip("}").lstrip("{").split(",")}
        out[n] = ({EPS if s == "epsilon" else s for s in fset}, foset)
    return out


def check_ll1(FIRST, FOLLOW):
    for n, prods in GRAMMAR.items():
        firsts = [first_of_seq(p, FIRST) for p in prods]
        for i in range(len(firsts)):
            for j in range(i + 1, len(firsts)):
                assert not (firsts[i] - {EPS}) & (firsts[j] - {EPS}), (n, i, j)
        if any(EPS in f for f in firsts):
            others = set().union(*[f for f in firsts if EPS not in f]) if len(firsts) > 1 else set()
            assert not others & FOLLOW[n], n


def fmt_set(s):
    return "{" + ", ".join(t for t in TERM_ORDER if t in s) + "}"


# ----------------------------------------------------------------------------
# Diagrama de estados del AFD (SVG) + verificacion contra DELTA
# ----------------------------------------------------------------------------
S, C = State, CharClass
LETTERS = [C.P, C.R, C.I, C.N, C.T, C.LETTER]
OPS = [(C.EQUALS, S.Q_ASSIGN), (C.PLUS, S.Q_ADD), (C.MINUS, S.Q_SUB), (C.STAR, S.Q_MUL),
       (C.SLASH, S.Q_DIV), (C.LPAREN, S.Q_LPAREN), (C.RPAREN, S.Q_RPAREN), (C.SEMI, S.Q_SEMI)]


def trip(src, classes, dst):
    return [(src, c, dst) for c in classes]


def except_(excl):
    return [c for c in LETTERS if c is not excl]


# nombre -> (cx, cy, tipo, radio/(w,h), aceptacion, etiqueta de token)
NODES = {
    "Q0": dict(x=60, y=215, kind="c", r=30, acc=False, label="Q0"),
    "Q_P": dict(x=195, y=75, kind="c", r=30, acc=True, label="Q_P", tok="ID"),
    "Q_PR": dict(x=320, y=75, kind="c", r=30, acc=False, label="Q_PR"),
    "Q_PRI": dict(x=445, y=75, kind="c", r=30, acc=False, label="Q_PRI"),
    "Q_PRIN": dict(x=570, y=75, kind="c", r=30, acc=False, label="Q_PRIN"),
    "Q_PRINT": dict(x=695, y=75, kind="c", r=30, acc=True, label="Q_PRINT", tok="KW_PRINT"),
    "Q_ID": dict(x=195, y=215, kind="c", r=30, acc=True, label="Q_ID", tok="ID"),
    "Q_BAD": dict(x=445, y=215, kind="c", r=30, acc=False, label="Q_BAD", bad=True),
    "Q_NUM": dict(x=195, y=340, kind="c", r=30, acc=True, label="Q_NUM", tok="NUM"),
    "OPS": dict(x=455, y=345, kind="r", w=240, h=64, acc=True, label="OPS"),
    "WS": dict(x=665, y=440, kind="r", w=190, h=46, acc=True, label="WS"),
}

# Cada flecha dibujada: (origen, destino, etiqueta, [(estado, clase, estado_destino)...], opciones)
ARROWS = [
    ("Q0", "Q_P", "p", trip(S.Q0, [C.P], S.Q_P), {}),
    ("Q0", "Q_ID", "a–z salvo p", trip(S.Q0, [C.R, C.I, C.N, C.T, C.LETTER], S.Q_ID),
     dict(lab=(0, -9))),
    ("Q0", "Q_NUM", "0–9", trip(S.Q0, [C.DIGIT], S.Q_NUM), {}),
    ("Q0", "OPS", "= + − * / ( ) ;", [(S.Q0, c, d) for c, d in OPS], dict(to_pt=(335, 337))),
    ("Q0", "WS", "espacio  \\t  \\r  \\n",
     trip(S.Q0, [C.SPACE, C.NEWLINE], S.Q_WS), dict(curve=True)),
    ("Q_P", "Q_PR", "r", trip(S.Q_P, [C.R], S.Q_PR), dict(lab=(0, -9))),
    ("Q_PR", "Q_PRI", "i", trip(S.Q_PR, [C.I], S.Q_PRI), dict(lab=(0, -9))),
    ("Q_PRI", "Q_PRIN", "n", trip(S.Q_PRI, [C.N], S.Q_PRIN), dict(lab=(0, -9))),
    ("Q_PRIN", "Q_PRINT", "t", trip(S.Q_PRIN, [C.T], S.Q_PRINT), dict(lab=(0, -9))),
    ("Q_P", "Q_BAD", "salvo r", trip(S.Q_P, except_(C.R), S.Q_BAD), {}),
    ("Q_PR", "Q_BAD", "salvo i", trip(S.Q_PR, except_(C.I), S.Q_BAD), {}),
    ("Q_PRI", "Q_BAD", "salvo n", trip(S.Q_PRI, except_(C.N), S.Q_BAD), {}),
    ("Q_PRIN", "Q_BAD", "salvo t", trip(S.Q_PRIN, except_(C.T), S.Q_BAD), {}),
    ("Q_PRINT", "Q_BAD", "a–z", trip(S.Q_PRINT, LETTERS, S.Q_BAD), {}),
    ("Q_ID", "Q_BAD", "a–z", trip(S.Q_ID, LETTERS, S.Q_BAD), dict(lab=(0, -9))),
    ("Q_BAD", "Q_BAD", "a–z", trip(S.Q_BAD, LETTERS, S.Q_BAD), dict(loop="down")),
    ("Q_NUM", "Q_NUM", "0–9", trip(S.Q_NUM, [C.DIGIT], S.Q_NUM), dict(loop="down")),
]


def verify_arrows_match_delta():
    drawn = {}
    for _, _, _, triples, _ in ARROWS:
        for s, c, d in triples:
            assert (s, c) not in drawn, f"transición dibujada dos veces: {s} {c}"
            drawn[(s, c)] = d
    assert drawn == DELTA, "El diagrama NO coincide con DELTA: " + str(
        set(drawn.items()) ^ set(DELTA.items()))
    return len(drawn)


def _extent(node, ux, uy):
    if node["kind"] == "c":
        return node["r"] + 3
    hw, hh = node["w"] / 2, node["h"] / 2
    sx = hw / abs(ux) if abs(ux) > 1e-9 else 1e9
    sy = hh / abs(uy) if abs(uy) > 1e-9 else 1e9
    return min(sx, sy)


def build_svg():
    VX, VY, W, H = 0, 20, 770, 455  # viewBox recortado al contenido
    p = []
    p.append(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{VX} {VY} {W} {H}" width="100%" style="display:block;margin:0 auto" '
             'font-family="Segoe UI, Arial, sans-serif" role="img" '
             'aria-label="Diagrama de estados del AFD del analizador léxico">')
    p.append('<defs><marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" '
             'markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" '
             'fill="#222"/></marker></defs>')

    def label(x, y, text, size=11.5, style=""):
        w = len(text) * size * 0.55 + 6
        p.append(f'<rect x="{x-w/2:.1f}" y="{y-size+1:.1f}" width="{w:.1f}" height="{size+3:.1f}" '
                 'fill="#fff" fill-opacity="0.92"/>')
        p.append(f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" text-anchor="middle" '
                 f'fill="#111" {style}>{esc(text)}</text>')

    # --- flechas ---
    for a, b, text, _, opt in ARROWS:
        na, nb = NODES[a], NODES[b]
        lx_off, ly_off = opt.get("lab", (0, 0))
        if a == b:  # bucle
            x, y = na["x"], na["y"]
            # bucle bajo el nodo: la cúspide de la curva queda en y+51; el rótulo va justo debajo
            p.append(f'<path d="M {x-18} {y+25} C {x-40} {y+62}, {x+40} {y+62}, {x+18} {y+25}" '
                     'fill="none" stroke="#222" stroke-width="1.4" marker-end="url(#arr)"/>')
            label(x, y + 51 + 13, text)
            continue
        if opt.get("curve"):
            x0, y0 = na["x"], na["y"] + na["r"] + 3
            x1, y1 = nb["x"] - nb["w"] / 2, nb["y"]
            c1, c2 = (x0, 470), (300, 470)
            p.append(f'<path d="M {x0} {y0} C {c1[0]} {c1[1]}, {c2[0]} {c2[1]}, {x1} {y1}" fill="none" '
                     'stroke="#222" stroke-width="1.4" marker-end="url(#arr)"/>')
            # rótulo centrado sobre la curva (t = 0.62), con fondo blanco como el resto de flechas
            t = 0.62
            b = [(1 - t) ** 3, 3 * (1 - t) ** 2 * t, 3 * (1 - t) * t * t, t ** 3]
            bx = b[0] * x0 + b[1] * c1[0] + b[2] * c2[0] + b[3] * x1
            by = b[0] * y0 + b[1] * c1[1] + b[2] * c2[1] + b[3] * y1
            label(bx, by + 4, text)
            continue
        tx, ty = opt.get("to_pt", (nb["x"], nb["y"]))
        dx, dy = tx - na["x"], ty - na["y"]
        d = (dx * dx + dy * dy) ** 0.5
        ux, uy = dx / d, dy / d
        sx = na["x"] + ux * _extent(na, ux, uy)
        sy = na["y"] + uy * _extent(na, ux, uy)
        if "to_pt" in opt:
            ex, ey = tx, ty
        else:
            ex = nb["x"] - ux * _extent(nb, ux, uy)
            ey = nb["y"] - uy * _extent(nb, ux, uy)
        p.append(f'<line x1="{sx:.1f}" y1="{sy:.1f}" x2="{ex:.1f}" y2="{ey:.1f}" '
                 'stroke="#222" stroke-width="1.4" marker-end="url(#arr)"/>')
        label((sx + ex) / 2 + lx_off, (sy + ey) / 2 + ly_off + 4, text)

    # --- flecha de arranque ---
    n0 = NODES["Q0"]
    p.append(f'<line x1="4" y1="{n0["y"]}" x2="{n0["x"]-n0["r"]-4}" y2="{n0["y"]}" '
             'stroke="#222" stroke-width="1.6" marker-end="url(#arr)"/>')

    # --- nodos ---
    for key, n in NODES.items():
        fill = "#e6f2e3" if n["acc"] else "#f1f1ef"
        if n.get("bad"):
            fill = "#fbe9e7"
        dash = ' stroke-dasharray="5 3"' if n.get("bad") else ""
        if n["kind"] == "c":
            x, y, r = n["x"], n["y"], n["r"]
            p.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{fill}" stroke="#222" '
                     f'stroke-width="1.5"{dash}/>')
            if n["acc"]:
                p.append(f'<circle cx="{x}" cy="{y}" r="{r-5}" fill="none" stroke="#222" '
                         'stroke-width="1.2"/>')
            p.append(f'<text x="{x}" y="{y+4}" font-size="11" text-anchor="middle" '
                     f'font-weight="600">{n["label"]}</text>')
            if "tok" in n:
                ty = y - r - 8 if key in ("Q_P", "Q_PRINT") else y - r - 8
                if key == "Q_NUM":
                    p.append(f'<text x="{x+r+8}" y="{y+4}" font-size="11" fill="#245a1f" '
                             f'font-style="italic">→ {n["tok"]}</text>')
                else:
                    p.append(f'<text x="{x}" y="{ty}" font-size="11" text-anchor="middle" '
                             f'fill="#245a1f" font-style="italic">→ {n["tok"]}</text>')
        else:
            x, y, w, h = n["x"], n["y"], n["w"], n["h"]
            for k, off in ((0, 0), (1, 4)):
                p.append(f'<rect x="{x-w/2+off}" y="{y-h/2+off}" width="{w-2*off}" '
                         f'height="{h-2*off}" rx="14" fill="{fill if k == 0 else "none"}" '
                         'stroke="#222" stroke-width="1.4"/>')
            if key == "OPS":
                p.append(f'<text x="{x}" y="{y-9}" font-size="11" text-anchor="middle" '
                         'font-weight="600">Q_ASSIGN  Q_ADD  Q_SUB  Q_MUL</text>')
                p.append(f'<text x="{x}" y="{y+6}" font-size="11" text-anchor="middle" '
                         'font-weight="600">Q_DIV  Q_LPAREN  Q_RPAREN  Q_SEMI</text>')
                p.append(f'<text x="{x}" y="{y+21}" font-size="9.5" text-anchor="middle" '
                         'fill="#444">(8 estados agrupados; sin transiciones de salida)</text>')
                p.append(f'<text x="{x}" y="{y+h/2+16}" font-size="11" text-anchor="middle" '
                         'fill="#245a1f" font-style="italic">→ OP_ASSIGN … PUNCT_SEMI '
                         '(un token por estado)</text>')
            else:
                p.append(f'<text x="{x}" y="{y+4}" font-size="11.5" text-anchor="middle" '
                         'font-weight="600">Q_WS (espacios y \\n)</text>')
                p.append(f'<text x="{x}" y="{y-h/2-6}" font-size="11" text-anchor="middle" '
                         'fill="#245a1f" font-style="italic">→ (sin token: se descarta)</text>')
    p.append("</svg>")
    return "\n".join(p)


# ----------------------------------------------------------------------------
# Tabla delta resumida (calculada desde DELTA real)
# ----------------------------------------------------------------------------
def delta_table_html():
    cols = [("p", [C.P]), ("r", [C.R]), ("i", [C.I]), ("n", [C.N]), ("t", [C.T]),
            ("otra letra", [C.LETTER]), ("0–9", [C.DIGIT]),
            ("op/delim.", [c for c, _ in OPS]), ("espacio \\t \\r \\n", [C.SPACE, C.NEWLINE]),
            ("OTHER", [C.OTHER])]
    op_states = [d for _, d in OPS]
    rows_order = [S.Q0, S.Q_P, S.Q_PR, S.Q_PRI, S.Q_PRIN, S.Q_PRINT, S.Q_ID, S.Q_BAD, S.Q_NUM]
    head = "<tr><th>Estado \\ clase</th>" + "".join(f"<th>{esc(n)}</th>" for n, _ in cols) + "</tr>"
    body = []

    def mark(st):
        return ("→ " if st is S.Q0 else "") + ("* " if st in ACCEPTING else "") + st.name

    for st in rows_order:
        cells = []
        for _, classes in cols:
            dests = {DELTA[(st, c)] for c in classes if (st, c) in DELTA}
            present = [c for c in classes if (st, c) in DELTA]
            if not dests:
                cells.append("–")
            elif present != classes:
                raise SystemExit(f"columna parcialmente definida en {st}")
            elif len(dests) == 1:
                cells.append(next(iter(dests)).name)
            elif dests == set(op_states):
                cells.append("Q_op†")
            else:
                raise SystemExit("celda ambigua")
        cls = ' class="bad"' if st is S.Q_BAD else ""
        body.append(f"<tr{cls}><td class='st'>{esc(mark(st))}</td>" +
                    "".join(f"<td>{esc(c)}</td>" for c in cells) + "</tr>")
    # filas sin transiciones de salida
    for st in op_states + [S.Q_WS]:
        assert not any(k[0] is st for k in DELTA), st
    body.append("<tr><td class='st'>* Q_ASSIGN … Q_SEMI, Q_WS</td>" + "<td>–</td>" * len(cols) + "</tr>")
    return f'<table class="delta">{head}{"".join(body)}</table>'


# ----------------------------------------------------------------------------
# Trazas y utilidades de ejemplos reales
# ----------------------------------------------------------------------------
class Node:
    """Nodo del árbol de derivación: no terminal, terminal (token) o ε."""

    def __init__(self, label, kind, lexeme=None, children=None):
        self.label, self.kind, self.lexeme = label, kind, lexeme
        self.children = children or []


class TreeBuilder:
    """Reconocedor de descenso recursivo propio del informe (NO es el de src/).

    Aplica la GLC LL(1) de GRAMMAR eligiendo la producción con un token de
    lookahead y construye el árbol de derivación sobre los tokens reales del Lexer.
    """

    def __init__(self, tokens):
        self.toks, self.i = tokens, 0

    @property
    def cur(self):
        return self.toks[self.i]

    def term(self, *names):
        tok = self.cur
        assert tok.type.name in names, f"se esperaba {names}, hay {tok.type.name}"
        self.i += 1
        return Node(tok.type.name, "t", lexeme=tok.lexeme)

    def sentencia(self):
        if self.cur.type.name == "ID":
            kids = [self.term("ID"), self.term("OP_ASSIGN"), self.expresion(), self.term("PUNCT_SEMI")]
        else:
            kids = [self.term("KW_PRINT"), self.expresion(), self.term("PUNCT_SEMI")]
        return Node("sentencia", "n", children=kids)

    def expresion(self):
        return Node("expresion", "n", children=[self.termino(), self.expresion_prima()])

    def expresion_prima(self):
        if self.cur.type.name in ("OP_ADD", "OP_SUB"):
            kids = [self.term("OP_ADD", "OP_SUB"), self.termino(), self.expresion_prima()]
        else:
            kids = [Node(EPS, "e")]
        return Node("expresion_prima", "n", children=kids)

    def termino(self):
        return Node("termino", "n", children=[self.factor(), self.termino_prima()])

    def termino_prima(self):
        if self.cur.type.name in ("OP_MUL", "OP_DIV"):
            kids = [self.term("OP_MUL", "OP_DIV"), self.factor(), self.termino_prima()]
        else:
            kids = [Node(EPS, "e")]
        return Node("termino_prima", "n", children=kids)

    def factor(self):
        t = self.cur.type.name
        if t == "PUNCT_LPAREN":
            kids = [self.term("PUNCT_LPAREN"), self.expresion(), self.term("PUNCT_RPAREN")]
        else:
            kids = [self.term("ID", "NUM")]
        return Node("factor", "n", children=kids)


def build_tree(source):
    """Árbol de ``sentencia`` para un programa de una sola sentencia; verifica hojas."""
    tokens = Lexer(source).tokenize()
    Parser(tokens).parse()  # el parser real también debe aceptar la entrada
    tb = TreeBuilder(tokens)
    root = tb.sentencia()
    assert tb.cur.type.name == "EOF", "el árbol no consumió toda la entrada"

    def leaves(n):
        if n.kind == "t":
            return [n.label]
        return [x for c in n.children for x in leaves(c)] if n.kind == "n" else []

    expected = [t.type.name for t in tokens if t.type.name != "EOF"]
    if leaves(root) != expected:
        raise SystemExit(f"Hojas del árbol {leaves(root)} != tokens {expected}")
    return root, expected


def tree_svg(root, ident):
    """Dibuja el árbol como SVG (hojas en columnas consecutivas, padres centrados)."""
    FS, DY, PADX = 11, 46, 14
    boxes = []

    def width(n):
        if n.kind == "e":
            return 14
        if n.kind == "t":
            return max(len(n.label), len(n.lexeme) + 2) * FS * 0.62 + 12
        return len(n.label) * FS * 0.6 + 12

    def height(n):
        return 30 if n.kind == "t" else 20

    def layout(n, depth):
        """Devuelve el contorno [(izq, der)] por nivel, relativo a la x de n (contornos de subárbol)."""
        n.depth, n.rel = depth, 0.0
        boxes.append(n)
        hw = width(n) / 2
        if not n.children:
            return [(-hw, hw)]
        acc, offs = [], []
        for c in n.children:
            cc = layout(c, depth + 1)
            off = 0.0
            for lv, (l, _r) in enumerate(cc):
                if lv < len(acc):
                    off = max(off, acc[lv][1] - l + PADX)
            offs.append(off)
            for lv, (l, r) in enumerate(cc):
                if lv < len(acc):
                    acc[lv] = (min(acc[lv][0], l + off), r + off)
                else:
                    acc.append((l + off, r + off))
        center = (offs[0] + offs[-1]) / 2
        for c, off in zip(n.children, offs):
            c.rel = off - center
        return [(-hw, hw)] + [(l - center, r - center) for l, r in acc]

    contour = layout(root, 0)

    def absx(n, x):
        n.x = x
        for c in n.children:
            absx(c, x + c.rel)

    shift = -min(l for l, _ in contour) + 4
    absx(root, shift)
    # comprobación final: ningún par de nodos del mismo nivel se solapa
    for i, a in enumerate(boxes):
        for b in boxes[i + 1:]:
            if a.depth == b.depth and abs(a.x - b.x) < (width(a) + width(b)) / 2 + 3:
                raise SystemExit(f"Nodos superpuestos en el árbol {ident}: {a.label} / {b.label}")
    xs = [max(r for _, r in contour) + shift + PADX + 4]
    maxd = max(n.depth for n in boxes)
    W = xs[0] - PADX + 8
    H = maxd * DY + 44
    p = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="-4 -6 {W:.0f} {H:.0f}" width="{min(100, W / 8.1):.0f}%" '
         'style="display:block;margin:0 auto" font-family="Segoe UI, Arial, sans-serif" role="img" '
         f'aria-label="Árbol de derivación {ident}">']
    cy = lambda n: n.depth * DY + 12  # noqa: E731

    def edges(n):
        for c in n.children:
            p.append(f'<line x1="{n.x:.1f}" y1="{cy(n) + height(n) / 2:.1f}" x2="{c.x:.1f}" '
                     f'y2="{cy(c) - height(c) / 2:.1f}" stroke="#555" stroke-width="1"/>')
            edges(c)

    edges(root)
    for n in boxes:
        w, h, y = width(n), height(n), cy(n)
        if n.kind == "n":
            p.append(f'<rect x="{n.x - w / 2:.1f}" y="{y - h / 2:.1f}" width="{w:.1f}" height="{h}" rx="3" '
                     'fill="#f1f1ee" stroke="#444" stroke-width="1"/>')
            p.append(f'<text x="{n.x:.1f}" y="{y + 4:.1f}" font-size="{FS}" text-anchor="middle" '
                     f'font-style="italic" fill="#111">{esc(n.label)}</text>')
        elif n.kind == "t":
            p.append(f'<rect x="{n.x - w / 2:.1f}" y="{y - h / 2:.1f}" width="{w:.1f}" height="{h}" rx="8" '
                     'fill="#e6f2e3" stroke="#245a1f" stroke-width="1.2"/>')
            p.append(f'<text x="{n.x:.1f}" y="{y - 2:.1f}" font-size="{FS - 1.5}" text-anchor="middle" '
                     f'fill="#245a1f">{esc(n.label)}</text>')
            p.append(f'<text x="{n.x:.1f}" y="{y + 9:.1f}" font-size="{FS + 0.5}" text-anchor="middle" '
                     f'font-weight="700" fill="#111" font-family="Consolas, monospace">«{esc(n.lexeme)}»</text>')
        else:
            p.append(f'<text x="{n.x:.1f}" y="{y + 4:.1f}" font-size="{FS + 2}" text-anchor="middle" '
                     'fill="#8a2d1f">ε</text>')
    p.append("</svg>")
    return "\n".join(p)


def lex_result(source):
    try:
        toks = Lexer(source).tokenize()
        return "; ".join(f'{t.type.name} «{t.lexeme}»' for t in toks if t.type.name != "EOF")
    except LexicalError as e:
        head = e.message.split(":")[0].rstrip(".")
        return f"Error léxico (línea {e.line}, col. {e.column}): {head}"


# ----------------------------------------------------------------------------
# Documento
# ----------------------------------------------------------------------------
CSS = r"""
@page { size: A4; margin: 2cm; }
* { box-sizing: border-box; }
html { font-size: 10pt; }
body { font-family: "Times New Roman", Times, serif; font-size: 10.5pt; line-height: 1.25;
       color: #111; margin: 0; text-align: justify; hyphens: auto; }
code, pre { font-family: Consolas, "Cascadia Mono", "Courier New", monospace; }
code { font-size: 9pt; background: #f1f1ee; padding: 0 2px; }
h1 { font-size: 13pt; margin: 9pt 0 3pt; padding-bottom: 1.5pt; border-bottom: 1.2px solid #333;
     page-break-after: avoid; text-align: left; }
h2 { font-size: 11pt; margin: 8pt 0 2pt; page-break-after: avoid; text-align: left; }
p { margin: 3pt 0; }
ul { margin: 3pt 0; padding-left: 15pt; }
ul.refs { list-style: none; padding-left: 0; }
ul.refs li { padding-left: 14pt; text-indent: -14pt; text-align: left; }
li { margin: 1pt 0; }
.marker { background: #fff3a8; padding: 0 3px; border: 1px dashed #b59b00; }
pre.code { font-size: 7.7pt; line-height: 1.2; background: #f6f6f3; border: 1px solid #c9c9c2;
           padding: 3pt 5pt; margin: 3pt 0 1pt; white-space: pre; overflow: hidden;
           page-break-inside: avoid; text-align: left; }
pre.out { font-size: 7.9pt; line-height: 1.22; background: #fbfbfb; border: 1px solid #bbb;
          border-left: 3px solid #555; padding: 3pt 5pt; margin: 2pt 0; white-space: pre-wrap;
          page-break-inside: avoid; text-align: left; }
pre.plain { font-size: 8pt; line-height: 1.25; margin: 2pt 0; white-space: pre; text-align: left; page-break-inside: avoid; }
.cap { font-size: 8.5pt; color: #333; margin: 1pt 0 5pt; text-align: left; }
table { border-collapse: collapse; margin: 4pt 0; page-break-inside: avoid; width: 100%;
        font-size: 8.8pt; line-height: 1.2; }
th, td { border: 1px solid #888; padding: 1pt 4pt; text-align: left; vertical-align: top; }
th { background: #e8e8e4; }
table.delta { font-size: 8pt; }
table.delta td, table.delta th { padding: 1pt 2.5pt; text-align: center; }
table.delta td.st { text-align: left; font-family: Consolas, monospace; white-space: nowrap; }
table.delta tr.bad td { background: #fbe9e7; }
table.center td, table.center th { text-align: center; }
.side { display: grid; grid-template-columns: auto auto; gap: 14pt; justify-content: start; }
.side.half { grid-template-columns: 1fr 1fr; }
.side pre { margin: 2pt 0; }
.fig { page-break-inside: avoid; margin: 4pt 0; }
.cover { height: 25cm; display: flex; flex-direction: column; justify-content: center;
         text-align: center; page-break-after: always; }
.cover .uni { font-size: 11pt; letter-spacing: 2px; text-transform: uppercase; color: #333; }
.cover h1.title { font-size: 25pt; border: none; text-align: center; margin: 16pt 0 6pt;
                  line-height: 1.15; }
.cover .uni2 { font-size: 11pt; color: #333; margin-top: 3pt; }
.cover .sub { font-size: 15pt; margin-bottom: 18pt; color: #222; }
.cover img.logo { height: 3.2cm; width: auto; display: block; margin: 0 auto 10pt; }
.cover table.meta { margin-bottom: 10pt; }
.cover table.integrantes th { background: #e8e8e4; text-align: left; }
.cover .foot { margin-top: 14pt; font-size: 11pt; color: #333; }
.cover table { width: 78%; margin: 0 auto; font-size: 10.5pt; }
.cover td { padding: 4pt 8pt; }
.cover td.k { width: 36%; background: #eeeeea; font-weight: bold; }
.newpage { page-break-before: always; }
.blk { page-break-inside: avoid; }
p.kn { page-break-after: avoid; }
@media screen { body { max-width: 17cm; margin: 0 auto; } }
"""


def build_html():
    # --- hechos reales ---
    FIRST, FOLLOW = compute_first_follow()
    doc_ff = docstring_first_follow()
    for n in NT:
        assert doc_ff[n] == (FIRST[n], FOLLOW[n]), f"FIRST/FOLLOW difiere del docstring en {n}"
    check_ll1(FIRST, FOLLOW)
    for n in NT:
        assert callable(getattr(Parser, n)), n
    n_transitions = verify_arrows_match_delta()

    per_mod, ran, secs, final = run_suite()
    suite_lines = (
        f"python -m unittest discover -s tests -t . -v\n"
        f"  tests.test_cli    : {len(per_mod['test_cli'])} pruebas, {per_mod['test_cli'].count('ok')} ok\n"
        f"  tests.test_usage  : {len(per_mod['test_usage'])} pruebas, {per_mod['test_usage'].count('ok')} ok\n"
        f"  tests.test_limits : {len(per_mod['test_limits'])} pruebas, {per_mod['test_limits'].count('ok')} ok\n"
        f"  tests.test_analizador: {len(per_mod['test_analizador'])} pruebas, {per_mod['test_analizador'].count('ok')} ok\n"
        f"  tests.test_gui    : {len(per_mod['test_gui'])} pruebas, {per_mod['test_gui'].count('ok')} ok\n"
        f"Ran {ran} tests in {secs}s\n{final}"
    )

    ejemplo_out, ejemplo_rc = run_cli("tests/valid/ejemplo.calc")
    lex_calc = (TESTS / "invalid" / "identificador_multiletra.calc").read_text(encoding="utf-8")
    sin_calc = (TESTS / "invalid" / "falta_punto_y_coma.calc").read_text(encoding="utf-8")
    lex_out, lex_rc = run_cli("tests/invalid/identificador_multiletra.calc")
    sin_out, sin_rc = run_cli("tests/invalid/falta_punto_y_coma.calc")
    rec_out, rec_rc = run_cli_source("print " + "(" * 5000 + "1" + ")" * 5000 + ";\n")
    rec_last = rec_out.split("\n")[-1]
    assert rec_rc == 1 and "límite de recursión del analizador" in rec_last

    # --- clasificacion de los casos de test_cli ---
    cats = {"Válidos (código 0)": [], "Error léxico (código 1)": [], "Error sintáctico (código 1)": []}
    for calc in sorted((TESTS / "valid").glob("*.calc")):
        cats["Válidos (código 0)"].append(calc.stem)
    for calc in sorted((TESTS / "invalid").glob("*.calc")):
        exp = calc.with_suffix(".expected").read_text(encoding="utf-8")
        key = "Error léxico (código 1)" if exp.startswith("Error [") else "Error sintáctico (código 1)"
        cats[key].append(calc.stem)
    assert sum(len(v) for v in cats.values()) == len(per_mod["test_cli"])

    # --- fragmentos ---
    lx, ps_, er = SRC / "lexer.py", SRC / "parser.py", SRC / "errors.py"
    f_delta = fragment_between(lx, "# --- Cadena de la palabra reservada", "delta.setdefault((src, cls), State.Q_BAD)")
    f_acc = fragment(lx, "ACCEPTING")
    f_loop = fragment_between(lx, "# Ejecución del AFD", "Carácter no reconocido", extra=1)
    f_adv = fragment(lx, "_advance", "Lexer", strip_doc=True)
    f_factor = fragment(ps_, "factor", "Parser", strip_doc=True)
    f_eprima = fragment(ps_, "expresion_prima", "Parser", strip_doc=True)
    f_match = fragment(ps_, "match", "Parser", strip_doc=True)
    f_parse = fragment(ps_, "parse", "Parser", strip_doc=True)
    f_err = fragment(er, "CompilerError", strip_doc=True)
    f_lexerr = fragment(er, "LexicalError")
    f_synerr = fragment(er, "SyntacticError")

    # --- tabla de modulos ---
    def nlines(name):
        return len((SRC / name).read_text(encoding="utf-8").splitlines())
    mods = [("tokens.py", "Enum <code>TokenType</code> y dataclass <code>Token</code>"),
            ("errors.py", "<code>CompilerError</code>, <code>LexicalError</code>, <code>SyntacticError</code>"),
            ("lexer.py", "AFD: <code>CharClass</code>, <code>State</code>, <code>DELTA</code>, <code>ACCEPTING</code>, <code>Lexer</code>"),
            ("parser.py", "Descenso recursivo LL(1): un método por no terminal"),
            ("analizador.py", "Pipeline compartido: <code>analizar(fuente)</code> → <code>ResultadoAnalisis</code>"),
            ("main.py", "CLI (<code>python src/main.py</code>)"),
            ("gui.py", "Aplicación gráfica con <code>tkinter</code> (<code>python src/gui.py</code>)")]
    mod_rows = "".join(f"<tr><td><code>src/{n}</code></td><td>{d}</td><td>{nlines(n)}</td></tr>"
                       for n, d in mods)

    # --- ejemplos lexicos reales ---
    ejemplos = ["p", "print", "print5", "5x", "printer", "X"]
    ex_rows = "".join(f"<tr><td><code>{esc(e)}</code></td><td>{esc(lex_result(e))}</td></tr>"
                      for e in ejemplos)

    # --- First/Follow ---
    ff_rows = "".join(
        f"<tr><td><code>{n}</code></td><td style='white-space:nowrap'>{esc(fmt_set(FIRST[n]))}</td>"
        f"<td>{esc(fmt_set(FOLLOW[n]))}</td></tr>" for n in NT)

    _el = ejemplo_out.split(chr(10))
    ej_a, ej_b = chr(10).join(_el[:12]), chr(10).join(_el[12:])
    root_a, toks_a = build_tree("print 2 + 3 * 4;\n")
    root_b, toks_b = build_tree("y = (x - 4) / 2;\n")
    svg_a, svg_b = tree_svg(root_a, "(a)"), tree_svg(root_b, "(b)")

    states_list = ", ".join(s.name for s in State)
    classes_list = ", ".join(c.name for c in CharClass)
    acc_list = ", ".join(s.name for s in State if s in ACCEPTING)
    non_acc = ", ".join(s.name for s in State if s not in ACCEPTING)

    ok_cli = per_mod["test_cli"].count("ok")
    case_rows = "".join(
        f"<tr><td>{esc(k)}</td><td>{len(v)} archivos <code>.calc</code></td></tr>"
        for k, v in cats.items())

    img_ok = base64.b64encode((ROOT / "docs" / "informe" / "gui_valido.png").read_bytes()).decode("ascii")
    img_err = base64.b64encode((ROOT / "docs" / "informe" / "gui_error.png").read_bytes()).decode("ascii")
    M = lambda t: f'<span class="marker">[{t}]</span>'  # noqa: E731
    # El logo no se versiona: se busca junto al generador o en _equipo/original/.
    # Si no está, la portada se genera sin él.
    logo = next((p for p in (ROOT / "docs" / "informe" / "logo_unida.jpg",
                             ROOT / "_equipo" / "original" / "logo_unida.jpg") if p.exists()), None)
    logo_img = ""
    if logo is not None:
        logo_b64 = base64.b64encode(logo.read_bytes()).decode("ascii")
        logo_img = f'<img class="logo" alt="Insignia UNIDA" src="data:image/jpeg;base64,{logo_b64}">'
    integrantes = [("Victor Rodas", "2023101206"), ("Facundo Mármol", "2024102113"),
                   ("Elias Cardozo", "2024100613"), ("Willian Paredes", "2024100645"),
                   ("Carlos Aguero", "2023100901"), ("Cristel Bogado", "2024200206")]
    int_rows = "".join(f"<tr><td>{esc(n)}</td><td>{m}</td></tr>" for n, m in integrantes)
    cover = f"""
<div class="cover">
  {logo_img}
  <div class="uni">UNIVERSIDAD DE LA INTEGRACIÓN DE LAS AMÉRICAS (UNIDA)</div>
  <div class="uni">FACULTAD DE INGENIERÍA</div>
  <div class="uni2">Carrera de Ingeniería en Informática</div>
  <h1 class="title">Trabajo Práctico Final<br>Informe Técnico</h1>
  <div class="sub">Compilador Mini-Calc: Analizador Léxico y Sintáctico</div>
  <table class="meta">
    <tr><td class="k">Asignatura</td><td>Teoría de Autómatas — 6° Semestre</td></tr>
    <tr><td class="k">Docente</td><td>Sebastian Fernandez Martinez</td></tr>
    <tr><td class="k">Repositorio</td><td><a href="https://github.com/bartj93/tp-automatas-mini-calc">https://github.com/bartj93/tp-automatas-mini-calc</a></td></tr>
    <tr><td class="k">Fecha de entrega</td><td>27 de noviembre de 2026</td></tr>
    <tr><td class="k">Puntaje total</td><td>20 puntos</td></tr>
  </table>
  <table class="meta integrantes">
    <tr><th>Integrante</th><th>Matrícula</th></tr>
    {int_rows}
  </table>
  <div class="foot">Asunción – Paraguay<br>2026</div>
</div>"""

    s_intro = f"""
<h1 class="newpage">1. Introducción</h1>
<p><b>Objetivo.</b> Diseñar e implementar desde cero las dos primeras fases de un compilador para
<b>Mini-Calc</b>, un lenguaje de juguete con variables de una sola letra minúscula, asignaciones, la
sentencia <code>print</code> y expresiones con <code>+ - * /</code> y paréntesis: un <b>analizador
léxico</b> basado en un Autómata Finito Determinista (AFD) con tabla de transición explícita y un
<b>analizador sintáctico</b> de descenso recursivo predictivo LL(1). Los fragmentos de código de este
informe se extrajeron de los archivos reales del proyecto.</p>
<p><b>Restricciones.</b> Solo la biblioteca estándar de Python 3.10 o superior (se emplean
<code>sys</code>, <code>enum</code>, <code>dataclasses</code> y <code>pathlib</code>); sin generadores
de analizadores ni bibliotecas de terceros (PLY, ANTLR, Lark, etc.). Alcance: solo se <i>analiza</i> (no se evalúa, sin AST ni generación de código). Python {esc(platform.python_version())}.</p>
<p><b>Ejecución.</b> Dos formas: por consola con la ruta de un archivo <code>.calc</code>
(<code>python src/main.py tests/valid/ejemplo.calc</code>) o con la aplicación gráfica
(<code>python src/gui.py</code>, sección 6); ambas comparten el mismo pipeline. Programa de ejemplo del enunciado:</p>
<pre class="plain">x = 10 + 5 * 2;
y = (x - 4) / 2;
print y;</pre>
<p><b>Organización del código.</b> Archivo <code>.calc</code> → <code>Lexer</code>
(tokeniza todo antes de imprimir) → <code>Parser</code> → resultado, coordinado por <code>analizar()</code>.</p>
<table><tr><th>Módulo</th><th>Rol</th><th>Líneas</th></tr>{mod_rows}</table>
"""

    s_lex = f"""
<h1>2. Especificación léxica</h1>
<p><b>Alfabeto Σ.</b> Letras <code>a–z</code> (solo minúsculas), dígitos <code>0–9</code>, los
operadores y delimitadores <code>+ - * / = ( ) ;</code> y los espacios en blanco (espacio, tabulación
<code>\\t</code>, retorno de carro <code>\\r</code> y salto de línea <code>\\n</code>), que se ignoran
sin generar token pero actualizan la posición. Todo otro carácter (mayúsculas, <code>.</code>,
<code>$</code>, <code>ñ</code>, …) está fuera de Σ.</p>
<table>
<tr><th>Categoría</th><th>Token</th><th>Expresión regular</th><th>Regla</th></tr>
<tr><td>Palabra reservada</td><td><code>KW_PRINT</code></td><td><code>print</code></td><td>Palabra exacta.</td></tr>
<tr><td>Identificador</td><td><code>ID</code></td><td><code>[a-z]</code></td><td>Una sola letra minúscula.</td></tr>
<tr><td>Literal numérico</td><td><code>NUM</code></td><td><code>[0-9]+</code></td><td>Enteros no negativos; se agrupan todos los dígitos consecutivos.</td></tr>
<tr><td>Asignación</td><td><code>OP_ASSIGN</code></td><td><code>=</code></td><td></td></tr>
<tr><td>Aritméticos</td><td><code>OP_ADD OP_SUB OP_MUL OP_DIV</code></td><td><code>\\+ - \\* /</code></td><td></td></tr>
<tr><td>Delimitadores</td><td><code>PUNCT_LPAREN PUNCT_RPAREN PUNCT_SEMI</code></td><td><code>\\( \\) ;</code></td><td></td></tr>
</table>
<p><b>Casos borde.</b> (a) Una sola letra, incluida <code>p</code>, es un <code>ID</code>; la secuencia
exacta <code>print</code> es <code>KW_PRINT</code>. (b) Cualquier secuencia continua de dos o más letras
distinta de <code>print</code> (<code>ab</code>, <code>pr</code>, <code>prin</code>,
<code>printer</code>) <i>no</i> se parte en varios <code>ID</code>: es un error léxico reportado en la
posición de su primera letra. (c) Un carácter fuera de Σ es un error léxico inmediato en su posición.
La tabla siguiente se calculó ejecutando el <code>Lexer</code> real sobre cada entrada (el nombre del
token y el lexema entre «»):</p>
<table><tr><th style="width:16%">Entrada</th><th>Resultado del Lexer real</th></tr>{ex_rows}</table>
<p>Obsérvese que <code>print5</code> da <code>KW_PRINT</code> seguido de <code>NUM</code> (después de
<code>print</code> solo una <i>letra</i> invalida la palabra) y que <code>5x</code> da <code>NUM</code> e
<code>ID</code>: el AFD no exige separadores entre tokens de distinto tipo.</p>
"""

    s_afd = f"""
<h1>3. Diseño del AFD</h1>
<h2>3.1 Definición formal</h2>
<p>El analizador léxico es el AFD <b>M = (Q, Σ, δ, q0, F)</b> definido en <code>lexer.py</code>:</p>
<ul>
<li><b>Q</b> = <code>State</code> ({len(State)} estados): {esc(states_list)}.</li>
<li><b>Σ</b> se agrupa en <code>CharClass</code> ({len(CharClass)} clases): {esc(classes_list)}. Las
letras <code>p r i n t</code> tienen clase propia porque intervienen en la palabra reservada;
<code>LETTER</code> es cualquier otra letra <code>a–z</code>; <code>OTHER</code> es todo carácter fuera
de Σ. La función <code>classify</code> asigna la clase de cada carácter.</li>
<li><b>q0</b> = <code>Q0</code>.</li>
<li><b>F</b> ({len(ACCEPTING)} estados, <code>ACCEPTING</code>): {esc(acc_list)}. No aceptan:
{esc(non_acc)}.</li>
<li><b>δ</b>: Q × Σ → Q es el diccionario <code>DELTA</code> con {len(DELTA)} transiciones; es una
función <i>parcial</i>: la ausencia de transición marca el fin del lexema.</li>
</ul>
<h2>3.2 Matriz de transición δ</h2>
{delta_table_html()}
<p class="cap">Matriz δ calculada a partir de <code>DELTA</code>; las columnas de operadores y de espacios
agrupan clases con el mismo comportamiento (la matriz completa es <code>DELTA</code> en <code>lexer.py</code>). «–» = sin transición. → estado inicial;
* estado de aceptación. † <code>Q_op</code>: un estado distinto por cada símbolo (<code>Q_ASSIGN</code>,
<code>Q_ADD</code>, …, <code>Q_SEMI</code>). La última fila agrupa los 9 estados terminales sin transiciones de salida.</p>
<h2>3.3 Diagrama de estados</h2>
<div class="fig">{build_svg()}
<p class="cap"><b>Figura 1.</b> Diagrama del AFD. Doble círculo (o doble borde) = estado de aceptación,
con el token que devuelve en verde; borde punteado = <code>Q_BAD</code>. Para legibilidad se
agrupan en un recuadro los 8 estados de operadores/delimitadores (cada uno con su única entrada desde
<code>Q0</code> según el símbolo: <code>=</code>→Q_ASSIGN, <code>+</code>→Q_ADD, <code>−</code>→Q_SUB,
<code>*</code>→Q_MUL, <code>/</code>→Q_DIV, <code>(</code>→Q_LPAREN, <code>)</code>→Q_RPAREN,
<code>;</code>→Q_SEMI) y, en otro recuadro, el estado <code>Q_WS</code> (espacio, <code>\\t</code>,
<code>\\r</code> y <code>\\n</code>). «salvo x» = cualquier letra <code>a–z</code> distinta de x. Un
carácter sin flecha de salida termina el lexema; en <code>Q0</code> la clase <code>OTHER</code> no tiene
transición (error léxico). Las {n_transitions} transiciones dibujadas coinciden con las de
<code>DELTA</code> (comprobado al generar el informe).</p></div>
<h2>3.4 Ejecución del AFD: coincidencia más larga y posición</h2>
<p><b>Coincidencia más larga (maximal munch).</b> El bucle interno de <code>tokenize</code> (fragmentos en 3.5) consume caracteres mientras exista
δ(estado, clase), de modo que el lexema es la cadena más larga aceptada: <code>123</code> es un único
<code>NUM</code> y <code>printer</code> se consume completo hasta <code>Q_BAD</code>, por lo que el
mensaje cita la palabra entera. El AFD nunca retrocede: los prefijos <code>pr</code>,
<code>pri</code>, <code>prin</code> no son de aceptación (<code>Q_PR</code>, <code>Q_PRI</code>,
<code>Q_PRIN</code> ∉ F), así que una palabra incompleta es error y no «un <code>ID</code> más un
resto».</p>
<p><b>Línea y columna.</b> Ambas empiezan en 1. Antes de cada lexema se guardan
<code>start_line</code> y <code>start_col</code>, que son la posición del token. <code>_advance</code>
suma 1 a la columna por cada carácter (la tabulación cuenta como una columna) y, ante
<code>\\n</code>, incrementa la línea y reinicia la columna a 1. La columna se mide en caracteres
Unicode del texto decodificado. El token <code>EOF</code> lleva la posición inmediatamente posterior
al último carácter.</p>
<h2>3.5 Del autómata al código</h2>
{code_block(f_delta, "núcleo de la función de transición δ: Q × Σ → Q como diccionario explícito (las filas de <code>Q0</code> figuran en la matriz de 3.2); la cadena <code>p→pr→pri→prin→print</code> reconoce la palabra reservada y <code>setdefault</code> desvía cualquier otra letra a <code>Q_BAD</code>.")}
{code_block(f_loop, "ejecución del AFD: partiendo de <code>q0</code> se aplica δ mientras esté definida (<code>DELTA.get</code>); al faltar transición se decide por el estado alcanzado: ∈ F (<code>ACCEPTING</code>) emite token; <code>Q0</code> = carácter fuera de Σ; otro estado = identificador inválido (rama omitida aquí). La posición la actualiza <code>_advance</code> (ver 3.4).")}
"""

    s_sint = f"""
<h1>4. Análisis sintáctico</h1>
<h2>4.1 Gramática original y recursión por la izquierda</h2>
<pre class="plain">programa         -&gt; lista_sentencias
lista_sentencias -&gt; sentencia lista_sentencias | ε
sentencia        -&gt; ID OP_ASSIGN expresion PUNCT_SEMI
                  | KW_PRINT expresion PUNCT_SEMI
expresion        -&gt; expresion OP_ADD termino
                  | expresion OP_SUB termino
                  | termino
termino          -&gt; termino OP_MUL factor
                  | termino OP_DIV factor
                  | factor
factor           -&gt; PUNCT_LPAREN expresion PUNCT_RPAREN
                  | ID | NUM</pre>
<p><code>expresion</code> y <code>termino</code> son recursivas por la izquierda. Un descenso recursivo
con un método por no terminal llamaría a <code>expresion()</code> como primera acción de
<code>expresion()</code> sin consumir ningún token: la recursión sería infinita (hasta agotar la pila).
La transformación estándar reescribe <b>A → Aα | β</b> como <b>A → βA′, A′ → αA′ | ε</b>. Aquí, para
<code>expresion</code>: β = <code>termino</code>, α = <code>OP_ADD termino | OP_SUB termino</code>; para
<code>termino</code>: β = <code>factor</code>, α = <code>OP_MUL factor | OP_DIV factor</code>.</p>
<h2>4.2 GLC LL(1) resultante</h2>
<pre class="plain">programa         -&gt; lista_sentencias
lista_sentencias -&gt; sentencia lista_sentencias | ε
sentencia        -&gt; ID OP_ASSIGN expresion PUNCT_SEMI | KW_PRINT expresion PUNCT_SEMI
expresion        -&gt; termino expresion_prima
expresion_prima  -&gt; OP_ADD termino expresion_prima | OP_SUB termino expresion_prima | ε
termino          -&gt; factor termino_prima
termino_prima    -&gt; OP_MUL factor termino_prima | OP_DIV factor termino_prima | ε
factor           -&gt; PUNCT_LPAREN expresion PUNCT_RPAREN | ID | NUM</pre>
<h2>4.3 FIRST y FOLLOW, y justificación de LL(1)</h2>
<table><tr><th style="width:19%">No terminal</th><th style="width:27%">FIRST</th><th>FOLLOW</th></tr>{ff_rows}</table>
<p class="cap">Calculados por punto fijo sobre la gramática anterior; coinciden con la tabla del
docstring de <code>parser.py</code> (comprobado al generar el informe).</p>
<p><b>La gramática es LL(1)</b>: con un único token de lookahead siempre hay una sola producción
aplicable, sin retroceso.</p>
<ul>
<li><b>Alternativas con FIRST disjuntos.</b> <code>sentencia</code>: {{ID}} y {{KW_PRINT}};
<code>factor</code>: {{PUNCT_LPAREN}}, {{ID}} y {{NUM}}; <code>expresion_prima</code>: {{OP_ADD}} y
{{OP_SUB}}; <code>termino_prima</code>: {{OP_MUL}} y {{OP_DIV}}.</li>
<li><b>No terminales anulables: FIRST ∩ FOLLOW = ∅.</b> <code>lista_sentencias</code>:
{{ID, KW_PRINT}} ∩ {{EOF}}; <code>expresion_prima</code>: {{OP_ADD, OP_SUB}} ∩ {{PUNCT_SEMI,
PUNCT_RPAREN}}; <code>termino_prima</code>: {{OP_MUL, OP_DIV}} ∩ {{OP_ADD, OP_SUB, PUNCT_SEMI,
PUNCT_RPAREN}}.</li>
</ul>
<p><b>Precedencia y asociatividad.</b> <code>*</code> y <code>/</code> ligan más fuerte que <code>+</code>
y <code>-</code> porque se resuelven un nivel más abajo (<code>termino</code>, invocado desde
<code>expresion</code>), y los paréntesis reinician el nivel (<code>factor → ( expresion )</code>). La
asociatividad por la izquierda se conserva porque los operadores de un mismo nivel se consumen en orden
de aparición. El parser solo reconoce la cadena: estas propiedades quedan en la estructura de las
llamadas, no en un árbol construido.</p>
<h2>4.4 Del parser al código</h2>
{code_block(f_factor, "método de <code>factor</code>: alternativas disjuntas elegidas con el lookahead (FIRST); es el punto donde el anidamiento de paréntesis reinicia la recursión (<code>factor → ( expresion )</code>).")}
{code_block(f_eprima, "<code>expresion_prima → OP_ADD termino expresion_prima | OP_SUB … | ε</code> implementada de forma recursiva, igual que la GLC (recursión por la derecha, que conserva la asociatividad por la izquierda); se aplica ε cuando el lookahead pertenece a FOLLOW. <code>termino_prima</code> es análoga; solo <code>lista_sentencias</code> usa un bucle <code>while</code>.")}
<h2>4.5 Casos de prueba teóricos: árboles de derivación</h2>
<p>Los árboles se construyeron con la GLC transformada LL(1) de 4.2 (la que implementa el parser),
incluidos los nodos ε de <code>expresion_prima</code> y <code>termino_prima</code>. La raíz es
<code>sentencia</code>: se omiten <code>programa</code> y <code>lista_sentencias</code>, que solo encadenan
sentencias. Las hojas son los tokens reales del <code>Lexer</code> (tipo y lexema «…»); al generar el informe
se comprobó que la secuencia de hojas sin ε coincide con la lista de tipos de token de la entrada.</p>
<div class="fig">{svg_a}
<p class="cap"><b>Figura 2(a).</b> Árbol de <code>print 2 + 3 * 4;</code>. El producto <code>3 * 4</code> queda
en un subárbol <code>termino</code> más profundo, hijo del <code>+</code>: se agrupa antes que la suma, es
decir, <code>*</code> tiene mayor precedencia que <code>+</code>. Los ε cierran <code>termino_prima</code> (tras
el <code>2</code> y tras el <code>4</code>) y <code>expresion_prima</code> (antes de <code>;</code>).</p></div>
<div class="fig">{svg_b}
<p class="cap"><b>Figura 2(b).</b> Árbol de <code>y = (x - 4) / 2;</code>. Los paréntesis hacen que
<code>x - 4</code> sea una <code>expresion</code> completa dentro de <code>factor</code>, que luego es el
operando izquierdo de <code>/</code>: el agrupamiento por paréntesis reinicia el nivel de precedencia y
la resta se resuelve antes que la división.</p></div>
"""

    cat_rows = """
<tr><td>Léxico</td><td><code>Carácter no reconocido '&lt;c&gt;'.</code></td></tr>
<tr><td>Léxico</td><td><code>Identificador inválido '&lt;palabra&gt;': las variables deben ser de una sola letra minúscula [a-z].</code> (palabra completa de letras consecutivas; posición de su primera letra)</td></tr>
<tr><td>Sintáctico</td><td><code>Se esperaba '&lt;símbolo&gt;' (&lt;TIPO&gt;), pero se encontró &lt;encontrado&gt;.</code> (<code>match</code> de <code>=</code>, <code>;</code>, <code>)</code>)</td></tr>
<tr><td>Sintáctico</td><td><code>Se esperaba una expresión ('(', identificador o número), pero se encontró &lt;encontrado&gt;.</code> (<code>factor</code> sin alternativa)</td></tr>
<tr><td>Sintáctico</td><td><code>Se esperaba una sentencia (identificador o 'print') o fin de archivo (EOF), pero se encontró &lt;encontrado&gt;.</code> (token residual o sentencia inválida)</td></tr>
<tr><td>Sintáctico</td><td><code>Expresión demasiado extensa o anidada: se superó el límite de recursión del analizador.</code> (<code>RecursionError</code>: expresión muy larga o con paréntesis muy anidados)</td></tr>"""
    s_err = f"""
<h1>5. Manejo de errores</h1>
<p class="kn"><b>Formato y fail-fast.</b> Ante el primer error léxico o sintáctico el programa se detiene y escribe
<code>Error [Línea L, Columna C]: mensaje</code> (<code>&lt;encontrado&gt;</code> es
<code>'lexema' (TIPO)</code> o <code>fin de archivo (EOF)</code>). Los errores se modelan con tres
clases; el mensaje con el formato exacto lo arma <code>__str__</code>:</p>
<div class="blk"><pre class="code">{esc(f_err.text)}


{esc(f_lexerr.text)}


{esc(f_synerr.text)}</pre>
<p class="cap"><b>Fragmento real de <code>errors.py</code></b> (líneas {f_err.first}–{f_synerr.last}; docstring de
<code>CompilerError</code> omitido). <i>Concepto:</i> los errores léxicos los detecta el AFD (sin transición
desde un estado que no acepta) y los sintácticos el parser (el lookahead no pertenece a
FIRST/FOLLOW esperado).</p></div>
<table><tr><th style="width:11%">Origen</th><th>Catálogo cerrado de mensajes</th></tr>{cat_rows}</table>
<p><b>Comportamiento léxico vs. sintáctico.</b> El <code>Lexer</code> tokeniza <i>todo</i> el archivo
antes de imprimir; por eso un <b>error léxico</b> produce <i>solo</i> la línea de error (sin
encabezados ni tokens). Si el análisis léxico termina bien, un <b>error sintáctico</b> aparece después
de ambos encabezados y de la lista completa de tokens, y no se imprime el mensaje de éxito. Todo se
escribe en la salida estándar. <b>Códigos de salida:</b> <code>0</code> éxito; <code>1</code> error
léxico o sintáctico; <code>2</code> error de uso (sin argumento o con más de uno, extensión distinta de
<code>.calc</code>, archivo ilegible), con el mensaje en stderr.</p>
<p><b>Ejemplo léxico</b> — <code>tests/invalid/identificador_multiletra.calc</code>
(<code>{esc(lex_calc.strip())}</code>), código de salida {lex_rc}:</p>
<pre class="out">{esc(lex_out)}</pre>
<p><b>Ejemplo sintáctico</b> — <code>tests/invalid/falta_punto_y_coma.calc</code> (dos líneas:
<code>x = 5</code> y <code>print x;</code>), código de salida {sin_rc}:</p>
<pre class="out">{esc(sin_out)}</pre>
<p><b>Límite de recursión.</b> Con <code>print</code> seguido de 5000 paréntesis anidados, en este
entorno el programa termina con código {rec_rc} y la salida
<code>{esc(rec_last)}</code> (sin traceback).</p>
"""


    s_gui = f"""
<h1>6. Aplicación con interfaz gráfica</h1>
<p>Además de la versión por consola, el analizador tiene una interfaz gráfica.
Se ejecuta con <code>python src/gui.py</code> (opcionalmente con la ruta de un <code>.calc</code>) y usa solo
<code>tkinter</code>/<code>ttk</code>. Componentes: botones <code>Abrir .calc…</code>, <code>Guardar</code>,
<code>Guardar como…</code>, <code>Analizar</code>, <code>Ejemplo válido</code> y <code>Ejemplo con error</code>; editor con números de línea
a la izquierda; a la derecha las pestañas <code>Tokens</code> (tabla Tipo, Lexema, Línea, Columna) y
<code>Salida</code> (el mismo texto que la CLI); y una barra de estado verde (<i>Análisis exitoso: N tokens, sin
errores</i>) o roja (<i>Error léxico/sintáctico — …</i>). Ante un error se resalta en rojo el carácter de la
línea y columna indicadas y se abre la pestaña <code>Salida</code>. <code>Analizar</code> siempre procesa el
contenido del archivo <code>.calc</code> <i>leído del disco</i> (si hay cambios sin guardar, pregunta antes). La
GUI y la CLI comparten <code>analizar()</code> de <code>src/analizador.py</code>, por lo que sus resultados
coinciden.</p>
<div class="fig side half"><div><img style="width:100%;border:1px solid #888" alt="GUI caso válido" src="data:image/png;base64,{img_ok}">
<p class="cap"><b>Figura 3(a).</b> Caso válido: <code>ejemplo.calc</code>, tabla de tokens y barra verde.</p></div>
<div><img style="width:100%;border:1px solid #888" alt="GUI caso con error" src="data:image/png;base64,{img_err}">
<p class="cap"><b>Figura 3(b).</b> Caso con error: <code>falta_punto_y_coma.calc</code>, error resaltado y barra roja.</p></div></div>
"""

    s_tests = f"""
<h1>7. Pruebas</h1>
<p><b>Estrategia.</b> Cinco módulos <code>unittest</code>; los tres primeros invocan la CLI real como subproceso:</p>
<ul>
<li><code>tests/test_cli.py</code>: genera una prueba por cada par <code>.calc</code>/<code>.expected</code>
de <code>tests/valid/</code> y <code>tests/invalid/</code>; compara la salida estándar completa y el
código de salida (0 para válidos, 1 para inválidos).</li>
<li><code>tests/test_usage.py</code> ({len(per_mod['test_usage'])} pruebas): errores de uso (código 2, mensaje en stderr).</li>
<li><code>tests/test_limits.py</code> ({len(per_mod['test_limits'])} pruebas): programas grandes y anidamiento; pasado el límite, error con código 1.</li>
<li><code>tests/test_analizador.py</code> ({len(per_mod['test_analizador'])} pruebas): <code>analizar()</code> directamente.</li>
<li><code>tests/test_gui.py</code> ({len(per_mod['test_gui'])} pruebas): ventana oculta; carga, análisis, tabla, barra de estado, resaltado y guardado (con aviso al sobrescribir un caso de <code>tests/</code>).</li>
</ul>
<table><tr><th style="width:30%">Categoría (test_cli)</th><th>Casos</th></tr>{case_rows}</table>
<p><b>Resultado real de la suite</b> (ejecutada al generar este informe):</p>
<pre class="out">{esc(suite_lines)}</pre>
<p><b>Salida real de <code>tests/valid/ejemplo.calc</code></b> (código de salida {ejemplo_rc}):</p>
<div class="side half"><pre class="out" style="white-space:pre">{esc(ej_a)}</pre><pre class="out" style="white-space:pre">{esc(ej_b)}</pre></div>
"""

    s_conc = """
<h1>8. Conclusiones y limitaciones</h1>
<p>Se implementó un analizador léxico (AFD con tabla δ explícita, estados <code>State</code> y clases
<code>CharClass</code>) y un analizador sintáctico de descenso recursivo LL(1) con un método por no
terminal sobre la GLC sin recursión por la izquierda, usando únicamente la biblioteca estándar. Los
fragmentos de este informe provienen del código real, y la suite automatizada pasa completa.</p>
<ul>
<li><b>Límite de recursión:</b> <code>expresion_prima</code> y <code>termino_prima</code> son recursivas como
la GLC, y <code>factor → ( expresion )</code> también, así que la profundidad de pila crece con la longitud de
la expresión y con el anidamiento de paréntesis; solo <code>lista_sentencias</code> usa un bucle. <code>analizar()</code>
fija <code>sys.setrecursionlimit(10_000)</code>. Medido en este equipo con <code>python src/main.py</code>
(depende del entorno): hasta 3329 niveles de paréntesis anidados y hasta 9990 términos
<code>1 + 1 + … + 1</code> (igual con <code>*</code>) se aceptan con código 0. Pasado el límite se informa
<code>Expresión demasiado extensa o anidada: se superó el límite de recursión del analizador.</code> en lugar de un
traceback. Las listas largas de sentencias no tienen este límite.</li>
<li><b>Solo análisis:</b> el programa no evalúa las expresiones, no construye un AST ni genera código.</li>
<li><b>Lenguaje acotado:</b> las variables son de una sola letra minúscula; no hay números decimales ni
signo unario, y mayúsculas, <code>.</code> y caracteres no ASCII se rechazan con error léxico.</li>
<li><b>Un error por ejecución:</b> por el diseño fail-fast solo se reporta el primer error.</li>
</ul>
"""

    s_ref = """
<h1>Referencias</h1>
<ul class="refs">
<li>Aho, A. V., Lam, M. S., Sethi, R., &amp; Ullman, J. D. (2008). <i>Compiladores: Principios, técnicas y herramientas</i> (2ª ed.). Pearson Educación. (Capítulos 3 y 4).</li>
<li>Cooper, K. D., &amp; Torczon, L. (2011). <i>Engineering a Compiler</i> (2ª ed.). Morgan Kaufmann.</li>
<li>Hopcroft, J. E., Motwani, R., &amp; Ullman, J. D. (2007). <i>Introducción a la teoría de autómatas, lenguajes y computación</i> (3ª ed.). Pearson Educación.</li>
<li>Wirth, N. (1996). <i>Compiler Construction</i>. Addison-Wesley.</li>
</ul>
"""

    return (
        '<!doctype html>\n<html lang="es"><head><meta charset="utf-8">'
        "<title>Informe técnico — Compilador Mini-Calc</title>"
        f"<style>{CSS}</style></head><body>{cover}{s_intro}{s_lex}{s_afd}{s_sint}{s_err}{s_gui}{s_tests}{s_conc}{s_ref}"
        "</body></html>"
    )


def find_edge():
    for c in (r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
              r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"):
        if Path(c).exists():
            return c
    raise SystemExit("No se encontró Microsoft Edge (msedge.exe).")


def main():
    OUT_HTML.parent.mkdir(parents=True, exist_ok=True)
    OUT_PDF.parent.mkdir(parents=True, exist_ok=True)
    OUT_HTML.write_text(build_html(), encoding="utf-8")
    print(f"HTML escrito: {OUT_HTML}")
    # Edge escribe primero en un archivo temporal: el PDF anterior solo se
    # reemplaza si el nuevo se generó bien.
    tmp_pdf = OUT_PDF.with_name(OUT_PDF.stem + ".tmp.pdf")
    if tmp_pdf.exists():
        tmp_pdf.unlink()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:
        cmd = [find_edge(), "--headless", "--disable-gpu", "--no-pdf-header-footer",
               f"--user-data-dir={profile}", f"--print-to-pdf={tmp_pdf}", OUT_HTML.as_uri()]
        subprocess.run(cmd, check=True, timeout=180, capture_output=True)
        # msedge.exe puede devolver el control antes de terminar de escribir
        # el PDF (sobre todo si hay otras instancias de Edge abiertas):
        # se espera hasta que el archivo exista y su tamaño se estabilice.
        tamanio_previo = -1
        for _ in range(120):
            if tmp_pdf.exists():
                tamanio = tmp_pdf.stat().st_size
                if tamanio > 0 and tamanio == tamanio_previo:
                    break
                tamanio_previo = tamanio
            time.sleep(0.5)
    if not tmp_pdf.exists() or tmp_pdf.stat().st_size == 0:
        raise SystemExit("Edge no generó el PDF.")
    os.replace(tmp_pdf, OUT_PDF)
    print(f"PDF escrito: {OUT_PDF} ({OUT_PDF.stat().st_size} bytes)")
    if shutil.which("pdftotext"):
        txt = subprocess.run(["pdftotext", str(OUT_PDF), "-"], capture_output=True).stdout
        print("Páginas (pdftotext):", txt.count(b"\f"))


if __name__ == "__main__":
    main()
