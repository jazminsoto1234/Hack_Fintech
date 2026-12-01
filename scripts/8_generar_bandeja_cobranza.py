"""Paso 8: bandeja diaria de Cobranzas para el ERP -> predicciones/bandeja_cobranzas_erp.csv."""

import argparse
from pathlib import Path

from nucleo import rutas
from nucleo.cobranza import generar_bandeja

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--tabla-pagos", default=str(rutas.TABLA))
    p.add_argument("--tabla-gps", default=str(rutas.TABLA_GPS))
    p.add_argument("--predicciones", default=str(rutas.PREDICCIONES_FINAL))
    p.add_argument("--reglas", default=str(rutas.REGLAS))
    p.add_argument("--salida", default=str(rutas.BANDEJA_ERP))
    a = p.parse_args()
    generar_bandeja(Path(a.tabla_pagos), Path(a.tabla_gps), Path(a.predicciones), Path(a.reglas), Path(a.salida))
