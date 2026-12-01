"""Paso 7 (Entregable 1): CSV por contrato (codigo_cliente, fecha_corte, probabilidad) -> predicciones/.

  - predicciones_solo_pagos.csv  respaldo (LightGBM, 7 variables aprobadas)
  - predicciones_contrato.csv    Entregable 1: modelo mejorado, solo datos hasta el 1 nov (Pagos+GPS si hay cobertura GPS suficiente)
"""

import argparse
from pathlib import Path

from nucleo import rutas
from nucleo.predicciones import generar_predicciones

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--tabla-pagos", default=str(rutas.TABLA))
    p.add_argument("--tabla-gps", default=str(rutas.TABLA_GPS))
    p.add_argument("--reglas", default=str(rutas.REGLAS))
    p.add_argument("--plantilla", default=str(rutas.PLANTILLA))
    p.add_argument("--salida-base", default=str(rutas.PREDICCIONES))
    p.add_argument("--salida-final", default=str(rutas.PREDICCIONES_FINAL))
    a = p.parse_args()
    generar_predicciones(Path(a.tabla_pagos), Path(a.tabla_gps), Path(a.reglas),
                         Path(a.plantilla) if a.plantilla else None, Path(a.salida_base), Path(a.salida_final))
