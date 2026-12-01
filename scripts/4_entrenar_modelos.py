"""Paso 4: entrena y evalúa los modelos de solo pagos -> data/reportes/modelos/."""

import pandas as pd

from nucleo import rutas
from nucleo.modelos import evaluar

if __name__ == "__main__":
    t = pd.read_csv(rutas.TABLA, encoding="utf-8-sig")
    t = t[t["y"].notna()].astype({"y": int})
    metricas, importancias = evaluar(t)

    salida = rutas.REPORTES / "modelos"
    salida.mkdir(parents=True, exist_ok=True)
    metricas.to_csv(salida / "metricas.csv", index=False, encoding="utf-8-sig")
    importancias.to_csv(salida / "importancia_variables.csv", index=False, encoding="utf-8-sig")

    pd.set_option("display.width", 200)
    for nombre, r in metricas.groupby("validacion", sort=False):
        print(f"\n== Validación {nombre}: n_train={r['n_train'].iat[0]}, n_test={r['n_test'].iat[0]}, "
              f"atraso en prueba={r['tasa_atraso_test'].iat[0]:.1%}")
        print(r[["modelo", "captura_top20", "precision_top20", "auc", "pr_auc"]].round(3).to_string(index=False))
    print("\n== Importancia de variables (validación principal)")
    print(importancias.sort_values("importancia_lightgbm", ascending=False).round(3).to_string(index=False))
    print(f"\n✔ Reportes en {salida}")
