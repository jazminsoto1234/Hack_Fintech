"""
Convierte cada hoja de un Excel a un CSV separado.

Uso:
    python scripts/excel_a_csv.py                         # usa el Excel por defecto
    python scripts/excel_a_csv.py archivo.xlsx            # otro Excel
    python scripts/excel_a_csv.py archivo.xlsx carpeta/   # otra carpeta de salida

Requisitos: pip install pandas openpyxl
"""

import re
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd

BASE = Path(__file__).resolve().parent.parent  # raíz del proyecto
EXCEL_POR_DEFECTO = BASE / "millennium-cuotas-y-pagos-1nov.xlsx"
SALIDA_POR_DEFECTO = BASE / "data" / "csv"


def nombre_archivo(hoja: str) -> str:
    """'Cuotas y pagos' -> 'cuotas_y_pagos'"""
    limpio = hoja.strip().lower()
    for a, b in zip("áéíóúñü", "aeiounu"):
        limpio = limpio.replace(a, b)
    return re.sub(r"[^a-z0-9]+", "_", limpio).strip("_") or "hoja"


def convertir(excel: Path, salida: Path) -> None:
    salida.mkdir(parents=True, exist_ok=True)

    # sheet_name=None -> lee todas las hojas. Las fórmulas se leen con su valor calculado.
    hojas = pd.read_excel(excel, sheet_name=None, engine="openpyxl")

    for hoja, df in hojas.items():
        # Quitar filas y columnas totalmente vacías (columnas "Unnamed" sobrantes)
        df = df.dropna(how="all").dropna(axis=1, how="all")

        # Hoja sin encabezados reales (p. ej. "Definiciones"): leerla sin encabezado
        if any(str(c).startswith("Unnamed") for c in df.columns):
            df = pd.read_excel(excel, sheet_name=hoja, header=None, engine="openpyxl")
            df = df.dropna(how="all").dropna(axis=1, how="all")
            df.columns = ["clave", "valor"] if df.shape[1] == 2 else [f"col_{i}" for i in range(df.shape[1])]

        # Fechas sin hora: 2026-09-02 00:00:00 -> 2026-09-02
        # (también en columnas que mezclan fechas con texto como "No aplica")
        def solo_fecha(v):
            if isinstance(v, (pd.Timestamp, datetime)) and v == pd.Timestamp(v).normalize():
                return pd.Timestamp(v).date()
            return v

        df = df.apply(lambda s: s.map(solo_fecha))

        destino = salida / f"{nombre_archivo(hoja)}.csv"
        # utf-8-sig: las tildes se ven bien al abrir el CSV en Excel
        df.to_csv(destino, index=False, encoding="utf-8-sig")
        print(f"✔ {hoja!r}: {len(df):,} filas x {df.shape[1]} columnas -> {destino}")


if __name__ == "__main__":
    excel = Path(sys.argv[1]) if len(sys.argv) > 1 else EXCEL_POR_DEFECTO
    salida = Path(sys.argv[2]) if len(sys.argv) > 2 else SALIDA_POR_DEFECTO

    if not excel.exists():
        sys.exit(f"No encuentro el archivo: {excel}")

    convertir(excel, salida)
