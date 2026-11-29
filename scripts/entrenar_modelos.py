"""
Entrena y evalúa los modelos de SOLO PAGOS (pasos 0, 1 y 2 de docs/03_modelo.md, sección 3.4)
con la tabla de data/tabla_pagos.csv (armada por armar_tabla_pagos.py).

  Paso 0  Regla simple: ordenar por atraso_actual
  Paso 1  Regresión logística
  Paso 2  Gradient Boosting (LightGBM)

Validación por TIEMPO (nunca al azar), dejando un corte de "hueco" entre entrenar y probar:
  principal   entrena 6 y 13 sep  ·  hueco 20 sep  ·  prueba 27 sep
  secundaria  entrena 6 sep       ·  hueco 13 sep  ·  prueba 20 sep

Métricas (en el corte de prueba):
  captura_top20    de los que REALMENTE se atrasaron, % que quedó en el 20 % marcado como más riesgoso
                   (es la métrica con la que califica Millennium)
  precision_top20  del 20 % marcado, % que realmente se atrasó
  auc              qué tan bien ordena en general (0.5 = moneda, 1 = perfecto)
  pr_auc           calidad del orden enfocada en los atrasados

Salida: data/reportes/modelos/metricas.csv e importancia_variables.csv

Uso:
    python scripts/entrenar_modelos.py
"""

from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

BASE = Path(__file__).resolve().parent.parent  # raíz del proyecto
TABLA = BASE / "data" / "tabla_pagos.csv"
SALIDA = BASE / "data" / "reportes" / "modelos"
SEMILLA = 42

VARIABLES = [
    "atraso_actual",
    "n_cuotas_tarde_14d",
    "prom_dias_tarde_14d",
    "tiene_pago_parcial",
    "dias_desde_ultimo_pago",
    "nro_cuota",
    "tuvo_refinanciada",
]
VALIDACIONES = [
    ("principal", ["2026-09-06", "2026-09-13"], "2026-09-27"),
    ("secundaria", ["2026-09-06"], "2026-09-20"),
]


def regla_atraso(train: pd.DataFrame, test: pd.DataFrame) -> np.ndarray:
    """Paso 0: más atraso actual = más riesgo. Empates se rompen al azar (semilla fija)."""
    ruido = np.random.default_rng(SEMILLA).random(len(test)) * 1e-6
    return test["atraso_actual"].to_numpy() + ruido


def regresion_logistica():
    # Vacíos -> mediana + columna "estaba vacío" (el vacío informa, ver doc 08)
    return make_pipeline(SimpleImputer(strategy="median", add_indicator=True),
                         StandardScaler(),
                         LogisticRegression(max_iter=1000))


def gradient_boosting():
    # Árboles poco profundos y regularizados: hay pocos datos (doc 03, 3.4)
    return lgb.LGBMClassifier(n_estimators=200, learning_rate=0.03, num_leaves=7, max_depth=3,
                              min_child_samples=30, reg_lambda=1.0, random_state=SEMILLA, verbose=-1)


def metricas(y: np.ndarray, score: np.ndarray) -> dict:
    n_top = int(np.ceil(0.20 * len(y)))
    top = np.argsort(-score, kind="stable")[:n_top]
    return {
        "captura_top20": y[top].sum() / y.sum(),
        "precision_top20": y[top].mean(),
        "auc": roc_auc_score(y, score),
        "pr_auc": average_precision_score(y, score),
    }


def main() -> None:
    t = pd.read_csv(TABLA, encoding="utf-8-sig")
    t = t[t["y"].notna()].copy()
    t["y"] = t["y"].astype(int)

    filas, importancias = [], []
    for nombre, cortes_train, corte_test in VALIDACIONES:
        train = t[t["fecha_corte"].isin(cortes_train)]
        test = t[t["fecha_corte"] == corte_test]
        Xtr, ytr, Xte, yte = train[VARIABLES], train["y"], test[VARIABLES], test["y"].to_numpy()

        logit = regresion_logistica().fit(Xtr, ytr)
        gbm = gradient_boosting().fit(Xtr, ytr)
        scores = {
            "0_regla_atraso_actual": regla_atraso(train, test),
            "1_regresion_logistica": logit.predict_proba(Xte)[:, 1],
            "2_lightgbm": gbm.predict_proba(Xte)[:, 1],
        }
        for modelo, s in scores.items():
            filas.append({"validacion": nombre, "modelo": modelo, "n_train": len(train), "n_test": len(test),
                          "tasa_atraso_test": yte.mean(), **metricas(yte, s)})

        if nombre == "principal":
            coef = logit[-1].coef_[0][: len(VARIABLES)]
            importancias = pd.DataFrame({
                "variable": VARIABLES,
                "coef_logistica": coef,
                "importancia_lightgbm": gbm.booster_.feature_importance("gain"),
            })
            importancias["importancia_lightgbm"] /= importancias["importancia_lightgbm"].sum()

    res = pd.DataFrame(filas)
    SALIDA.mkdir(parents=True, exist_ok=True)
    res.to_csv(SALIDA / "metricas.csv", index=False, encoding="utf-8-sig")
    importancias.to_csv(SALIDA / "importancia_variables.csv", index=False, encoding="utf-8-sig")

    pd.set_option("display.width", 200)
    for nombre, r in res.groupby("validacion", sort=False):
        print(f"\n== Validación {nombre}: n_train={r['n_train'].iat[0]}, n_test={r['n_test'].iat[0]}, "
              f"tasa de atraso en prueba={r['tasa_atraso_test'].iat[0]:.1%}")
        print(r[["modelo", "captura_top20", "precision_top20", "auc", "pr_auc"]].round(3).to_string(index=False))
    print("\n== Importancia de variables (validación principal)")
    print(importancias.sort_values("importancia_lightgbm", ascending=False).round(3).to_string(index=False))
    print(f"\n✔ Reportes en {SALIDA}")


if __name__ == "__main__":
    main()
