"""Excel -> un CSV por hoja."""

import re
from datetime import datetime
from pathlib import Path

import pandas as pd


def nombre_archivo(hoja: str) -> str:
    """'Cuotas y pagos' -> 'cuotas_y_pagos'."""
    limpio = hoja.strip().lower()
    for a, b in zip("áéíóúñü", "aeiounu"):
        limpio = limpio.replace(a, b)
    return re.sub(r"[^a-z0-9]+", "_", limpio).strip("_") or "hoja"


def _solo_fecha(v):
    # 2026-09-02 00:00:00 -> 2026-09-02 (también en columnas que mezclan fechas y texto)
    if isinstance(v, (pd.Timestamp, datetime)) and v == pd.Timestamp(v).normalize():
        return pd.Timestamp(v).date()
    return v


def _leer_hoja(excel: Path, hoja: str, df: pd.DataFrame) -> pd.DataFrame:
    df = df.dropna(how="all").dropna(axis=1, how="all")
    if any(str(c).startswith("Unnamed") for c in df.columns):  # hoja sin encabezados (Definiciones)
        df = pd.read_excel(excel, sheet_name=hoja, header=None, engine="openpyxl")
        df = df.dropna(how="all").dropna(axis=1, how="all")
        df.columns = ["clave", "valor"] if df.shape[1] == 2 else [f"col_{i}" for i in range(df.shape[1])]
    return df.apply(lambda s: s.map(_solo_fecha))


def convertir(excel: Path, salida: Path) -> None:
    salida.mkdir(parents=True, exist_ok=True)
    for hoja, df in pd.read_excel(excel, sheet_name=None, engine="openpyxl").items():
        df = _leer_hoja(excel, hoja, df)
        destino = salida / f"{nombre_archivo(hoja)}.csv"
        df.to_csv(destino, index=False, encoding="utf-8-sig")  # utf-8-sig: tildes bien en Excel
        print(f"✔ {hoja!r}: {len(df):,} filas x {df.shape[1]} columnas -> {destino}")
