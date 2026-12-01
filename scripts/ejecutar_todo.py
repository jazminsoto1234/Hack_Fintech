"""Corre los pasos 2, 5, 6, 7, 8 y 9 de punta a punta con las reglas de reglas.json.

Si Millennium cambia una regla: editar reglas.json (o pasar --reglas otro.json) y volver a correr esto.
Los pasos 1 (Excel -> CSV), 3 (correlación) y 4 (descarga GPS) se corren aparte.
"""

import argparse
import importlib
from pathlib import Path

from nucleo import rutas
from nucleo.cobranza import generar_bandeja
from nucleo.gps import procesar_gps
from nucleo.modelos import entrenar_y_reportar
from nucleo.predicciones import generar_predicciones

armar_tabla = importlib.import_module("2_armar_tabla")  # el nombre empieza con número
predicciones_cuota = importlib.import_module("9_predicciones_cuota")

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--reglas", default=str(rutas.REGLAS))
    p.add_argument("--entrada", default=str(rutas.CUOTAS))
    p.add_argument("--plantilla", default=str(rutas.PLANTILLA))
    a = p.parse_args()
    reglas = Path(a.reglas)
    plantilla = Path(a.plantilla) if Path(a.plantilla).exists() else None

    print("== [2] Tabla de pagos ==")
    armar_tabla.correr(Path(a.entrada), reglas, rutas.TABLA, Path(a.plantilla))
    print("\n== [5] Variables GPS ==")
    procesar_gps(rutas.TABLA, reglas, rutas.TABLA_GPS)
    print("\n== [6] Modelos (validación por tiempo) ==")
    entrenar_y_reportar(rutas.TABLA, rutas.TABLA_GPS, reglas, rutas.REPORTES / "modelos")
    print("\n== [7] Predicciones ==")
    generar_predicciones(rutas.TABLA, rutas.TABLA_GPS, reglas, plantilla, rutas.PREDICCIONES, rutas.PREDICCIONES_FINAL)
    print("\n== [8] Bandeja de Cobranzas (ERP) ==")
    generar_bandeja(rutas.TABLA, rutas.TABLA_GPS, rutas.PREDICCIONES_FINAL, reglas, rutas.BANDEJA_ERP)
    print("\n== [9] Entregable 2: predicciones por cuota ==")
    predicciones_cuota.correr(reglas, Path(a.entrada))
    print("\n✔ Listo.")
