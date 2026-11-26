import sys
import tempfile
import tkinter as tk
import unittest
from unittest import mock
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from gui import MiniCalcApp  # noqa: E402

VALIDO = ROOT / "tests" / "valid" / "ejemplo.calc"
CON_ERROR = ROOT / "tests" / "invalid" / "falta_punto_y_coma.calc"
LEXICO = ROOT / "tests" / "invalid" / "caracter_invalido.calc"


class TestGUI(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError as e:
            self.skipTest("Tk no disponible: " + str(e))
        self.root.withdraw()
        self.app = MiniCalcApp(self.root)

    def tearDown(self):
        root = getattr(self, "root", None)
        if root is not None:
            root.destroy()

    def _salida(self):
        return self.app.salida.get("1.0", "end-1c")

    def test_ejemplo_valido(self):
        self.assertTrue(self.app.abrir_archivo(str(VALIDO)))
        resultado = self.app.analizar()
        self.root.update()
        self.assertEqual(resultado.codigo, 0)
        self.assertEqual(len(self.app.tabla.get_children()), 21)
        esperado = VALIDO.with_suffix(".expected").read_text(encoding="utf-8").replace("\r\n", "\n")
        self.assertEqual(self._salida(), esperado)
        self.assertIn("Análisis exitoso", self.app.var_estado.get())
        self.assertEqual(self.app.lbl_estado.cget("background"), "#2e7d32")

    def test_ejemplo_con_error_sintactico(self):
        self.assertTrue(self.app.abrir_archivo(str(CON_ERROR)))
        resultado = self.app.analizar()
        self.root.update()
        self.assertEqual(resultado.codigo, 1)
        estado = self.app.var_estado.get()
        self.assertIn("Error sintáctico", estado)
        self.assertIn("Línea 2, Columna 1", estado)
        self.assertEqual(self.app.lbl_estado.cget("background"), "#c62828")
        self.assertIn("error_pos", self.app.editor.tag_names("2.0"))
        self.assertNotIn("error_pos", self.app.editor.tag_names("1.0"))
        esperado = CON_ERROR.with_suffix(".expected").read_text(encoding="utf-8").replace("\r\n", "\n")
        self.assertEqual(self._salida(), esperado)
        self.assertEqual(self.app.pestanas.select(), str(self.app.tab_salida))

    def test_error_lexico(self):
        self.assertTrue(self.app.abrir_archivo(str(LEXICO)))
        resultado = self.app.analizar()
        self.assertEqual(resultado.codigo, 1)
        self.assertIn("Error léxico", self.app.var_estado.get())
        self.assertEqual(len(self.app.tabla.get_children()), 0)
        self.assertIn("error_pos", self.app.editor.tag_names("2.6"))

    def test_extension_invalida(self):
        with tempfile.TemporaryDirectory() as tmp:
            ruta = Path(tmp) / "programa.txt"
            ruta.write_text("x = 1;", encoding="utf-8")
            self.assertFalse(self.app.abrir_archivo(str(ruta)))
        self.assertIn("extensión .calc", self.app.var_estado.get())

    def test_archivo_inexistente(self):
        self.assertFalse(self.app.abrir_archivo(str(ROOT / "no_existe.calc")))
        self.assertIn("no se pudo leer", self.app.var_estado.get())

    def test_guardar_como_no_pisa_el_ejemplo(self):
        """Guardar como escribe un archivo nuevo y deja intacto el caso de prueba."""
        self.assertIn("Guardar como…", self.app.botones)
        original = VALIDO.read_bytes()
        self.assertTrue(self.app.abrir_archivo(str(VALIDO)))
        self.app.editor.insert("end", "z = 1;\n")
        with tempfile.TemporaryDirectory() as tmp:
            destino = Path(tmp) / "mi_programa.calc"
            with mock.patch("gui.filedialog.asksaveasfilename",
                            return_value=str(destino)) as dialogo:
                self.assertTrue(self.app.guardar_como())
            # El dialogo se abre en la raiz del proyecto, no dentro de tests/.
            self.assertEqual(Path(dialogo.call_args.kwargs["initialdir"]), ROOT)
            self.assertIn("z = 1;", destino.read_text(encoding="utf-8"))
            self.assertEqual(self.app.ruta, destino)
            resultado = self.app.analizar()
            self.assertEqual(resultado.codigo, 0)
            self.assertEqual(len(self.app.tabla.get_children()), 25)  # 21 + z = 1 ;
        self.assertEqual(VALIDO.read_bytes(), original)

    # --- Guardar sobre un caso de prueba de tests/ -------------------------
    # Se usa una carpeta "tests" temporal (gui.CARPETA_TESTS) para no tocar
    # los casos reales.

    def _caso_temporal(self, tmp):
        carpeta = Path(tmp) / "tests" / "valid"
        carpeta.mkdir(parents=True)
        caso = carpeta / "caso.calc"
        caso.write_text("x = 1;\n", encoding="utf-8")
        self.assertTrue(self.app.abrir_archivo(str(caso)))
        self.app.editor.insert("end", "y = 2;\n")
        return caso

    def test_guardar_caso_de_prueba_si_usa_guardar_como(self):
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch("gui.CARPETA_TESTS", Path(tmp) / "tests"):
            caso = self._caso_temporal(tmp)
            nuevo = Path(tmp) / "nuevo.calc"
            with mock.patch("gui.messagebox.askyesnocancel", return_value=True) as aviso, \
                    mock.patch("gui.filedialog.asksaveasfilename", return_value=str(nuevo)):
                self.assertTrue(self.app.guardar())
            self.assertIn("caso.expected", aviso.call_args.args[1])
            self.assertIn("Guardar como", aviso.call_args.args[1])
            self.assertEqual(caso.read_text(encoding="utf-8"), "x = 1;\n")
            self.assertIn("y = 2;", nuevo.read_text(encoding="utf-8"))
            self.assertEqual(self.app.ruta, nuevo)

    def test_guardar_caso_de_prueba_responder_no_sobrescribe_y_avisa(self):
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch("gui.CARPETA_TESTS", Path(tmp) / "tests"):
            caso = self._caso_temporal(tmp)
            with mock.patch("gui.messagebox.askyesnocancel", return_value=False):
                self.assertTrue(self.app.guardar())
            self.assertIn("y = 2;", caso.read_text(encoding="utf-8"))
            self.assertIn("caso.expected", self.app.var_estado.get())

    def test_guardar_caso_de_prueba_cancelar_no_guarda(self):
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch("gui.CARPETA_TESTS", Path(tmp) / "tests"):
            caso = self._caso_temporal(tmp)
            with mock.patch("gui.messagebox.askyesnocancel", return_value=None):
                self.assertFalse(self.app.guardar())
            self.assertEqual(caso.read_text(encoding="utf-8"), "x = 1;\n")
            self.assertTrue(self.app._hay_cambios())

    def test_guardar_fuera_de_tests_no_advierte(self):
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch("gui.CARPETA_TESTS", Path(tmp) / "tests"):
            propio = Path(tmp) / "propio.calc"
            propio.write_text("x = 1;\n", encoding="utf-8")
            self.assertTrue(self.app.abrir_archivo(str(propio)))
            self.app.editor.insert("end", "y = 2;\n")
            with mock.patch("gui.messagebox.askyesnocancel") as aviso:
                self.assertTrue(self.app.guardar())
            aviso.assert_not_called()
            self.assertIn("y = 2;", propio.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
