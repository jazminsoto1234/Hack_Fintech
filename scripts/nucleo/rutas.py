"""Rutas del proyecto y lectura de reglas.json."""

import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
REGLAS = RAIZ / "reglas.json"

EXCEL = RAIZ / "millennium-cuotas-y-pagos-1nov.xlsx"
CSV = RAIZ / "data" / "csv"
CUOTAS = CSV / "cuotas_y_pagos.csv"
PLANTILLA = RAIZ / "data" / "plantilla_predicciones.csv"
TABLA = RAIZ / "data" / "tabla_pagos.csv"
TABLA_GPS = RAIZ / "data" / "tabla_pagos_gps.csv"
REPORTES = RAIZ / "data" / "reportes"

# GPS: caché de la API y resúmenes diarios sin coordenadas (Ley 29733)
GPS_CACHE = RAIZ / "data" / "gps_cache"
GPS_DIARIO = RAIZ / "data" / "gps_daily"
GPS_EVENTOS = RAIZ / "data" / "gps_events"
ENV = RAIZ / ".env"

PREDICCIONES = RAIZ / "predicciones" / "predicciones_solo_pagos.csv"
PREDICCIONES_FINAL = RAIZ / "predicciones" / "predicciones_final.csv"
BANDEJA_ERP = RAIZ / "predicciones" / "bandeja_cobranzas_erp.csv"


def cargar_reglas(ruta: Path = REGLAS) -> dict:
    return json.loads(Path(ruta).read_text(encoding="utf-8"))
