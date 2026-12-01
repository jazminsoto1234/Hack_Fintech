"""Lectura de la hoja "Cuotas y pagos"."""

from pathlib import Path

import pandas as pd

COLUMNAS = {
    "Código de cliente": "codigo_cliente",
    "Código de unidad (API)": "codigo_unidad",
    "N° de cuota": "nro_cuota",
    "Fecha esperada de pago": "vence",
    "Fecha del primer pago": "primer_pago",
    "Fecha en que se completó": "completada",
    "Comentario": "comentario",
}


def cargar_cuotas(ruta: Path) -> pd.DataFrame:
    """Textos como «Sin pagos al 1 nov» quedan como fecha vacía."""
    df = pd.read_csv(ruta, encoding="utf-8-sig", dtype=str)[list(COLUMNAS)].rename(columns=COLUMNAS)
    for c in ["vence", "primer_pago", "completada"]:
        df[c] = pd.to_datetime(df[c], format="%Y-%m-%d", errors="coerce")
    df["nro_cuota"] = pd.to_numeric(df["nro_cuota"])
    df["refinanciada"] = df["comentario"].fillna("").str.strip().eq("Refinanciada")
    return df
