"""
Orquestador único del flujo completo de punta a punta leyendo reglas.json.
Permite incorporar cualquier cambio de regla en minutos editando reglas.json
(o pasando --reglas otro_archivo.json).

Pasos:
  1. armar_tabla_pagos.py   -> data/tabla_pagos.csv
  2. procesar_gps.py        -> data/tabla_pagos_gps.csv (si hay archivos en data/gps_daily/)
  3. entrenar_modelos.py    -> data/reportes/modelos/
  4. generar_predicciones.py -> predicciones/predicciones_solo_pagos.csv y predicciones_final.csv
  5. generar_alertas_cobranza.py -> predicciones/bandeja_cobranzas_erp.csv

Uso:
    python scripts/ejecutar_pipeline.py
    python scripts/ejecutar_pipeline.py --reglas reglas.json
"""

from __future__ import annotations

import argparse
from pathlib import Path

from armar_tabla_pagos import ENTRADA as CUOTAS_CSV
from armar_tabla_pagos import PLANTILLA_DEFECTO, REGLAS, SALIDA as TABLA_PAGOS
from armar_tabla_pagos import generar_tabla_pagos
from entrenar_modelos import SALIDA as REPORTES_MODELOS, entrenar_y_reportar
from generar_alertas_cobranza import SALIDA as BANDEJA_ERP, generar_bandeja
from generar_predicciones import SALIDA_BASE, SALIDA_FINAL, generar_predicciones
from procesar_gps import SALIDA as TABLA_GPS, procesar_gps

BASE = Path(__file__).resolve().parent.parent


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--reglas", default=str(REGLAS), help="Ruta al JSON de reglas vigentes")
    p.add_argument("--entrada", default=str(CUOTAS_CSV), help="CSV de cuotas y pagos")
    p.add_argument("--plantilla", default=str(PLANTILLA_DEFECTO), help="Plantilla oficial de contratos")
    args = p.parse_args()

    reglas_path = Path(args.reglas)
    plantilla = Path(args.plantilla) if args.plantilla and Path(args.plantilla).exists() else None

    print("== [1/5] Construyendo tabla de pagos ==")
    generar_tabla_pagos(Path(args.entrada), reglas_path, TABLA_PAGOS, plantilla)

    print("\n== [2/5] Procesando telemetría GPS disponible ==")
    procesar_gps(TABLA_PAGOS, reglas_path, TABLA_GPS)

    print("\n== [3/5] Entrenando y validando modelos (walk-forward) ==")
    entrenar_y_reportar(TABLA_PAGOS, TABLA_GPS, reglas_path, REPORTES_MODELOS)

    print("\n== [4/5] Generando predicciones finales y de respaldo ==")
    generar_predicciones(TABLA_PAGOS, TABLA_GPS, reglas_path, plantilla, SALIDA_BASE, SALIDA_FINAL)

    print("\n== [5/5] Generando bandeja diaria de Cobranzas (ERP) ==")
    generar_bandeja(TABLA_PAGOS, TABLA_GPS, SALIDA_FINAL, reglas_path, BANDEJA_ERP)

    print("\n✔ Pipeline completo ejecutado exitosamente.")


if __name__ == "__main__":
    main()
