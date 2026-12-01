"""Modelos de solo pagos y métricas (docs/03, sección 3.4)."""

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from nucleo.tabla import VARIABLES

SEMILLA = 42

# (nombre, cortes para entrenar, corte de prueba). El corte del medio queda de hueco.
VALIDACIONES = [
    ("principal", ["2026-09-06", "2026-09-13"], "2026-09-27"),
    ("secundaria", ["2026-09-06"], "2026-09-20"),
]


def regresion_logistica():
    # vacíos -> mediana + columna "estaba vacío" (el vacío informa)
    return make_pipeline(SimpleImputer(strategy="median", add_indicator=True),
                         StandardScaler(), LogisticRegression(max_iter=1000))


def lightgbm():
    # árboles poco profundos: hay pocos datos
    return lgb.LGBMClassifier(n_estimators=200, learning_rate=0.03, num_leaves=7, max_depth=3,
                              min_child_samples=30, reg_lambda=1.0, random_state=SEMILLA, verbose=-1)


def score_regla(test: pd.DataFrame) -> np.ndarray:
    """Paso 0: más atraso actual = más riesgo (empates al azar, semilla fija)."""
    ruido = np.random.default_rng(SEMILLA).random(len(test)) * 1e-6
    return test["atraso_actual"].to_numpy() + ruido


def metricas(y: np.ndarray, score: np.ndarray, top: float = 0.20) -> dict:
    """captura_top20 = % de los atrasados reales que quedan en el 20 % más riesgoso."""
    n_top = int(np.ceil(top * len(y)))
    idx = np.argsort(-score, kind="stable")[:n_top]
    return {
        "captura_top20": y[idx].sum() / y.sum(),
        "precision_top20": y[idx].mean(),
        "auc": roc_auc_score(y, score),
        "pr_auc": average_precision_score(y, score),
    }


def evaluar(t: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Entrena y prueba los 3 modelos en cada validación. Devuelve métricas e importancias."""
    filas, importancias = [], pd.DataFrame()
    for nombre, cortes_train, corte_test in VALIDACIONES:
        train = t[t["fecha_corte"].isin(cortes_train)]
        test = t[t["fecha_corte"] == corte_test]
        Xtr, ytr, Xte, yte = train[VARIABLES], train["y"], test[VARIABLES], test["y"].to_numpy()

        logit = regresion_logistica().fit(Xtr, ytr)
        gbm = lightgbm().fit(Xtr, ytr)
        scores = {
            "0_regla_atraso_actual": score_regla(test),
            "1_regresion_logistica": logit.predict_proba(Xte)[:, 1],
            "2_lightgbm": gbm.predict_proba(Xte)[:, 1],
        }
        for modelo, s in scores.items():
            filas.append({"validacion": nombre, "modelo": modelo, "n_train": len(train), "n_test": len(test),
                          "tasa_atraso_test": yte.mean(), **metricas(yte, s)})

        if nombre == "principal":
            gain = gbm.booster_.feature_importance("gain")
            importancias = pd.DataFrame({"variable": VARIABLES,
                                         "coef_logistica": logit[-1].coef_[0][: len(VARIABLES)],
                                         "importancia_lightgbm": gain / gain.sum()})
    return pd.DataFrame(filas), importancias


def entrenar_final(t: pd.DataFrame):
    """LightGBM con todos los cortes que tienen respuesta."""
    train = t[t["y"].notna()]
    return lightgbm().fit(train[VARIABLES], train["y"].astype(int)), train
