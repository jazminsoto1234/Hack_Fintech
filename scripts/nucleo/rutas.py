"""Rutas del proyecto y lectura de reglas.json."""

import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
REGLAS = RAIZ / "reglas.json"

EXCEL = RAIZ / "millennium-cuotas-y-pagos-1nov.xlsx"
CSV = RAIZ / "data" / "csv"
CUOTAS = CSV / "cuotas_y_pagos.csv"
TABLA = RAIZ / "data" / "tabla_pagos.csv"
REPORTES = RAIZ / "data" / "reportes"
PREDICCIONES = RAIZ / "predicciones" / "predicciones_solo_pagos.csv"


def cargar_reglas(ruta: Path = REGLAS) -> dict:
    return json.loads(Path(ruta).read_text(encoding="utf-8"))
