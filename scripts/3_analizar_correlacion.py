"""Paso 3: correlación de cada variable con y -> data/reportes/correlacion/."""

import argparse
from pathlib import Path

import pandas as pd

from nucleo import rutas
from nucleo.correlacion import Opciones, analizar, datos_demo

if __name__ == "__main__":
    op = Opciones()
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("tabla", nargs="?", default=str(rutas.TABLA))
    p.add_argument("--salida", default=str(rutas.REPORTES / "correlacion"))
    p.add_argument("--excluir", nargs="*", default=[], help="columnas extra que no son variables")
    p.add_argument("--proteger", nargs="*", default=[], help="variables que nunca se eliminan")
    p.add_argument("--agrupar-periodo", choices=["corte", "mes"], default=op.agrupar_periodo)
    p.add_argument("--umbral-corr", type=float, default=op.umbral_corr)
    p.add_argument("--guardar-tabla", action="store_true")
    p.add_argument("--demo", action="store_true", help="probar con datos sintéticos")
    a = p.parse_args()

    op.excluir += a.excluir
    op.proteger = a.proteger
    op.agrupar_periodo = a.agrupar_periodo
    op.umbral_corr = a.umbral_corr
    op.guardar_tabla = a.guardar_tabla

    if a.demo:
        print("🧪 Modo demo: datos sintéticos (no son datos de Millennium).")
        df = datos_demo()
    elif Path(a.tabla).exists():
        df = pd.read_csv(a.tabla, encoding="utf-8-sig")
    else:
        raise SystemExit(f"No encuentro el archivo: {a.tabla}")

    resumen = analizar(df, op, Path(a.salida))
    cols = ["variable", "decision", "iv", "auc_fuerza", "direccion", "corr_spearman", "pct_vacios", "motivo"]
    pd.set_option("display.width", 160)
    print(resumen[cols].to_string(index=False, float_format=lambda v: f"{v:.3f}", max_colwidth=70))
    n = (resumen["decision"] != "ELIMINAR").sum()
    print(f"\n✔ Quedan {n} de {len(resumen)} variables. Reportes en: {a.salida}")
