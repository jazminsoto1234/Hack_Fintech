"""Paso 2: tabla contrato × corte con las 7 variables y la respuesta y -> data/tabla_pagos.csv."""

import argparse
from pathlib import Path

from nucleo import rutas
from nucleo.cuotas import cargar_cuotas
from nucleo.tabla import armar_tabla

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--entrada", default=str(rutas.CUOTAS))
    p.add_argument("--reglas", default=str(rutas.REGLAS))
    p.add_argument("--salida", default=str(rutas.TABLA))
    a = p.parse_args()

    tabla = armar_tabla(cargar_cuotas(Path(a.entrada)), rutas.cargar_reglas(Path(a.reglas)))
    salida = Path(a.salida)
    salida.parent.mkdir(parents=True, exist_ok=True)
    tabla.to_csv(salida, index=False, encoding="utf-8-sig")

    print(f"✔ {len(tabla):,} filas -> {salida}\n")
    resumen = tabla.groupby("fecha_corte").agg(contratos=("y", "size"), pct_y1=("y", "mean"))
    resumen["pct_y1"] = resumen["pct_y1"].map(lambda v: "—" if v != v else f"{v:.1%}")
    print(resumen.to_string())
