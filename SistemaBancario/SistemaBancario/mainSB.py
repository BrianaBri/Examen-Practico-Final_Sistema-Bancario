"""Punto de entrada: python mainSB.py"""
from __future__ import annotations

import logging
import os
import sys
from pathlib import Path

from databaseSB import GestorBaseDatos
from serviciosSB import ServicioBancario

CARPETA = Path(__file__).resolve().parent


def _activar_nitidez_en_windows() -> None:
    """Evita que Windows escale la ventana y se vea borrosa en pantallas con zoom."""
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:  # si no se puede, la app funciona igual
            pass


def main() -> int:
    logging.basicConfig(
        filename=CARPETA / "banco.log",
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        encoding="utf-8",
    )
    try:
        _activar_nitidez_en_windows()
        import tkinter as tk
        from interfazSB import BancoApp
    except ImportError:
        print(
            "No se encontró Tkinter. En Linux instálalo con: sudo apt install python3-tk\n"
            "En Windows y macOS viene incluido con el instalador oficial de Python."
        )
        return 1

    gestor = GestorBaseDatos(Path(os.environ.get("BANCO_DB", CARPETA / "banco.db")))
    gestor.conectar()
    try:
        ventana = tk.Tk()
        aplicacion = BancoApp(ventana, ServicioBancario(gestor))
        ventana.mainloop()
    finally:
        gestor.cerrar()
    return 0


if __name__ == "__main__":
    sys.exit(main())
