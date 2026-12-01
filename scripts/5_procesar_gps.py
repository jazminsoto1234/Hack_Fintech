"""Paso 5: variables GPS al corte (sin fuga) + tabla de pagos -> data/tabla_pagos_gps.csv.

Si no hay archivos en data/gps_daily/ (paso 4), no hace nada.
"""

import argparse
from pathlib import Path

from nucleo import rutas
from nucleo.gps import procesar_gps

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--tabla-pagos", default=str(rutas.TABLA))
    p.add_argument("--reglas", default=str(rutas.REGLAS))
    p.add_argument("--salida", default=str(rutas.TABLA_GPS))
    a = p.parse_args()
    procesar_gps(Path(a.tabla_pagos), Path(a.reglas), Path(a.salida))
