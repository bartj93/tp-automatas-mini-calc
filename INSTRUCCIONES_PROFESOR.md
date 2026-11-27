# Instrucciones para el profesor

Guía para descargar y probar **Mini-Calc**, el analizador léxico y sintáctico del Trabajo Práctico Final de Teoría de Autómatas. Lleva unos 5 minutos.

- **Repositorio:** [github.com/bartj93/tp-automatas-mini-calc](https://github.com/bartj93/tp-automatas-mini-calc)
- **Informe técnico:** `TP_Automatas_<Apellido>_<Nombre>.pdf`, entregado por cada integrante en la plataforma de la universidad
- **Video de demostración:** [`Video_Mini_Calc.mp4`](Video_Mini_Calc.mp4)
- **Documentación completa del proyecto:** [`README.md`](README.md)

---

## Paso 1. Verificar que Python esté instalado

El programa necesita **Python 3.10 o superior**. No hay que instalar ninguna librería: usa solo la biblioteca estándar (la ventana está hecha con `tkinter`, que viene con Python).

Abrir una terminal (en Windows: tecla Windows, escribir `cmd`, Enter) y ejecutar:

```bash
python --version
```

- Si aparece `Python 3.10` o un número mayor, seguir al paso 2.
- Si no se reconoce el comando, instalar Python desde [python.org/downloads](https://www.python.org/downloads/). En Windows, en la primera pantalla del instalador **marcar la casilla «Add python.exe to PATH»** y luego «Install Now». Cerrar y volver a abrir la terminal.
- En macOS y Linux el comando suele ser `python3`. En Debian/Ubuntu, si la ventana no abre por falta de `tkinter`: `sudo apt install python3-tk`.

## Paso 2. Descargar el programa

1. Entrar a [github.com/bartj93/tp-automatas-mini-calc](https://github.com/bartj93/tp-automatas-mini-calc).
2. Hacer clic en el botón verde **Code** y luego en **Download ZIP**.
3. Descomprimir el archivo descargado. Queda una carpeta llamada `tp-automatas-mini-calc-main`.

Con Git también se puede clonar:

```bash
git clone https://github.com/bartj93/tp-automatas-mini-calc.git
```

## Paso 3. Abrir una terminal en la carpeta del programa

- **Windows:** abrir la carpeta `tp-automatas-mini-calc-main` en el Explorador de archivos, hacer clic en la barra de direcciones (arriba, donde figura la ruta), escribir `cmd` y presionar Enter. Se abre una consola ya ubicada en la carpeta.
- **macOS / Linux:** abrir la Terminal y entrar a la carpeta, por ejemplo: `cd ~/Downloads/tp-automatas-mini-calc-main`.

La carpeta correcta es la que contiene `src`, `tests`, `docs` y `README.md`.

## Paso 4. Abrir la aplicación

```bash
python src/gui.py
```

Si `python` no se reconoce en Windows, usar `py src/gui.py`; en macOS/Linux, `python3 src/gui.py`.

Se abre la ventana **Mini-Calc — Analizador Léxico y Sintáctico**:

- arriba, los botones **Abrir .calc…**, **Guardar**, **Guardar como…**, **Analizar**, **Ejemplo válido** y **Ejemplo con error**;
- a la izquierda, el editor con el código fuente;
- a la derecha, las pestañas **Tokens** (tabla con tipo, lexema, línea y columna) y **Salida** (el resultado completo del análisis);
- abajo, la barra de estado: **verde** si el programa es correcto, **roja** si tiene un error.

## Paso 5. Probar los dos casos

### Caso 1: programa válido

1. Clic en **Ejemplo válido**. Se carga el programa del enunciado:
   ```text
   x = 10 + 5 * 2;
   y = (x - 4) / 2;
   print y;
   ```
2. Clic en **Analizar**.
3. **Resultado esperado:** la pestaña *Tokens* muestra los 21 tokens reconocidos y la barra inferior se pone **verde** con el texto «Análisis exitoso: 21 tokens, sin errores.».

### Caso 2: programa con error

1. Clic en **Ejemplo con error**. Se carga un programa al que le falta un `;`:
   ```text
   x = 5
   print x;
   ```
2. Clic en **Analizar**.
3. **Resultado esperado:** la barra inferior se pone **roja** con el texto
   «Error sintáctico — Error [Línea 2, Columna 1]: Se esperaba ';' (PUNCT_SEMI), pero se encontró 'print' (KW_PRINT).»
   El carácter donde se detectó el error queda resaltado en rojo en el editor y la pestaña *Salida* muestra el detalle.

## Paso 6 (opcional). Otros ejemplos

Con **Abrir .calc…** se puede abrir cualquiera de los 23 archivos de ejemplo de las carpetas `tests/valid` (8 programas correctos) y `tests/invalid` (15 programas con errores léxicos y sintácticos). Algunos de los errores:

| Archivo (`tests/invalid/`) | Tipo | Mensaje que muestra |
|---|---|---|
| `caracter_invalido.calc` | Léxico | `Error [Línea 2, Columna 7]: Carácter no reconocido '$'.` |
| `identificador_multiletra.calc` | Léxico | `Error [Línea 1, Columna 1]: Identificador inválido 'var': las variables deben ser de una sola letra minúscula [a-z].` |
| `parentesis_sin_cerrar.calc` | Sintáctico | `Error [Línea 1, Columna 11]: Se esperaba ')' (PUNCT_RPAREN), pero se encontró ';' (PUNCT_SEMI).` |

También se puede escribir un programa propio o modificar un ejemplo en el editor: **Guardar como…** (con otro nombre y extensión `.calc`) y luego **Analizar**. Si se presiona **Guardar** sobre un ejemplo de `tests/`, la app advierte que las pruebas automáticas comparan ese archivo con su salida esperada y ofrece guardarlo como archivo nuevo.

## Paso 7 (opcional). Versión de consola y pruebas automáticas

El mismo análisis desde la terminal, con la salida en el formato del enunciado:

```bash
python src/main.py tests/valid/ejemplo.calc
```

```bash
python src/main.py tests/invalid/caracter_invalido.calc
```

Todas las pruebas automáticas (70 en total; deben terminar con `OK`):

```bash
python -m unittest discover -s tests -t . -v
```

---

## Si algo no funciona

| Problema | Solución |
|---|---|
| `"python" no se reconoce como un comando` | Usar `py` en lugar de `python`, o reinstalar Python marcando «Add python.exe to PATH». |
| `can't open file ... src/gui.py` | La terminal no está en la carpeta correcta: debe ser la que contiene `src` y `tests` (paso 3). |
| `ModuleNotFoundError: No module named 'tkinter'` (Linux) | `sudo apt install python3-tk`. |
| La versión de Python es menor a 3.10 | Instalar una versión actual desde python.org. |
