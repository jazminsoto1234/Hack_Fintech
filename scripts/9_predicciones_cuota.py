"""Paso 9 (Entregable 2): tabla por cuota, validación con Recall@20 % y predicciones/predicciones_cuota.csv.

Cambio de regla del 30 nov: una fila por cuota del 2-15 nov; sin contratos en mora al corte.
"""

import argparse
from pathlib import Path

import pandas as pd

from nucleo import rutas
from nucleo.cuotas import cargar_cuotas
from nucleo.gps import gps_para_cuotas
from nucleo.modelo_cuota import evaluar, predecir
from nucleo.tabla_cuota import armar_tabla_cuotas, comparar_con_plantilla


def correr(reglas_path: Path = rutas.REGLAS, entrada: Path = rutas.CUOTAS, plantilla_path: Path = rutas.PLANTILLA_CUOTA,
           salida: Path = rutas.PREDICCIONES_CUOTA) -> pd.DataFrame:
    reglas = rutas.cargar_reglas(reglas_path)
    plantilla = pd.read_csv(plantilla_path, encoding="utf-8-sig")

    t = armar_tabla_cuotas(cargar_cuotas(Path(entrada)), reglas)
    gps = gps_para_cuotas(t, reglas)  # GPS a corte + 7 días (al 1 nov: semana 2-8 nov)
    t = t.merge(gps, on=["codigo_unidad", "fecha_corte"], how="left")
    pred_gps = t.loc[t["y"].isna(), "efic_jornada_14d"].notna().mean() if "efic_jornada_14d" in t else 0.0
    print(f"ℹ GPS: {gps['codigo_unidad'].nunique()} unidades · cuotas a predecir con GPS: {pred_gps:.1%}")
    t.to_csv(rutas.TABLA_CUOTAS, index=False, encoding="utf-8-sig")
    print(f"✔ {len(t):,} cuotas -> {rutas.TABLA_CUOTAS}")
    print(comparar_con_plantilla(t, plantilla))
    resumen = t.groupby("fecha_corte").agg(cuotas=("y", "size"), pct_y1=("y", "mean"))
    resumen["pct_y1"] = resumen["pct_y1"].map(lambda v: "—" if v != v else f"{v:.1%}")
    print("\n" + resumen.to_string())

    ev = reglas["evaluacion"]
    lab = t[t["y"].notna()].astype({"y": int})
    m = evaluar(lab, ev["validaciones"], float(ev["top_pct"]))
    carpeta = rutas.REPORTES / "cuota"
    carpeta.mkdir(parents=True, exist_ok=True)
    m.to_csv(carpeta / "metricas.csv", index=False, encoding="utf-8-sig")

    pooled = m[m["validacion"] == "POOLED_OOT"].sort_values(["recall_top20", "auc"], ascending=False)
    print("\n== Validación por tiempo (POOLED_OOT, 3 cortes) ==")
    print(pooled[["modelo", "recall_top20", "precision_top20", "auc", "pr_auc", "brier"]].round(4)
          .to_string(index=False))
    ganador = next(n for n in pooled["modelo"] if not n.startswith("0_"))

    pred = predecir(t, ganador, plantilla)
    salida = Path(salida)
    salida.parent.mkdir(parents=True, exist_ok=True)
    pred.to_csv(salida, index=False, encoding="utf-8")
    p = pred["probabilidad"]
    print(f"\n✔ {len(pred)} cuotas ({ganador}) -> {salida}")
    print(f"  probabilidad mín {p.min():.3f} · mediana {p.median():.3f} · máx {p.max():.3f}"
          f" · top 20 % ≥ {p.quantile(0.8):.3f}")
    return pred


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--reglas", default=str(rutas.REGLAS))
    p.add_argument("--plantilla", default=str(rutas.PLANTILLA_CUOTA))
    p.add_argument("--salida", default=str(rutas.PREDICCIONES_CUOTA))
    a = p.parse_args()
    pd.set_option("display.width", 200)
    correr(Path(a.reglas), rutas.CUOTAS, Path(a.plantilla), Path(a.salida))
