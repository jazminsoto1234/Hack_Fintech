"""
Genera el CSV de predicciones para la entrega (modelo de SOLO PAGOS, de respaldo).

- Entrena LightGBM (el mejor en la validación, ver docs/08 sección 8.7) con los 4 cortes
  de septiembre que tienen respuesta.
- Predice la foto del 1 nov (los 492 contratos).
- Formato pedido por Millennium: codigo_cliente, fecha_corte, probabilidad (0 a 1).

Entrada : data/tabla_pagos.csv (armada por armar_tabla_pagos.py)
Salida  : predicciones/predicciones_solo_pagos.csv

Uso:
    python scripts/generar_predicciones.py
"""

from pathlib import Path

import pandas as pd

from entrenar_modelos import VARIABLES, gradient_boosting

BASE = Path(__file__).resolve().parent.parent  # raíz del proyecto
TABLA = BASE / "data" / "tabla_pagos.csv"
SALIDA = BASE / "predicciones" / "predicciones_solo_pagos.csv"
N_CONTRATOS_PLANTILLA = 492


def main() -> None:
    t = pd.read_csv(TABLA, encoding="utf-8-sig")
    train = t[t["y"].notna()]
    foto = t[t["y"].isna()].copy()

    modelo = gradient_boosting().fit(train[VARIABLES], train["y"].astype(int))
    foto["probabilidad"] = modelo.predict_proba(foto[VARIABLES])[:, 1].round(4)

    pred = foto[["codigo_cliente", "fecha_corte", "probabilidad"]].sort_values("codigo_cliente")

    # Controles: una fila por contrato, sin vacíos, probabilidades entre 0 y 1
    assert pred["fecha_corte"].eq("2026-11-01").all(), "la fecha de corte debe ser 2026-11-01"
    assert pred["codigo_cliente"].is_unique, "hay contratos repetidos"
    assert pred["probabilidad"].between(0, 1).all() and pred["probabilidad"].notna().all()
    if len(pred) != N_CONTRATOS_PLANTILLA:
        print(f"⚠ Se esperaban {N_CONTRATOS_PLANTILLA} contratos y hay {len(pred)}: revisar contra la plantilla")

    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    pred.to_csv(SALIDA, index=False, encoding="utf-8")
    top = pred["probabilidad"].quantile(0.80)
    print(f"✔ {len(pred)} contratos -> {SALIDA}")
    print(f"  entrenado con {len(train):,} filas (cortes {', '.join(sorted(train['fecha_corte'].unique()))})")
    print(f"  probabilidad: mín {pred['probabilidad'].min():.3f} · mediana {pred['probabilidad'].median():.3f} · "
          f"máx {pred['probabilidad'].max():.3f} · corte del top 20 % ≥ {top:.3f}")


if __name__ == "__main__":
    main()
