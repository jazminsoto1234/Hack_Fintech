"""Paso 1: Excel -> data/csv/ (un CSV por hoja)."""

import argparse
from pathlib import Path

from nucleo import rutas
from nucleo.excel import convertir

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("excel", nargs="?", default=str(rutas.EXCEL))
    p.add_argument("salida", nargs="?", default=str(rutas.CSV))
    a = p.parse_args()
    if not Path(a.excel).exists():
        raise SystemExit(f"No encuentro el archivo: {a.excel}")
    convertir(Path(a.excel), Path(a.salida))
