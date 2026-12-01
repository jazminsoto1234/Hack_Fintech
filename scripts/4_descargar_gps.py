"""Paso 4 (opcional): descarga GPS de la API -> data/gps_daily/ y data/gps_events/.

Necesita MILLENNIUM_API_KEY en .env. Ejemplos:
    python scripts/4_descargar_gps.py --solo-cache
    python scripts/4_descargar_gps.py --n-muestra 64 --max-minutos 9
    python scripts/4_descargar_gps.py --todos --max-minutos 25
"""

import argparse

from nucleo.gps_api import descargar

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--solo-cache", action="store_true", help="solo convierte data/gps_cache/*.json.gz a CSV")
    p.add_argument("--n-muestra", type=int, default=64, help="total de unidades (muestra estratificada)")
    p.add_argument("--todos", action="store_true", help="descargar todas las unidades de tabla_pagos.csv")
    p.add_argument("--workers", type=int, default=6, help="unidades en paralelo")
    p.add_argument("--min-interval", type=float, default=0.75, help="segundos mínimos entre peticiones")
    p.add_argument("--max-minutos", type=float, default=9.0, help="tope de tiempo (0 = sin tope)")
    a = p.parse_args()
    descargar(a.solo_cache, a.n_muestra, a.todos, a.workers, a.min_interval, a.max_minutos)
