"""CSV de entrega (codigo_cliente, fecha_corte, probabilidad):
  1. predicciones_solo_pagos.csv  respaldo: LightGBM con las 7 variables aprobadas
  2. predicciones_contrato.csv    Entregable 1, modelo mejorado (solo datos hasta el 1 nov); usa Pagos+GPS si la cobertura GPS del corte
                                  de predicción >= umbral de reglas.json, si no EnsamblePagos
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from nucleo import rutas
from nucleo.gps import VARIABLES_GPS_PARSIMONIOSAS
from nucleo.modelos import EnsamblePagos, EnsamblePagosGPS, gradient_boosting
from nucleo.tabla import VARIABLES as VARIABLES_BASE
from nucleo.tabla import VARIABLES_AMPLIADAS as VARIABLES_PAGOS_AMPLIADAS


def _validar_y_ordenar(pred: pd.DataFrame, corte_pred: str, plantilla_path: Path | None) -> pd.DataFrame:
    if plantilla_path and plantilla_path.exists():
        pl = pd.read_csv(plantilla_path, encoding="utf-8-sig")[["codigo_cliente"]]
        if set(pred["codigo_cliente"]) != set(pl["codigo_cliente"]):
            raise AssertionError(
                f"Contratos distintos a plantilla: faltan {len(set(pl['codigo_cliente']) - set(pred['codigo_cliente']))}, "
                f"sobran {len(set(pred['codigo_cliente']) - set(pl['codigo_cliente']))}"
            )
        pred = pl.merge(pred, on="codigo_cliente", how="left")
    else:
        pred = pred.sort_values("codigo_cliente").reset_index(drop=True)

    assert pred["fecha_corte"].eq(corte_pred).all(), f"la fecha de corte debe ser {corte_pred}"
    assert pred["codigo_cliente"].is_unique, "hay contratos repetidos"
    assert pred["probabilidad"].between(0, 1).all() and pred["probabilidad"].notna().all(), "probabilidad fuera de [0,1] o nula"
    return pred[["codigo_cliente", "fecha_corte", "probabilidad"]]


def generar_predicciones(
    tabla_pagos_path: Path = rutas.TABLA,
    tabla_gps_path: Path = rutas.TABLA_GPS,
    reglas_path: Path = rutas.REGLAS,
    plantilla_path: Path | None = rutas.PLANTILLA,
    salida_base: Path = rutas.PREDICCIONES,
    salida_final: Path = rutas.PREDICCIONES_FINAL,
) -> dict:
    reglas = rutas.cargar_reglas(reglas_path)
    corte_pred = str(reglas["corte_prediccion"])
    cuotas_req = int(reglas["target"].get("cuotas_esperadas_ventana", 2))
    cobertura_min = float(reglas.get("evaluacion", {}).get("cobertura_gps_minima_modelo_combinado", 0.90))

    tp = pd.read_csv(tabla_pagos_path, encoding="utf-8-sig")
    train_p = tp[tp["y"].notna()].copy()
    foto_p = tp[tp["y"].isna()].copy()
    y_tr = train_p["y"].astype(int)

    # 1. Modelo base (7 variables) -> respaldo compatible
    mod_base = gradient_boosting(min_child=30, reg_lambda=1.0).fit(train_p[VARIABLES_BASE], y_tr)
    foto_base = foto_p[["codigo_cliente", "fecha_corte"]].copy()
    foto_base["probabilidad"] = mod_base.predict_proba(foto_p[VARIABLES_BASE])[:, 1].round(4)
    pred_base = _validar_y_ordenar(foto_base, corte_pred, plantilla_path)
    salida_base.parent.mkdir(parents=True, exist_ok=True)
    pred_base.to_csv(salida_base, index=False, encoding="utf-8")

    # 2. Modelo final mejorado: usa Pagos+GPS si cobertura GPS >= umbral, si no EnsamblePagos uniforme
    usar_gps = False
    if tabla_gps_path.exists():
        tg = pd.read_csv(tabla_gps_path, encoding="utf-8-sig")
        foto_g = tg[tg["y"].isna()].copy()
        cobertura_actual = len(foto_g) / max(len(foto_p), 1)
        if cobertura_actual >= cobertura_min:
            usar_gps = True
            train_g = tg[tg["y"].notna()].copy()
            mod_final = EnsamblePagosGPS(VARIABLES_PAGOS_AMPLIADAS, VARIABLES_GPS_PARSIMONIOSAS).fit(
                train_g, train_g["y"].astype(int)
            )
            # contratos sin GPS: ensamble de solo pagos
            p_gps = pd.Series(mod_final.predict_proba(foto_g)[:, 1], index=foto_g["codigo_cliente"].values)
            p_pag = pd.Series(EnsamblePagos(VARIABLES_PAGOS_AMPLIADAS).fit(train_p, y_tr).predict_proba(foto_p)[:, 1],
                              index=foto_p["codigo_cliente"].values)
            foto_fin = foto_p[["codigo_cliente", "fecha_corte", "cuotas_adelantadas_completas"]].copy()
            probs = p_gps.reindex(foto_fin["codigo_cliente"]).fillna(p_pag).to_numpy()
        else:
            cobertura_actual = len(foto_g) / max(len(foto_p), 1)
    else:
        cobertura_actual = 0.0

    if not usar_gps:
        mod_final = EnsamblePagos(VARIABLES_PAGOS_AMPLIADAS).fit(train_p, y_tr)
        foto_fin = foto_p[["codigo_cliente", "fecha_corte", "cuotas_adelantadas_completas"]].copy()
        probs = mod_final.predict_proba(foto_p)[:, 1]

    # Contratos con todas las cuotas de la ventana ya completadas antes del corte tienen riesgo residual mínimo
    ya_cubierto = foto_fin["cuotas_adelantadas_completas"] >= cuotas_req
    probs = np.where(ya_cubierto, np.minimum(probs, 0.01), probs)
    foto_fin["probabilidad"] = np.clip(probs, 0.0, 1.0).round(4)

    pred_final = _validar_y_ordenar(foto_fin, corte_pred, plantilla_path)
    salida_final.parent.mkdir(parents=True, exist_ok=True)
    pred_final.to_csv(salida_final, index=False, encoding="utf-8")

    modo = "Pagos + GPS (Top 7)" if usar_gps else f"Ensamble Pagos Mejorado (cobertura GPS={cobertura_actual:.1%} < {cobertura_min:.0%})"
    top20_cut = float(pred_final["probabilidad"].quantile(1.0 - float(reglas.get("evaluacion", {}).get("top_pct", 0.20))))
    print(f"✔ Respaldo ({len(pred_base)} contratos) -> {salida_base}")
    print(f"✔ Final    ({len(pred_final)} contratos, {modo}) -> {salida_final}")
    print(f"  entrenado con {len(train_p):,} filas | corte top 20 % >= {top20_cut:.3f} | mediana {pred_final['probabilidad'].median():.3f}")
    return {"modo": modo, "n_contratos": len(pred_final), "top20_corte": top20_cut}
