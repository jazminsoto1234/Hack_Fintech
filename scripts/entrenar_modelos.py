"""
Entrena y evalúa los modelos de predicción de atraso leyendo cortes, folds y umbrales
desde reglas.json.

Bloque A (flota completa, solo pagos):
  0_regla_atraso_actual
  1_logistica_7vars_base
  2_lightgbm_7vars_base
  3_lightgbm_pagos_mejorado
  4_histgb_pagos_mejorado
  5_ensamble_pagos_mejorado

Bloque B (subconjunto con telemetría GPS, comparación justa en las mismas unidades):
  1_solo_pagos_mejorado
  2_solo_gps
  3_pagos_mas_gps_top7
  4_ensamble_pagos_gps

Salidas en data/reportes/modelos/:
  metricas.csv, metricas_gps.csv, importancia_variables.csv, resumen_modelos.json

Uso:
    python scripts/entrenar_modelos.py
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from armar_tabla_pagos import VARIABLES as VARIABLES_PAGOS_AMPLIADAS
from armar_tabla_pagos import VARIABLES_BASE
from procesar_gps import VARIABLES_GPS_PARSIMONIOSAS

BASE = Path(__file__).resolve().parent.parent
TABLA_PAGOS = BASE / "data" / "tabla_pagos.csv"
TABLA_GPS = BASE / "data" / "tabla_pagos_gps.csv"
REGLAS = BASE / "reglas.json"
SALIDA = BASE / "data" / "reportes" / "modelos"
SEMILLA = 42

VARIABLES = VARIABLES_BASE


def pesos_temporales(fechas_corte: pd.Series) -> np.ndarray:
    """Da menor peso al primer corte censurado (6 sep) y más peso a cortes recientes."""
    fechas = pd.to_datetime(fechas_corte)
    max_f = fechas.max()
    semanas_atras = (max_f - fechas).dt.days / 7.0
    return np.exp(-0.12 * semanas_atras).to_numpy()


def regla_atraso(test: pd.DataFrame) -> np.ndarray:
    ruido = np.random.default_rng(SEMILLA).random(len(test)) * 1e-6
    return test["atraso_actual"].to_numpy() + ruido


def regresion_logistica():
    return make_pipeline(
        SimpleImputer(strategy="median", add_indicator=True),
        StandardScaler(),
        LogisticRegression(C=0.5, max_iter=1000, random_state=SEMILLA),
    )


def gradient_boosting(min_child: int = 30, reg_lambda: float = 2.0):
    return lgb.LGBMClassifier(
        n_estimators=180,
        learning_rate=0.03,
        num_leaves=7,
        max_depth=3,
        min_child_samples=min_child,
        subsample=0.85,
        subsample_freq=1,
        colsample_bytree=0.85,
        reg_lambda=reg_lambda,
        random_state=SEMILLA,
        verbose=-1,
    )


def hist_gradient_boosting(min_leaf: int = 30):
    return HistGradientBoostingClassifier(
        max_iter=180,
        learning_rate=0.03,
        max_leaf_nodes=7,
        max_depth=3,
        min_samples_leaf=min_leaf,
        l2_regularization=2.0,
        random_state=SEMILLA,
    )


class EnsamblePagos:
    """Ensamble calibrado de Regresión Logística + LightGBM + HistGradientBoosting."""

    def __init__(self, features: list[str], weights: tuple[float, float, float] = (0.20, 0.45, 0.35)) -> None:
        self.features = features
        self.weights = weights
        self.logit = regresion_logistica()
        self.lgbm = gradient_boosting(min_child=25, reg_lambda=2.5)
        self.hgb = hist_gradient_boosting(min_leaf=25)

    def fit(self, df_train: pd.DataFrame, y: pd.Series) -> "EnsamblePagos":
        X = df_train[self.features]
        sw = pesos_temporales(df_train["fecha_corte"])
        self.logit.fit(X, y)
        self.lgbm.fit(X, y, sample_weight=sw)
        self.hgb.fit(X, y, sample_weight=sw)
        return self

    def predict_proba(self, df_x: pd.DataFrame) -> np.ndarray:
        X = df_x[self.features]
        p1 = self.logit.predict_proba(X)[:, 1]
        p2 = self.lgbm.predict_proba(X)[:, 1]
        p3 = self.hgb.predict_proba(X)[:, 1]
        w1, w2, w3 = self.weights
        p = w1 * p1 + w2 * p2 + w3 * p3
        return np.column_stack([1.0 - p, p])


class EnsamblePagosGPS:
    """Ensamble regularizado Pagos + Pagos+GPS (top 7 variables GPS) para estabilidad OOT."""

    def __init__(self, feats_pagos: list[str], feats_gps: list[str], alpha_gps: float = 0.45) -> None:
        self.feats_pagos = feats_pagos
        self.feats_gps = feats_gps
        self.feats_comb = feats_pagos + feats_gps
        self.alpha_gps = alpha_gps
        self.mod_pagos = EnsamblePagos(feats_pagos)
        self.mod_comb = gradient_boosting(min_child=15, reg_lambda=3.0)
        self.logit_comb = regresion_logistica()

    def fit(self, df_train: pd.DataFrame, y: pd.Series) -> "EnsamblePagosGPS":
        sw = pesos_temporales(df_train["fecha_corte"])
        self.mod_pagos.fit(df_train, y)
        self.mod_comb.fit(df_train[self.feats_comb], y, sample_weight=sw)
        self.logit_comb.fit(df_train[self.feats_comb], y)
        return self

    def predict_proba(self, df_x: pd.DataFrame) -> np.ndarray:
        pp = self.mod_pagos.predict_proba(df_x)[:, 1]
        pc = 0.70 * self.mod_comb.predict_proba(df_x[self.feats_comb])[:, 1] + 0.30 * self.logit_comb.predict_proba(df_x[self.feats_comb])[:, 1]
        p = (1.0 - self.alpha_gps) * pp + self.alpha_gps * pc
        return np.column_stack([1.0 - p, p])


def metricas(y: np.ndarray, score: np.ndarray, top_pct: float = 0.20) -> dict:
    if len(y) == 0 or y.sum() == 0 or y.sum() == len(y):
        return {"captura_top20": np.nan, "precision_top20": np.nan, "lift_top20": np.nan,
                "auc": np.nan, "pr_auc": np.nan, "brier": np.nan}
    n_top = max(1, int(np.ceil(top_pct * len(y))))
    top = np.argsort(-score, kind="stable")[:n_top]
    prec = float(y[top].mean())
    base = float(y.mean())
    return {
        "captura_top20": float(y[top].sum() / y.sum()),
        "precision_top20": prec,
        "lift_top20": prec / base if base > 0 else np.nan,
        "auc": float(roc_auc_score(y, score)),
        "pr_auc": float(average_precision_score(y, score)),
        "brier": float(brier_score_loss(y, np.clip(score, 0.0, 1.0))),
    }


def evaluar_bloque_pagos(t: pd.DataFrame, validaciones: list[dict], top_pct: float) -> tuple[pd.DataFrame, pd.DataFrame]:
    filas = []
    oof: dict[str, list[pd.DataFrame]] = {}
    imp_acc = np.zeros(len(VARIABLES_PAGOS_AMPLIADAS))
    shap_acc = np.zeros(len(VARIABLES_PAGOS_AMPLIADAS))
    n_folds_imp = 0

    for v in validaciones:
        nombre, c_tr, c_te = v["nombre"], v["cortes_train"], v["corte_test"]
        tr = t[t["fecha_corte"].isin(c_tr)]
        te = t[t["fecha_corte"] == c_te]
        if tr.empty or te.empty:
            continue
        yte = te["y"].to_numpy()
        sw = pesos_temporales(tr["fecha_corte"])

        logit_b = regresion_logistica().fit(tr[VARIABLES_BASE], tr["y"])
        gbm_b = gradient_boosting(min_child=30, reg_lambda=1.0).fit(tr[VARIABLES_BASE], tr["y"])
        gbm_m = gradient_boosting(min_child=25, reg_lambda=2.5).fit(tr[VARIABLES_PAGOS_AMPLIADAS], tr["y"], sample_weight=sw)
        hgb_m = hist_gradient_boosting(min_leaf=25).fit(tr[VARIABLES_PAGOS_AMPLIADAS], tr["y"], sample_weight=sw)
        ens_m = EnsamblePagos(VARIABLES_PAGOS_AMPLIADAS).fit(tr, tr["y"])

        contribs = gbm_m.predict(te[VARIABLES_PAGOS_AMPLIADAS], pred_contrib=True)[:, :-1]
        shap_acc += np.abs(contribs).mean(axis=0)
        imp_acc += gbm_m.booster_.feature_importance("gain")
        n_folds_imp += 1

        scores = {
            "0_regla_atraso_actual": regla_atraso(te),
            "1_logistica_7vars_base": logit_b.predict_proba(te[VARIABLES_BASE])[:, 1],
            "2_lightgbm_7vars_base": gbm_b.predict_proba(te[VARIABLES_BASE])[:, 1],
            "3_lightgbm_pagos_mejorado": gbm_m.predict_proba(te[VARIABLES_PAGOS_AMPLIADAS])[:, 1],
            "4_histgb_pagos_mejorado": hgb_m.predict_proba(te[VARIABLES_PAGOS_AMPLIADAS])[:, 1],
            "5_ensamble_pagos_mejorado": ens_m.predict_proba(te)[:, 1],
        }

        mask_ad = (te["atraso_actual"] == 0).to_numpy()
        for mod, sc in scores.items():
            mg = metricas(yte, sc, top_pct)
            ma = metricas(yte[mask_ad], sc[mask_ad], top_pct)
            filas.append({
                "validacion": nombre,
                "corte_test": c_te,
                "modelo": mod,
                "n_train": len(tr),
                "n_test": len(te),
                "tasa_atraso_test": float(yte.mean()),
                **mg,
                "al_dia_captura_top20": ma["captura_top20"],
                "al_dia_auc": ma["auc"],
            })
            oof.setdefault(mod, []).append(pd.DataFrame({
                "y": yte, "atraso_actual": te["atraso_actual"].to_numpy(), "score": sc
            }))

    # Resumen Pooled OOT sobre los 3 folds
    for mod, dfs in oof.items():
        cat = pd.concat(dfs, ignore_index=True)
        y_all = cat["y"].to_numpy()
        sc_all = cat["score"].to_numpy()
        mad = (cat["atraso_actual"] == 0).to_numpy()
        mg = metricas(y_all, sc_all, top_pct)
        ma = metricas(y_all[mad], sc_all[mad], top_pct)
        filas.append({
            "validacion": "POOLED_OOT",
            "corte_test": "all_folds",
            "modelo": mod,
            "n_train": int(sum(1 for _ in dfs)),
            "n_test": len(cat),
            "tasa_atraso_test": float(y_all.mean()),
            **mg,
            "al_dia_captura_top20": ma["captura_top20"],
            "al_dia_auc": ma["auc"],
        })

    imp = pd.DataFrame({
        "variable": VARIABLES_PAGOS_AMPLIADAS,
        "shap_mean_abs": shap_acc / max(n_folds_imp, 1),
        "importancia_gain": imp_acc / max(imp_acc.sum(), 1e-9),
    }).sort_values("shap_mean_abs", ascending=False)
    return pd.DataFrame(filas), imp


def evaluar_bloque_gps(tg: pd.DataFrame, validaciones: list[dict], top_pct: float) -> pd.DataFrame:
    filas = []
    oof: dict[str, list[pd.DataFrame]] = {}
    feats_comb = VARIABLES_PAGOS_AMPLIADAS + VARIABLES_GPS_PARSIMONIOSAS

    for v in validaciones:
        nombre, c_tr, c_te = v["nombre"], v["cortes_train"], v["corte_test"]
        tr = tg[tg["fecha_corte"].isin(c_tr)]
        te = tg[tg["fecha_corte"] == c_te]
        if tr.empty or te.empty or tr["y"].nunique() < 2 or te["y"].nunique() < 2:
            continue
        yte = te["y"].to_numpy()
        sw = pesos_temporales(tr["fecha_corte"])

        m_pagos = EnsamblePagos(VARIABLES_PAGOS_AMPLIADAS).fit(tr, tr["y"])
        m_gps = gradient_boosting(min_child=12, reg_lambda=3.0).fit(tr[VARIABLES_GPS_PARSIMONIOSAS], tr["y"], sample_weight=sw)
        m_comb = gradient_boosting(min_child=15, reg_lambda=3.0).fit(tr[feats_comb], tr["y"], sample_weight=sw)
        m_ens = EnsamblePagosGPS(VARIABLES_PAGOS_AMPLIADAS, VARIABLES_GPS_PARSIMONIOSAS).fit(tr, tr["y"])

        scores = {
            "1_solo_pagos_mejorado": m_pagos.predict_proba(te)[:, 1],
            "2_solo_gps_top7": m_gps.predict_proba(te[VARIABLES_GPS_PARSIMONIOSAS])[:, 1],
            "3_pagos_mas_gps_top7": m_comb.predict_proba(te[feats_comb])[:, 1],
            "4_ensamble_pagos_gps": m_ens.predict_proba(te)[:, 1],
        }
        mask_ad = (te["atraso_actual"] == 0).to_numpy()
        for mod, sc in scores.items():
            mg = metricas(yte, sc, top_pct)
            ma = metricas(yte[mask_ad], sc[mask_ad], top_pct)
            filas.append({
                "validacion": nombre,
                "corte_test": c_te,
                "modelo": mod,
                "n_train": len(tr),
                "n_test": len(te),
                **mg,
                "al_dia_captura_top20": ma["captura_top20"],
                "al_dia_auc": ma["auc"],
            })
            oof.setdefault(mod, []).append(pd.DataFrame({
                "y": yte, "atraso_actual": te["atraso_actual"].to_numpy(), "score": sc
            }))

    for mod, dfs in oof.items():
        cat = pd.concat(dfs, ignore_index=True)
        y_all = cat["y"].to_numpy()
        sc_all = cat["score"].to_numpy()
        mad = (cat["atraso_actual"] == 0).to_numpy()
        mg = metricas(y_all, sc_all, top_pct)
        ma = metricas(y_all[mad], sc_all[mad], top_pct)
        filas.append({
            "validacion": "POOLED_OOT",
            "corte_test": "all_folds",
            "modelo": mod,
            "n_train": len(dfs),
            "n_test": len(cat),
            **mg,
            "al_dia_captura_top20": ma["captura_top20"],
            "al_dia_auc": ma["auc"],
        })
    return pd.DataFrame(filas)


def entrenar_y_reportar(
    tabla_pagos_path: Path = TABLA_PAGOS,
    tabla_gps_path: Path = TABLA_GPS,
    reglas_path: Path = REGLAS,
    salida_dir: Path = SALIDA,
) -> dict:
    reglas = json.loads(Path(reglas_path).read_text(encoding="utf-8"))
    top_pct = float(reglas.get("evaluacion", {}).get("top_pct", 0.20))
    validaciones = reglas.get("evaluacion", {}).get("validaciones") or [
        {"nombre": "val_27sep", "cortes_train": ["2026-09-06", "2026-09-13"], "corte_test": "2026-09-27"},
    ]

    tp = pd.read_csv(tabla_pagos_path, encoding="utf-8-sig")
    tp_lab = tp[tp["y"].notna()].copy()
    tp_lab["y"] = tp_lab["y"].astype(int)

    res_pagos, imp = evaluar_bloque_pagos(tp_lab, validaciones, top_pct)
    salida_dir.mkdir(parents=True, exist_ok=True)
    res_pagos.to_csv(salida_dir / "metricas.csv", index=False, encoding="utf-8-sig")
    imp.to_csv(salida_dir / "importancia_variables.csv", index=False, encoding="utf-8-sig")

    pooled_p = res_pagos[res_pagos["validacion"] == "POOLED_OOT"].sort_values(["captura_top20", "auc"], ascending=False)
    ganador_pagos = str(pooled_p["modelo"].iloc[0])

    print("\n== Bloque A: Flota completa (POOLED_OOT sobre los 3 cortes de validación) ==")
    print(pooled_p[["modelo", "captura_top20", "precision_top20", "auc", "pr_auc", "brier", "al_dia_captura_top20", "al_dia_auc"]].round(4).to_string(index=False))

    res_gps = pd.DataFrame()
    if Path(tabla_gps_path).exists():
        tg = pd.read_csv(tabla_gps_path, encoding="utf-8-sig")
        tg_lab = tg[tg["y"].notna()].copy()
        tg_lab["y"] = tg_lab["y"].astype(int)
        if tg_lab["codigo_unidad"].nunique() >= 15:
            res_gps = evaluar_bloque_gps(tg_lab, validaciones, top_pct)
            res_gps.to_csv(salida_dir / "metricas_gps.csv", index=False, encoding="utf-8-sig")
            pooled_g = res_gps[res_gps["validacion"] == "POOLED_OOT"]
            print(f"\n== Bloque B: Subconjunto GPS ({tg_lab['codigo_unidad'].nunique()} unidades, POOLED_OOT) ==")
            print(pooled_g[["modelo", "captura_top20", "precision_top20", "auc", "pr_auc", "al_dia_captura_top20", "al_dia_auc"]].round(4).to_string(index=False))

    summary = {
        "ganador_flota_pagos": ganador_pagos,
        "pooled_pagos": pooled_p.to_dict(orient="records"),
        "pooled_gps": res_gps[res_gps["validacion"] == "POOLED_OOT"].to_dict(orient="records") if not res_gps.empty else [],
        "top_features_pagos": imp.head(10).to_dict(orient="records"),
    }
    (salida_dir / "resumen_modelos.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\n✔ Reportes en {salida_dir} | Modelo ganador flota completa: {ganador_pagos}")
    return summary


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--tabla-pagos", default=str(TABLA_PAGOS))
    p.add_argument("--tabla-gps", default=str(TABLA_GPS))
    p.add_argument("--reglas", default=str(REGLAS))
    p.add_argument("--salida", default=str(SALIDA))
    a = p.parse_args()
    entrenar_y_reportar(Path(a.tabla_pagos), Path(a.tabla_gps), Path(a.reglas), Path(a.salida))


if __name__ == "__main__":
    main()
