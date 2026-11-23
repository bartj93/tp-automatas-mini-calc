# Mini-Calc: compilador minimalista (análisis léxico y sintáctico)

Trabajo Práctico Final de Teoría de Autómatas (Ingeniería en Informática).

**Mini-Calc** es un lenguaje de juguete con variables de una sola letra, asignaciones, la sentencia `print` y expresiones aritméticas con `+ - * /` y paréntesis. Este programa implementa las dos primeras fases de un compilador sobre un archivo fuente `.calc`:

- **Análisis léxico:** un Autómata Finito Determinista (AFD) con tabla de transición explícita convierte el texto en tokens `<TIPO, "LEXEMA", LÍNEA, COLUMNA>`.
- **Análisis sintáctico:** un parser de descenso recursivo predictivo LL(1) verifica que la secuencia de tokens pertenezca a la gramática.

El programa **no evalúa** las expresiones ni genera código: solo analiza y reporta. Está escrito desde cero, sin librerías de terceros ni generadores de lexers o parsers.

Las especificaciones completas (alfabeto, expresiones regulares, AFD, GLC, formatos de salida) están en el informe técnico, en la raíz del repositorio: hay una copia idéntica por integrante (`TP_Automatas_Apellido_Nombre.pdf`), por ejemplo [`TP_Automatas_Rodas_Victor.pdf`](TP_Automatas_Rodas_Victor.pdf).

> **Profesor:** la guía paso a paso para descargar y probar la aplicación está en [`INSTRUCCIONES_PROFESOR.md`](INSTRUCCIONES_PROFESOR.md).

## Descarga y ejecución (guía rápida)

### 1. Requisito: Python 3.10 o superior

No hay librerías que instalar: el programa usa solo la biblioteca estándar de Python (la interfaz gráfica usa `tkinter`, que viene incluido). Fue probado con Python 3.14 en Windows.

Para comprobar si Python está instalado, abrir una terminal y ejecutar:

```bash
python --version
```

Si responde `Python 3.10` o superior, pasar al paso 2. Si no:

- **Windows:** descargar el instalador desde [python.org/downloads](https://www.python.org/downloads/) y, en la primera pantalla, **marcar «Add python.exe to PATH»** antes de «Install Now».
- **macOS:** instalador de [python.org/downloads](https://www.python.org/downloads/). En macOS y Linux el comando suele ser `python3` en lugar de `python`.
- **Linux (Debian/Ubuntu):** si la interfaz gráfica no abre por falta de `tkinter`, instalarlo con `sudo apt install python3-tk`.

### 2. Descargar el programa

**Opción A, sin Git (más simple):**

1. Abrir [github.com/bartj93/tp-automatas-mini-calc](https://github.com/bartj93/tp-automatas-mini-calc).
2. Botón verde **Code** → **Download ZIP**.
3. Descomprimir el ZIP. Queda una carpeta llamada `tp-automatas-mini-calc-main`.

**Opción B, con Git:**

```bash
git clone https://github.com/bartj93/tp-automatas-mini-calc.git
```

### 3. Abrir una terminal dentro de la carpeta del programa

- **Windows:** abrir la carpeta descomprimida en el Explorador, hacer clic en la barra de direcciones, escribir `cmd` y presionar Enter. Se abre una consola ya ubicada en esa carpeta.
- **macOS / Linux:** abrir la Terminal y entrar a la carpeta con `cd`, por ejemplo `cd ~/Downloads/tp-automatas-mini-calc-main`.

La carpeta correcta es la que contiene `src/`, `tests/` y `README.md`.

### 4. Ejecutar la aplicación gráfica

```bash
python src/gui.py
```

(En Windows, si `python` no se reconoce, probar `py src/gui.py`; en macOS/Linux, `python3 src/gui.py`.)

Se abre la ventana **Mini-Calc — Analizador Léxico y Sintáctico**. Para ver los dos casos:

| Caso | Pasos | Resultado esperado |
|---|---|---|
| **Programa válido** | Botón **Ejemplo válido** → **Analizar** | Pestaña *Tokens* con 21 tokens y barra inferior **verde**: «Análisis exitoso: 21 tokens, sin errores.» |
| **Programa con error** | Botón **Ejemplo con error** → **Analizar** | Barra inferior **roja**: «Error sintáctico — Error [Línea 2, Columna 1]: Se esperaba ';' (PUNCT_SEMI), pero se encontró 'print' (KW_PRINT).»; el carácter del error queda resaltado en rojo en el editor y la pestaña *Salida* muestra el detalle. |

También se puede abrir cualquier archivo con **Abrir .calc…** (hay 23 ejemplos en `tests/valid/` y `tests/invalid/`), o escribir un programa en el editor, guardarlo con **Guardar como…** (extensión `.calc`) y presionar **Analizar**. Para modificar un ejemplo sin sobrescribirlo, usar **Guardar como…** con otro nombre. Si se presiona **Guardar** sobre un ejemplo de `tests/`, la app advierte antes de sobrescribirlo y ofrece guardarlo como archivo nuevo.

### 5. (Opcional) Versión de consola y pruebas automáticas

Analizar un archivo desde la terminal:

```bash
python src/main.py tests/valid/ejemplo.calc
```

```bash
python src/main.py tests/invalid/caracter_invalido.calc
```

Ejecutar todas las pruebas automáticas (debe terminar con `OK`):

```bash
python -m unittest discover -s tests -t . -v
```

## Uso

### Aplicación gráfica

Desde la raíz del proyecto:

```bash
python src/gui.py
```

(opcional: `python src/gui.py ruta/archivo.calc` abre ese archivo al iniciar). La ventana tiene una barra de botones (`Abrir .calc…`, `Guardar`, `Guardar como…`, `Analizar`, `Ejemplo válido`, `Ejemplo con error`), un editor con números de línea a la izquierda y, a la derecha, las pestañas `Tokens` (tabla Tipo, Lexema, Línea, Columna) y `Salida` (el mismo texto que la consola). La barra de estado inferior es verde en éxito (`Análisis exitoso: N tokens, sin errores.`) o roja en error (`Error léxico — ...` / `Error sintáctico — ...`); en ese caso se resalta en rojo el carácter del error en el editor. `Ejemplo válido` carga `tests/valid/ejemplo.calc` y `Ejemplo con error` carga `tests/invalid/falta_punto_y_coma.calc`. `Analizar` siempre procesa el contenido del archivo `.calc` leído del disco (si hay cambios sin guardar, pregunta antes). `Guardar` (Ctrl+S) escribe sobre el archivo abierto; si es un caso de `tests/` con cambios, primero advierte que su `.expected` quedará desactualizado y ofrece Sí: `Guardar como…` (por defecto), No: sobrescribir igual, Cancelar; `Guardar como…` (Ctrl+Shift+S) guarda en un archivo nuevo y, si el actual es un caso de `tests/`, abre el diálogo en la raíz del proyecto. La GUI y la consola comparten `analizar()` de `src/analizador.py`.

### Consola

```bash
python src/main.py tests/valid/ejemplo.calc
```

Ejemplo de entrada (`tests/valid/ejemplo.calc`):

```text
x = 10 + 5 * 2;
y = (x - 4) / 2;
print y;
```

Salida (ejecución exitosa, código de salida `0`):

```text
=== INICIO DE ANÁLISIS LÉXICO ===
<ID, "x", 1, 1>
<OP_ASSIGN, "=", 1, 3>
<NUM, "10", 1, 5>
<OP_ADD, "+", 1, 8>
<NUM, "5", 1, 10>
<OP_MUL, "*", 1, 12>
<NUM, "2", 1, 14>
<PUNCT_SEMI, ";", 1, 15>
<ID, "y", 2, 1>
<OP_ASSIGN, "=", 2, 3>
<PUNCT_LPAREN, "(", 2, 5>
<ID, "x", 2, 6>
<OP_SUB, "-", 2, 8>
<NUM, "4", 2, 10>
<PUNCT_RPAREN, ")", 2, 11>
<OP_DIV, "/", 2, 13>
<NUM, "2", 2, 15>
<PUNCT_SEMI, ";", 2, 16>
<KW_PRINT, "print", 3, 1>
<ID, "y", 3, 7>
<PUNCT_SEMI, ";", 3, 8>
=== INICIO DE ANÁLISIS SINTÁCTICO ===
El análisis sintáctico finalizó exitosamente sin errores.
```

### Ejemplos de error

Los errores detienen la ejecución en el primer fallo, imprimen el mensaje con el formato `Error [Línea L, Columna C]: mensaje` y terminan con código `1`.

**Error léxico** (`tests/invalid/caracter_invalido.calc`): el `$` no pertenece al alfabeto. No se imprime ningún token porque el análisis léxico se completa antes de mostrar nada.

```text
Error [Línea 2, Columna 7]: Carácter no reconocido '$'.
```

**Error sintáctico** (`tests/invalid/falta_punto_y_coma.calc`): falta el `;` antes de `print`. Como el análisis léxico terminó bien, se muestran los tokens y luego el error.

```text
=== INICIO DE ANÁLISIS LÉXICO ===
<ID, "x", 1, 1>
<OP_ASSIGN, "=", 1, 3>
<NUM, "5", 1, 5>
<KW_PRINT, "print", 2, 1>
<ID, "x", 2, 7>
<PUNCT_SEMI, ";", 2, 8>
=== INICIO DE ANÁLISIS SINTÁCTICO ===
Error [Línea 2, Columna 1]: Se esperaba ';' (PUNCT_SEMI), pero se encontró 'print' (KW_PRINT).
```

### Códigos de salida

| Código | Significado |
|:---:|---|
| `0` | Análisis léxico y sintáctico exitosos. |
| `1` | Error léxico o sintáctico (el mensaje va a la salida estándar). |
| `2` | Error de uso: argumentos incorrectos, extensión distinta de `.calc` o archivo no legible. El mensaje va a la salida de error (stderr). |

## Pruebas

Ejecutar toda la suite desde la raíz del proyecto:

```bash
python -m unittest discover -s tests -t . -v
```

Se ejecutan 70 pruebas: 23 en `tests/test_cli.py` (generadas automáticamente a partir de cada par `.calc`/`.expected` de `tests/valid/` y `tests/invalid/`), 4 en `tests/test_usage.py` (errores de uso), 6 en `tests/test_limits.py` (programas grandes y anidamiento de paréntesis), 27 en `tests/test_analizador.py` (la función `analizar()`) y 10 en `tests/test_gui.py` (la ventana con `root.withdraw()`, incluidos `Guardar como…` y la advertencia al sobrescribir un caso de prueba).

Ejecutar una sola prueba:

```bash
python -m unittest tests.test_cli.TestCLI.test_valid_ejemplo
```

El nombre sigue el patrón `test_<carpeta>_<nombre_del_archivo>`, por ejemplo `test_invalid_falta_punto_y_coma`.

### Agregar un caso nuevo

1. Crear `X.calc` en `tests/valid/` (debe ejecutarse sin error) o en `tests/invalid/` (debe fallar).
2. Crear `X.expected` junto a él con la salida exacta esperada por el programa, incluido el mensaje de error si corresponde.
3. Correr la suite. El runner descubre el par automáticamente; no hay que registrarlo en ningún lado.

## Estructura del proyecto

```text
.
├── .gitignore                # Excluye __pycache__/ y *.pyc
├── README.md                 # Este archivo
├── INSTRUCCIONES_PROFESOR.md # Guía paso a paso para descargar y probar la aplicación
├── TP_Automatas_<Apellido>_<Nombre>.pdf  # Informe técnico: 6 copias idénticas, una por integrante
├── docs/
│   └── informe/
│       ├── generar_informe.py  # Regenera el informe: python docs/informe/generar_informe.py
│       ├── capturar.py         # Regenera las capturas de la GUI (requiere entorno gráfico)
│       ├── gui_valido.png      # Captura de la GUI: caso válido
│       ├── gui_error.png       # Captura de la GUI: caso con error
│       └── informe.html        # HTML intermedio del informe (generado)
├── src/
│   ├── tokens.py             # Enum TokenType y dataclass Token <TIPO, "LEXEMA", LÍNEA, COLUMNA>
│   ├── errors.py             # CompilerError, LexicalError y SyntacticError con el formato exacto
│   ├── lexer.py              # Analizador léxico: AFD con tabla de transición DELTA
│   ├── parser.py             # Analizador sintáctico: descenso recursivo LL(1)
│   ├── analizador.py         # Pipeline compartido: analizar(fuente) -> ResultadoAnalisis
│   ├── main.py               # Punto de entrada CLI: validación de argumentos y pipeline
│   └── gui.py                # Aplicación gráfica (tkinter): python src/gui.py
└── tests/
    ├── __init__.py
    ├── test_cli.py           # Casos valid/invalid generados desde los .calc y .expected
    ├── test_usage.py         # Errores de uso (código 2)
    ├── test_limits.py        # Programas grandes y anidamiento profundo
    ├── test_analizador.py    # La función analizar()
    ├── test_gui.py           # La ventana (tkinter, oculta)
    ├── valid/                # Programas que deben analizarse sin error (código 0)
    └── invalid/              # Programas con errores léxicos o sintácticos (código 1)
```

## Diseño

El detalle formal (AFD, matriz de transición, transformación de la GLC, FIRST/FOLLOW y árboles de derivación) está en el informe técnico (`TP_Automatas_<Apellido>_<Nombre>.pdf`, en la raíz). Aquí solo se resume cómo se refleja en el código.

**Analizador léxico (`src/lexer.py`).** Es un AFD explícito:

- `State` enumera el conjunto de estados Q (por ejemplo `Q0`, `Q_P`, `Q_PRINT`, `Q_ID`, `Q_BAD`, `Q_NUM` y un estado de aceptación por operador o delimitador).
- `CharClass` define las clases de caracteres de Σ que lee la tabla.
- `DELTA` es la tabla de transición δ: Q × Σ → Q.
- `ACCEPTING` asocia cada estado de aceptación con el tipo de token que produce.

Cuando no hay transición, el lexema termina (coincidencia más larga). Si el estado no es de aceptación, por ejemplo `ab` o `prin`, se reporta un error de identificador inválido. Si el carácter no pertenece a Σ, se reporta un error de carácter no reconocido.

**Analizador sintáctico (`src/parser.py`).** Es un descenso recursivo LL(1) con un método por cada no terminal de la GLC transformada, sin recursión por la izquierda:

```text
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
factor           -> PUNCT_LPAREN expresion PUNCT_RPAREN
                  | ID
                  | NUM
```

Solo `lista_sentencias` se implementa como bucle `while`; `expresion_prima` y `termino_prima` son recursivas, igual que en la GLC (recursión por la derecha que conserva la asociatividad por la izquierda), y `factor` → `expresion` recurre en el anidamiento de paréntesis. Al terminar `programa()`, el parser verifica que el token actual sea `EOF`.

## Criterios de evaluación

| Criterio | Ponderación |
|---|:---:|
| Analizador léxico | 30 % |
| Analizador sintáctico | 40 % |
| Manejo de errores | 15 % |
| Código y pruebas | 15 % |

Total del TP: 20 puntos.

## División del trabajo

Cada integrante realiza **dos commits** con el código (la cátedra exige más de uno por integrante) y, al final, un tercero con su copia del informe técnico (`TP_Automatas_<Apellido>_<Nombre>.pdf`):

| Integrante | Commit 1 | Commit 2 |
|---|---|---|
| Victor Rodas | `.gitignore`, `README.md`, `INSTRUCCIONES_PROFESOR.md` — Estructura inicial y guías | `src/tokens.py`, `src/errors.py` — Tokens y excepciones |
| Facundo Mármol | `src/lexer.py` — AFD y tabla de transición δ | `tests/valid/` — Casos de prueba válidos |
| Elias Cardozo | `src/parser.py` — Parser de descenso recursivo LL(1) | `tests/invalid/` — Casos de prueba con errores |
| Willian Paredes | `src/analizador.py` — Pipeline léxico → sintáctico compartido | `tests/__init__.py`, `tests/test_cli.py`, `tests/test_usage.py`, `tests/test_limits.py` — Runners de prueba |
| Carlos Aguero | `src/gui.py` — Interfaz gráfica | `tests/test_analizador.py`, `tests/test_gui.py` — Pruebas del pipeline y de la GUI |
| Cristel Bogado | `src/main.py` — Punto de entrada por consola (CLI) | `docs/` — Generador del informe y capturas |

## Limitaciones conocidas

- **Límite de recursión:** el parser es recursivo (`expresion_prima`, `termino_prima` y `factor` → `expresion`), por lo que la profundidad máxima depende de la pila de Python; `analizar()` (en `src/analizador.py`) fija `sys.setrecursionlimit(10_000)`. Medido en este equipo con `python src/main.py` (depende del entorno): hasta 3329 niveles de paréntesis anidados y hasta 9990 términos `1 + 1 + ... + 1` (igual con `*`) se aceptan con código `0`. Pasado el límite, el programa termina con `Error [Línea L, Columna C]: Expresión demasiado extensa o anidada: se superó el límite de recursión del analizador.` y código `1`.
- El programa solo analiza: no evalúa expresiones, no construye un AST y no genera código.
- Las variables son estrictamente de una letra minúscula (`a`-`z`). Las mayúsculas, el punto decimal y otros caracteres fuera de Σ se rechazan con error léxico.
