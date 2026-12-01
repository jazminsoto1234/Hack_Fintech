"""Paso 6: entrena y evalúa los modelos (validación por tiempo, folds en reglas.json) -> data/reportes/modelos/.

Salidas: metricas.csv, metricas_gps.csv (si hay GPS), importancia_variables.csv, resumen_modelos.json
"""

import argparse
from pathlib import Path

import pandas as pd

from nucleo import rutas
from nucleo.modelos import entrenar_y_reportar

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--tabla-pagos", default=str(rutas.TABLA))
    p.add_argument("--tabla-gps", default=str(rutas.TABLA_GPS))
    p.add_argument("--reglas", default=str(rutas.REGLAS))
    p.add_argument("--salida", default=str(rutas.REPORTES / "modelos"))
    a = p.parse_args()
    pd.set_option("display.width", 200)
    entrenar_y_reportar(Path(a.tabla_pagos), Path(a.tabla_gps), Path(a.reglas), Path(a.salida))
