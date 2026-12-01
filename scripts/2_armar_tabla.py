"""Paso 2: tabla contrato × corte con las variables de pagos y la respuesta y -> data/tabla_pagos.csv."""

import argparse
from pathlib import Path

import pandas as pd

from nucleo import rutas
from nucleo.cuotas import cargar_cuotas
from nucleo.tabla import armar_tabla, comparar_con_plantilla


def correr(entrada: Path = rutas.CUOTAS, reglas: Path = rutas.REGLAS, salida: Path = rutas.TABLA,
           plantilla: Path = rutas.PLANTILLA) -> pd.DataFrame:
    tabla = armar_tabla(cargar_cuotas(Path(entrada)), rutas.cargar_reglas(Path(reglas)))
    salida = Path(salida)
    salida.parent.mkdir(parents=True, exist_ok=True)
    tabla.to_csv(salida, index=False, encoding="utf-8-sig")

    print(f"✔ {len(tabla):,} filas -> {salida}")
    if Path(plantilla).exists():
        print(comparar_con_plantilla(tabla, pd.read_csv(plantilla, encoding="utf-8-sig")))
    resumen = tabla.groupby("fecha_corte").agg(contratos=("y", "size"), pct_y1=("y", "mean"))
    resumen["pct_y1"] = resumen["pct_y1"].map(lambda v: "—" if v != v else f"{v:.1%}")
    print("\n" + resumen.to_string())
    return tabla


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--entrada", default=str(rutas.CUOTAS))
    p.add_argument("--reglas", default=str(rutas.REGLAS))
    p.add_argument("--salida", default=str(rutas.TABLA))
    p.add_argument("--plantilla", default=str(rutas.PLANTILLA))
    a = p.parse_args()
    correr(Path(a.entrada), Path(a.reglas), Path(a.salida), Path(a.plantilla))
