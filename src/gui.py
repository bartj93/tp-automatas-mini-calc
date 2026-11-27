"""Interfaz grafica (tkinter) del compilador Mini-Calc.

Muestra el resultado del pipeline compartido ``analizador.analizar``:

* fase lexica: AFD de ``Lexer`` (tabla de transicion delta: Q x Sigma -> Q);
* fase sintactica: ``Parser`` de descenso recursivo predictivo LL(1) con una
  funcion por no terminal de la GLC transformada.

Ejecucion::

    python src/gui.py [ruta/archivo.calc]

Diseno testeable: los dialogos (``filedialog``, ``messagebox``) solo se invocan
desde los manejadores de botones (``_on_*``), desde ``analizar()`` unicamente
cuando hay que resolver cambios sin guardar o un texto sin archivo, y desde
``guardar()`` cuando se va a sobrescribir un caso de prueba de ``tests/``. Los
metodos ``abrir_archivo(ruta)`` y ``analizar()`` (con el editor sin cambios y
un archivo abierto) funcionan con la ventana oculta y sin dialogos.
"""

import sys
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, font as tkfont, messagebox, ttk

from analizador import ResultadoAnalisis, analizar as analizar_fuente

# Raiz del proyecto calculada desde este archivo (no depende del cwd).
RAIZ = Path(__file__).resolve().parent.parent
# Casos de prueba: cada .calc tiene al lado su .expected con la salida exacta.
CARPETA_TESTS = RAIZ / "tests"
RUTA_EJEMPLO_VALIDO = RAIZ / "tests" / "valid" / "ejemplo.calc"
RUTA_EJEMPLO_ERROR = RAIZ / "tests" / "invalid" / "falta_punto_y_coma.calc"

TITULO = "Mini-Calc — Analizador Léxico y Sintáctico"

# Colores de la barra de estado.
COLOR_OK = ("#2e7d32", "#ffffff")
COLOR_ERROR = ("#c62828", "#ffffff")
COLOR_INFO = ("#e0e0e0", "#212121")


class MiniCalcApp:
    """Ventana principal: editor de codigo, tokens, salida y barra de estado."""

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.ruta: Path | None = None  # archivo .calc actual (None = texto nuevo)
        self._texto_base = ""  # contenido considerado "guardado"
        self._programatico = False  # True mientras la app modifica el editor
        self._lineas_numeradas = 0
        self.ultimo_error_uso: str | None = None  # texto para el cuadro de error
        self.resultado: ResultadoAnalisis | None = None

        root.title(TITULO)
        root.geometry("1100x650")
        root.minsize(800, 450)

        self._fuente = tkfont.nametofont("TkFixedFont").copy()
        self._fuente.configure(size=11)

        self._crear_barra_botones()
        self._crear_paneles()
        self._crear_barra_estado()
        self._enlazar_eventos()

        self._set_estado("Abra un archivo .calc, cargue un ejemplo o escriba un programa.", "info")
        self._actualizar_etiqueta_ruta()

    # ------------------------------------------------------------------ UI

    def _crear_barra_botones(self) -> None:
        """Barra superior: botones y etiqueta con la ruta del archivo."""
        marco = ttk.Frame(self.root, padding=(8, 8, 8, 2))
        marco.pack(side="top", fill="x")
        botones = (
            ("Abrir .calc…", self._on_abrir),
            ("Guardar", self._on_guardar),
            ("Guardar como…", self._on_guardar_como),
            ("Analizar", self._on_analizar),
            ("Ejemplo válido", self._on_ejemplo_valido),
            ("Ejemplo con error", self._on_ejemplo_error),
        )
        self.botones: dict[str, ttk.Button] = {}
        for texto, comando in botones:
            boton = ttk.Button(marco, text=texto, command=comando)
            boton.pack(side="left", padx=(0, 6))
            self.botones[texto] = boton

        self.var_ruta = tk.StringVar()
        self.lbl_ruta = ttk.Label(self.root, textvariable=self.var_ruta, padding=(10, 2, 8, 4))
        self.lbl_ruta.pack(side="top", fill="x")

    def _crear_paneles(self) -> None:
        """Cuerpo: editor con numeros de linea (izq.) y pestanas (der.)."""
        paned = ttk.PanedWindow(self.root, orient="horizontal")
        paned.pack(side="top", fill="both", expand=True, padx=8, pady=(0, 6))

        # --- Editor + numeros de linea + barras de desplazamiento
        izq = ttk.Frame(paned)
        paned.add(izq, weight=1)
        izq.rowconfigure(0, weight=1)
        izq.columnconfigure(1, weight=1)

        self.numeros = tk.Text(
            izq, width=5, padx=4, pady=2, takefocus=0, state="disabled", wrap="none",
            font=self._fuente, background="#f0f0f0", foreground="#757575",
            relief="flat", borderwidth=0, cursor="arrow", highlightthickness=0,
        )
        self.numeros.tag_configure("derecha", justify="right")
        self.numeros.grid(row=0, column=0, sticky="ns")

        self.editor = tk.Text(
            izq, wrap="none", undo=True, font=self._fuente, padx=4, pady=2,
            background="#ffffff", foreground="#111111", insertbackground="#111111",
            relief="solid", borderwidth=1, highlightthickness=0,
        )
        self.editor.grid(row=0, column=1, sticky="nsew")
        self.editor.tag_configure("error_pos", background="#e53935", foreground="#ffffff")

        self.scroll_y = ttk.Scrollbar(izq, orient="vertical", command=self._scroll_vertical)
        self.scroll_y.grid(row=0, column=2, sticky="ns")
        scroll_x = ttk.Scrollbar(izq, orient="horizontal", command=self.editor.xview)
        scroll_x.grid(row=1, column=1, sticky="ew")
        self.editor.configure(yscrollcommand=self._on_yscroll, xscrollcommand=scroll_x.set)

        # --- Pestanas Tokens / Salida
        der = ttk.Frame(paned)
        paned.add(der, weight=1)
        self.pestanas = ttk.Notebook(der)
        self.pestanas.pack(fill="both", expand=True)

        tab_tokens = ttk.Frame(self.pestanas)
        tab_salida = ttk.Frame(self.pestanas)
        self.pestanas.add(tab_tokens, text="Tokens")
        self.pestanas.add(tab_salida, text="Salida")
        self.tab_tokens, self.tab_salida = tab_tokens, tab_salida

        tab_tokens.rowconfigure(0, weight=1)
        tab_tokens.columnconfigure(0, weight=1)
        columnas = (("tipo", "Tipo", 150, "w"), ("lexema", "Lexema", 130, "w"),
                    ("linea", "Línea", 70, "center"), ("columna", "Columna", 80, "center"))
        self.tabla = ttk.Treeview(
            tab_tokens, columns=[c[0] for c in columnas], show="headings", selectmode="browse"
        )
        for ident, titulo, ancho, ancla in columnas:
            self.tabla.heading(ident, text=titulo)
            self.tabla.column(ident, width=ancho, anchor=ancla, stretch=(ident == "lexema"))
        self.tabla.grid(row=0, column=0, sticky="nsew")
        sb_tabla = ttk.Scrollbar(tab_tokens, orient="vertical", command=self.tabla.yview)
        sb_tabla.grid(row=0, column=1, sticky="ns")
        self.tabla.configure(yscrollcommand=sb_tabla.set)

        tab_salida.rowconfigure(0, weight=1)
        tab_salida.columnconfigure(0, weight=1)
        self.salida = tk.Text(
            tab_salida, wrap="word", state="disabled", font=self._fuente, padx=6, pady=4,
            background="#fafafa", foreground="#111111", relief="flat", highlightthickness=0,
        )
        self.salida.grid(row=0, column=0, sticky="nsew")
        sb_sal_y = ttk.Scrollbar(tab_salida, orient="vertical", command=self.salida.yview)
        sb_sal_y.grid(row=0, column=1, sticky="ns")
        self.salida.configure(yscrollcommand=sb_sal_y.set)

    def _crear_barra_estado(self) -> None:
        """Barra inferior de color (verde = exito, roja = error)."""
        self.var_estado = tk.StringVar()
        self.lbl_estado = tk.Label(
            self.root, textvariable=self.var_estado, anchor="w", padx=10, pady=6,
            font=("Segoe UI", 10, "bold"),
        )
        self.lbl_estado.pack(side="bottom", fill="x")

    def _enlazar_eventos(self) -> None:
        """Atajos y sincronizacion del editor con los numeros de linea."""
        self.editor.bind("<<Modified>>", self._on_modificado)
        self.numeros.bind("<MouseWheel>", self._rueda_numeros)
        self.root.bind("<Control-s>", lambda _e: self._on_guardar())
        self.root.bind("<Control-S>", lambda _e: self._on_guardar_como())  # Ctrl+Shift+S
        self.root.bind("<F5>", lambda _e: self._on_analizar())

    # --------------------------------------------------- Editor y numeracion

    def _scroll_vertical(self, *args) -> None:
        """Comando de la barra vertical: desplaza editor y numeros a la vez."""
        self.editor.yview(*args)
        self.numeros.yview_moveto(self.editor.yview()[0])

    def _on_yscroll(self, primero: str, ultimo: str) -> None:
        """Mantiene sincronizados la barra y la columna de numeros de linea."""
        self.scroll_y.set(primero, ultimo)
        self.numeros.yview_moveto(primero)

    def _rueda_numeros(self, evento: tk.Event) -> str:
        """Reenvia la rueda del raton sobre los numeros al editor."""
        self.editor.yview_scroll(int(-evento.delta / 120), "units")
        return "break"

    def _refrescar_numeros(self) -> None:
        """Reescribe la columna de numeros si cambio la cantidad de lineas."""
        total = int(self.editor.index("end-1c").split(".")[0])
        if total != self._lineas_numeradas:
            self._lineas_numeradas = total
            self.numeros.configure(state="normal")
            self.numeros.delete("1.0", "end")
            self.numeros.insert("1.0", "\n".join(str(i) for i in range(1, total + 1)), "derecha")
            self.numeros.configure(state="disabled")
        self.numeros.yview_moveto(self.editor.yview()[0])

    def _on_modificado(self, _evento=None) -> None:
        """Reacciona a cambios del editor (<<Modified>>)."""
        if not self.editor.edit_modified():
            return
        self.editor.edit_modified(False)
        self._refrescar_numeros()
        if not self._programatico:
            self.editor.tag_remove("error_pos", "1.0", "end")
            self._actualizar_etiqueta_ruta()

    def _texto_editor(self) -> str:
        """Contenido actual del editor (sin el salto de linea final de Tk)."""
        return self.editor.get("1.0", "end-1c")

    def _hay_cambios(self) -> bool:
        """True si el editor difiere de lo cargado/guardado por ultima vez."""
        return self._texto_editor() != self._texto_base

    def _poner_texto(self, texto: str) -> None:
        """Reemplaza el contenido del editor sin marcarlo como modificado."""
        self._programatico = True
        try:
            self.editor.delete("1.0", "end")
            self.editor.insert("1.0", texto)
            self.editor.tag_remove("error_pos", "1.0", "end")
            self.editor.edit_reset()
            self.editor.edit_modified(False)
            self._refrescar_numeros()
        finally:
            self._programatico = False
        self._texto_base = texto

    def _actualizar_etiqueta_ruta(self) -> None:
        """Muestra la ruta del archivo actual (y si tiene cambios)."""
        nombre = str(self.ruta) if self.ruta else "(sin archivo)"
        sufijo = "  [modificado]" if self._hay_cambios() else ""
        self.var_ruta.set(f"Archivo: {nombre}{sufijo}")

    # ------------------------------------------------------- Barra de estado

    def _set_estado(self, texto: str, nivel: str) -> None:
        """Pone ``texto`` en la barra de estado con el color de ``nivel``."""
        fondo, frente = {"ok": COLOR_OK, "error": COLOR_ERROR}.get(nivel, COLOR_INFO)
        self.var_estado.set(texto)
        self.lbl_estado.configure(background=fondo, foreground=frente)

    # ---------------------------------------------------- Lectura y escritura

    def abrir_archivo(self, ruta: str) -> bool:
        """Carga ``ruta`` (.calc, utf-8-sig) en el editor y limpia resultados.

        No usa dialogos: si la ruta es invalida devuelve ``False``, deja el
        mensaje en la barra de estado y en ``ultimo_error_uso`` (el manejador
        del boton es quien lo muestra en un cuadro de dialogo).
        """
        self.ultimo_error_uso = None
        ruta_str = str(ruta)
        if Path(ruta_str).suffix != ".calc":
            return self._fallo_uso("Error: el archivo debe tener extensión .calc.")
        try:
            with open(ruta_str, "r", encoding="utf-8-sig") as f:
                texto = f.read()
        except (OSError, UnicodeDecodeError):
            return self._fallo_uso(f"Error: no se pudo leer el archivo '{ruta_str}'.")

        self.ruta = Path(ruta_str)
        self._poner_texto(texto)
        self._limpiar_resultados()
        self._actualizar_etiqueta_ruta()
        self._set_estado(f"Archivo abierto: {self.ruta.name}. Presione Analizar.", "info")
        return True

    def _fallo_uso(self, mensaje: str) -> bool:
        """Registra un error de uso (§6.3.6) en la barra de estado."""
        self.ultimo_error_uso = mensaje
        self._set_estado(mensaje, "error")
        return False

    def _escribir(self, ruta: Path) -> bool:
        """Escribe el editor en ``ruta`` (UTF-8, saltos de linea LF)."""
        texto = self._texto_editor()
        try:
            with open(ruta, "w", encoding="utf-8", newline="\n") as f:
                f.write(texto)
        except OSError:
            return self._fallo_uso(f"Error: no se pudo guardar el archivo '{ruta}'.")
        self.ruta = ruta
        self._texto_base = texto
        self._actualizar_etiqueta_ruta()
        self._set_estado(f"Archivo guardado: {ruta.name}.", "info")
        return True

    @staticmethod
    def _es_caso_de_prueba(ruta: Path) -> bool:
        """True si ``ruta`` esta dentro de ``tests/`` (tiene o puede tener .expected)."""
        return CARPETA_TESTS.resolve() in ruta.resolve().parents

    def guardar(self) -> bool:
        """Guarda en el archivo actual; sin archivo pide ``Guardar como``.

        Si el archivo es un caso de prueba de ``tests/`` y el editor tiene
        cambios, advierte antes de sobrescribirlo (ver
        ``_confirmar_sobrescribir_prueba``).
        """
        if self.ruta is None:
            return self.guardar_como()
        if self._hay_cambios() and self._es_caso_de_prueba(self.ruta):
            decision = self._confirmar_sobrescribir_prueba()
            if decision == "cancelar":
                self._set_estado("No se guardó: el caso de prueba quedó sin cambios.", "info")
                return False
            if decision == "guardar_como":
                return self.guardar_como()
            if not self._escribir(self.ruta):
                return False
            esperado = self.ruta.with_suffix(".expected")
            self._set_estado(
                f"Caso de prueba sobrescrito: actualice '{esperado.name}' o las "
                "pruebas automáticas fallarán.", "info")
            return True
        return self._escribir(self.ruta)

    def _confirmar_sobrescribir_prueba(self) -> str:
        """Advierte que se va a sobrescribir un caso de prueba.

        Devuelve ``"guardar_como"`` (Sí, opción por defecto), ``"sobrescribir"``
        (No) o ``"cancelar"`` (Cancelar).
        """
        carpeta = self.ruta.parent.relative_to(RAIZ).as_posix() if RAIZ in self.ruta.parents \
            else str(self.ruta.parent)
        calc = f"{carpeta}/{self.ruta.name}"
        esperado = f"{carpeta}/{self.ruta.with_suffix('.expected').name}"
        respuesta = messagebox.askyesnocancel(
            "Archivo de prueba",
            f"'{self.ruta.name}' es un caso de prueba de la carpeta {carpeta}.\n\n"
            "Las pruebas automáticas comparan su salida con el archivo "
            f"'{Path(esperado).name}'. Si lo sobrescribe, esas pruebas van a "
            "fallar hasta que se actualice el .expected con:\n\n"
            f"python src/main.py {calc} > {esperado}\n\n"
            "Para probar cambios sin tocar el caso de prueba, use «Guardar como…».\n\n"
            "Sí: guardar en un archivo nuevo (Guardar como…).\n"
            "No: sobrescribir el caso de prueba igualmente.\n"
            "Cancelar: no guardar.",
            icon=messagebox.WARNING, default=messagebox.YES, parent=self.root,
        )
        if respuesta is None:
            return "cancelar"
        return "guardar_como" if respuesta else "sobrescribir"

    def guardar_como(self) -> bool:
        """Pide una ruta .calc con el dialogo estandar y guarda. False si se cancela.

        Si el archivo actual es un caso de prueba (dentro de ``tests/``), el
        dialogo se abre en la raiz del proyecto para no sobrescribir por
        accidente un ``.calc`` que tiene su ``.expected``.
        """
        if self.ruta is None or self._es_caso_de_prueba(self.ruta):
            carpeta = RAIZ
        else:
            carpeta = self.ruta.parent
        elegida = filedialog.asksaveasfilename(
            parent=self.root, title="Guardar como", defaultextension=".calc",
            filetypes=[("Programa Mini-Calc", "*.calc")],
            initialdir=str(carpeta),
        )
        if not elegida:
            return False
        if Path(elegida).suffix != ".calc":
            return self._fallo_uso("Error: el archivo debe tener extensión .calc.")
        return self._escribir(Path(elegida))

    # ------------------------------------------------------------- Analisis

    def analizar(self) -> ResultadoAnalisis | None:
        """Analiza el contenido del archivo ``.calc`` leido del disco.

        Con un archivo abierto y el editor sin cambios no usa dialogos. Si hay
        cambios sin guardar pregunta (Si: guarda y analiza; No: analiza la
        version en disco; Cancelar: aborta). Un texto nuevo sin archivo pide
        ``Guardar como``. Devuelve ``None`` si no se analizo.
        """
        self.ultimo_error_uso = None
        if self.ruta is None:
            if not self._texto_editor().strip():
                self._set_estado(
                    "No hay programa para analizar: abra un archivo .calc o escriba uno.", "info"
                )
                return None
            if not self.guardar_como():
                return None
        elif self._hay_cambios():
            respuesta = messagebox.askyesnocancel(
                "Cambios sin guardar",
                f"'{self.ruta.name}' tiene cambios sin guardar.\n\n"
                "¿Desea guardarlos antes de analizar?\n"
                "Sí: guarda y analiza.  No: analiza la versión guardada en disco.",
                parent=self.root,
            )
            if respuesta is None:
                return None
            if respuesta and not self.guardar():
                return None

        try:
            with open(self.ruta, "r", encoding="utf-8-sig") as f:
                fuente = f.read()
        except (OSError, UnicodeDecodeError):
            self._fallo_uso(f"Error: no se pudo leer el archivo '{self.ruta}'.")
            return None

        resultado = analizar_fuente(fuente)
        self.resultado = resultado
        # El resaltado solo es fiable si el editor coincide con lo analizado.
        self._mostrar_resultado(resultado, resaltar=(fuente == self._texto_editor()))
        return resultado

    def _limpiar_resultados(self) -> None:
        """Vacia la tabla de tokens, la salida y el resaltado del error."""
        self.resultado = None
        self.tabla.delete(*self.tabla.get_children())
        self._escribir_salida("")
        self.editor.tag_remove("error_pos", "1.0", "end")

    def _escribir_salida(self, texto: str) -> None:
        """Reemplaza el texto (solo lectura) de la pestana Salida."""
        self.salida.configure(state="normal")
        self.salida.delete("1.0", "end")
        self.salida.insert("1.0", texto)
        self.salida.configure(state="disabled")

    def _mostrar_resultado(self, resultado: ResultadoAnalisis, resaltar: bool) -> None:
        """Vuelca el resultado en la tabla, la salida, el estado y el editor."""
        self._limpiar_resultados()
        self.resultado = resultado
        for t in resultado.tokens:
            self.tabla.insert("", "end", values=(t.type.name, t.lexeme, t.line, t.column))
        self._escribir_salida("\n".join(resultado.lineas) + "\n")

        if resultado.error is None:
            n = len(resultado.tokens)
            self._set_estado(f"Análisis exitoso: {n} tokens, sin errores.", "ok")
            self.pestanas.select(self.tab_tokens)
            return

        etiqueta = "Error léxico" if resultado.fase == "lexica" else "Error sintáctico"
        self._set_estado(f"{etiqueta} — {resultado.error}", "error")
        self.pestanas.select(self.tab_salida)
        if resaltar:
            self._resaltar_error(resultado.error.line, resultado.error.column)

    def _resaltar_error(self, linea: int, columna: int) -> None:
        """Resalta en rojo el caracter (linea, columna) y mueve el cursor ahi.

        Si la posicion cae en/tras el final del texto (error en ``EOF``) se
        resalta el ultimo caracter del texto.
        """
        self.editor.tag_remove("error_pos", "1.0", "end")
        if not self._texto_editor():
            return
        inicio = f"{linea}.{columna - 1}"
        if self.editor.compare(inicio, ">=", "end-1c"):
            inicio = "end-2c"
        self.editor.tag_add("error_pos", inicio, f"{inicio}+1c")
        self.editor.mark_set("insert", inicio)
        self.editor.see(inicio)

    # ------------------------------------------- Manejadores de botones (dialogos)

    def _confirmar_descartar(self) -> bool:
        """Antes de reemplazar el editor: ofrece guardar los cambios pendientes."""
        if not self._hay_cambios():
            return True
        respuesta = messagebox.askyesnocancel(
            "Cambios sin guardar",
            "Hay cambios sin guardar en el editor.\n\n¿Desea guardarlos antes de continuar?",
            parent=self.root,
        )
        if respuesta is None:
            return False
        if respuesta:
            return self.guardar()
        return True

    def _abrir_con_dialogo_de_error(self, ruta: str) -> None:
        """Abre ``ruta``; si falla, muestra el mensaje en un cuadro de error."""
        if not self.abrir_archivo(ruta):
            messagebox.showerror("Mini-Calc", self.ultimo_error_uso or "Error.", parent=self.root)

    def _on_abrir(self) -> None:
        """Boton ``Abrir .calc…``."""
        if not self._confirmar_descartar():
            return
        ruta = filedialog.askopenfilename(
            parent=self.root, title="Abrir programa Mini-Calc",
            filetypes=[("Programa Mini-Calc", "*.calc"), ("Todos los archivos", "*.*")],
            initialdir=str(self.ruta.parent if self.ruta else RAIZ / "tests"),
        )
        if ruta:
            self._abrir_con_dialogo_de_error(ruta)

    def _on_guardar(self) -> None:
        """Boton ``Guardar``."""
        self.ultimo_error_uso = None
        if not self.guardar() and self.ultimo_error_uso:
            messagebox.showerror("Mini-Calc", self.ultimo_error_uso, parent=self.root)

    def _on_guardar_como(self) -> None:
        """Boton ``Guardar como…``: guarda el editor en un archivo nuevo."""
        self.ultimo_error_uso = None
        if not self.guardar_como() and self.ultimo_error_uso:
            messagebox.showerror("Mini-Calc", self.ultimo_error_uso, parent=self.root)

    def _on_analizar(self) -> None:
        """Boton ``Analizar``."""
        self.analizar()
        if self.ultimo_error_uso:
            messagebox.showerror("Mini-Calc", self.ultimo_error_uso, parent=self.root)

    def _on_ejemplo_valido(self) -> None:
        """Boton ``Ejemplo válido``."""
        if self._confirmar_descartar():
            self._abrir_con_dialogo_de_error(str(RUTA_EJEMPLO_VALIDO))

    def _on_ejemplo_error(self) -> None:
        """Boton ``Ejemplo con error``."""
        if self._confirmar_descartar():
            self._abrir_con_dialogo_de_error(str(RUTA_EJEMPLO_ERROR))


def main() -> None:
    """Crea la ventana; un argumento opcional abre ese archivo al iniciar."""
    root = tk.Tk()
    app = MiniCalcApp(root)
    if len(sys.argv) > 2:
        print("Uso: python src/gui.py [archivo.calc]", file=sys.stderr)
        root.destroy()
        return
    if len(sys.argv) == 2:
        app._abrir_con_dialogo_de_error(sys.argv[1])
    root.mainloop()


if __name__ == "__main__":
    main()
