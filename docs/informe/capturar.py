"""Abre la GUI real, analiza un ejemplo y captura la ventana con PowerShell."""
import ctypes, subprocess, sys, tkinter as tk
from pathlib import Path

SCR = Path(__file__).resolve().parent
RAIZ = SCR.parents[1]
sys.path.insert(0, str(RAIZ / "src"))
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    pass
import gui

PS = r'''
Add-Type -AssemblyName System.Drawing
Add-Type @"
using System.Runtime.InteropServices;
public class D { [DllImport("user32.dll")] public static extern bool SetProcessDPIAware(); }
"@
[D]::SetProcessDPIAware() | Out-Null
$bmp = New-Object System.Drawing.Bitmap(@W@, @H@)
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.CopyFromScreen(@X@, @Y@, 0, 0, $bmp.Size)
$bmp.Save("@OUT@", [System.Drawing.Imaging.ImageFormat]::Png)
$g.Dispose(); $bmp.Dispose()
'''

def capturar(ejemplo, salida):
    root = tk.Tk()
    app = gui.MiniCalcApp(root)
    root.geometry("+60+40")
    root.attributes("-topmost", True)
    assert app.abrir_archivo(str(ejemplo))
    app.analizar()
    # En la captura se muestra la ruta relativa al proyecto, no la ruta local.
    app.var_ruta.set("Archivo: " + ejemplo.relative_to(RAIZ).as_posix())
    root.update(); root.lift(); root.focus_force()
    for _ in range(10):
        root.update(); root.after(50)
    root.update()
    x, y, w, h = root.winfo_rootx(), root.winfo_rooty(), root.winfo_width(), root.winfo_height()
    print(salida, x, y, w, h)
    script = PS.replace("@X@",str(x)).replace("@Y@",str(y)).replace("@W@",str(w)).replace("@H@",str(h)).replace("@OUT@",str(SCR / salida))
    subprocess.run(["powershell", "-NoProfile", "-Command", script], check=True)
    root.destroy()

capturar(RAIZ / "tests/valid/ejemplo.calc", "gui_valido.png")
capturar(RAIZ / "tests/invalid/falta_punto_y_coma.calc", "gui_error.png")
