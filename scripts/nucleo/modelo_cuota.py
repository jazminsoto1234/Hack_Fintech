"""Entregable 2: modelos por cuota, validación por tiempo con Recall@20 % y predicciones_cuota.csv."""

from __future__ import annotations

import numpy as np
import pandas as pd

from nucleo.gps import VARIABLES_GPS_PARSIMONIOSAS as VARIABLES_GPS
from nucleo.modelos import EnsamblePagos, EnsamblePagosGPS, gradient_boosting, metricas, pesos_temporales, regla_atraso, \
    regresion_logistica
from nucleo.tabla import VARIABLES as VARIABLES_BASE
from nucleo.tabla_cuota import VARIABLES, VARIABLES_CUOTA

VARIABLES_7_MAS_CUOTA = VARIABLES_BASE + VARIABLES_CUOTA


def _modelos(con_gps: bool = False) -> dict:
    """nombre -> (crear modelo, variables). Con GPS: las unidades sin GPS quedan con vacíos."""
    m = {
        "1_logistica_7vars": (regresion_logistica, VARIABLES_7_MAS_CUOTA),
        "2_lightgbm_7vars": (lambda: gradient_boosting(min_child=30, reg_lambda=1.0), VARIABLES_7_MAS_CUOTA),
        "3_lightgbm_21vars": (lambda: gradient_boosting(min_child=25, reg_lambda=2.5), VARIABLES),
        "4_ensamble_21vars": (lambda: EnsamblePagos(VARIABLES), VARIABLES),
    }
    if con_gps:
        m["5_ensamble_21vars_mas_gps"] = (lambda: EnsamblePagosGPS(VARIABLES, VARIABLES_GPS), VARIABLES + VARIABLES_GPS)
    return m


def tiene_gps(t: pd.DataFrame) -> bool:
    return all(c in t.columns for c in VARIABLES_GPS) and t[VARIABLES_GPS].notna().any().any()


def _entrenar(nombre: str, crear, feats: list[str], tr: pd.DataFrame):
    m = crear()
    if isinstance(m, (EnsamblePagos, EnsamblePagosGPS)):
        return m.fit(tr, tr["y"])
    if nombre.startswith("1_"):
        return m.fit(tr[feats], tr["y"])
    return m.fit(tr[feats], tr["y"], sample_weight=pesos_temporales(tr["fecha_corte"]))


def _score(m, feats: list[str], df: pd.DataFrame) -> np.ndarray:
    return m.predict_proba(df if isinstance(m, (EnsamblePagos, EnsamblePagosGPS)) else df[feats])[:, 1]


def evaluar(t: pd.DataFrame, validaciones: list[dict], top_pct: float) -> pd.DataFrame:
    """recall_top20 = % de las cuotas atrasadas que caen en el 20 % más riesgoso (métrica oficial)."""
    filas, oof = [], {}
    for v in validaciones:
        tr = t[t["fecha_corte"].isin(v["cortes_train"])]
        te = t[t["fecha_corte"] == v["corte_test"]]
        if tr.empty or te.empty:
            continue
        scores = {"0_regla_atraso_actual": regla_atraso(te)}
        for nombre, (crear, feats) in _modelos(tiene_gps(t)).items():
            scores[nombre] = _score(_entrenar(nombre, crear, feats, tr), feats, te)
        for nombre, s in scores.items():
            filas.append({"validacion": v["nombre"], "modelo": nombre, "n_train": len(tr), "n_test": len(te),
                          "tasa_atraso_test": te["y"].mean(), **metricas(te["y"].to_numpy(), s, top_pct)})
            oof.setdefault(nombre, []).append((te["y"].to_numpy(), s))
    for nombre, partes in oof.items():
        y = np.concatenate([p[0] for p in partes])
        s = np.concatenate([p[1] for p in partes])
        filas.append({"validacion": "POOLED_OOT", "modelo": nombre, "n_train": np.nan, "n_test": len(y),
                      "tasa_atraso_test": y.mean(), **metricas(y, s, top_pct)})
    return pd.DataFrame(filas).rename(columns={"captura_top20": "recall_top20"})


def predecir(t: pd.DataFrame, ganador: str, plantilla: pd.DataFrame) -> pd.DataFrame:
    """Entrena el ganador con todos los cortes con respuesta y predice las cuotas de la plantilla."""
    crear, feats = _modelos(tiene_gps(t))[ganador]
    tr = t[t["y"].notna()].astype({"y": int})
    foto = t[t["y"].isna()].copy()
    foto["probabilidad"] = np.clip(_score(_entrenar(ganador, crear, feats, tr), feats, foto), 0, 1).round(4)

    pl = plantilla.drop(columns=["probabilidad"], errors="ignore")
    pred = pl.merge(foto[["codigo_cliente", "n_cuota", "probabilidad"]], on=["codigo_cliente", "n_cuota"],
                    how="left")
    assert len(pred) == len(pl), "filas duplicadas al unir con la plantilla"
    assert pred["probabilidad"].notna().all(), f"{pred['probabilidad'].isna().sum()} cuotas sin predicción"
    return pred[["codigo_cliente", "n_cuota", "fecha_esperada", "probabilidad"]]
