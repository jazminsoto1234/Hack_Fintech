"""Paso 5: CSV de entrega (codigo_cliente, fecha_corte, probabilidad) -> predicciones/."""

import pandas as pd

from nucleo import rutas
from nucleo.modelos import entrenar_final
from nucleo.tabla import VARIABLES

N_PLANTILLA = 492


def validar(pred: pd.DataFrame, corte: str) -> None:
    assert pred["fecha_corte"].eq(corte).all(), f"la fecha de corte debe ser {corte}"
    assert pred["codigo_cliente"].is_unique, "hay contratos repetidos"
    assert pred["probabilidad"].notna().all() and pred["probabilidad"].between(0, 1).all()
    if len(pred) != N_PLANTILLA:
        print(f"⚠ Se esperaban {N_PLANTILLA} contratos y hay {len(pred)}: revisar contra la plantilla")


if __name__ == "__main__":
    t = pd.read_csv(rutas.TABLA, encoding="utf-8-sig")
    modelo, train = entrenar_final(t)

    foto = t[t["y"].isna()].copy()
    foto["probabilidad"] = modelo.predict_proba(foto[VARIABLES])[:, 1].round(4)
    pred = foto[["codigo_cliente", "fecha_corte", "probabilidad"]].sort_values("codigo_cliente")
    validar(pred, rutas.cargar_reglas()["corte_prediccion"])

    rutas.PREDICCIONES.parent.mkdir(parents=True, exist_ok=True)
    pred.to_csv(rutas.PREDICCIONES, index=False, encoding="utf-8")
    p = pred["probabilidad"]
    print(f"✔ {len(pred)} contratos -> {rutas.PREDICCIONES}")
    print(f"  entrenado con {len(train):,} filas · probabilidad mín {p.min():.3f} · mediana {p.median():.3f}"
          f" · máx {p.max():.3f} · top 20 % ≥ {p.quantile(0.8):.3f}")
