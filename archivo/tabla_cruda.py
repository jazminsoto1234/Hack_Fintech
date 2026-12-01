"""
# ⚠️ ARCHIVADO (29 nov 2026): usa reglas anteriores del reto (cortes semanales / tablas viejas).
# No es parte del flujo actual; ver README.md y docs/08_variables_aprobadas.md.

Tabla con las columnas ORIGINALES de data/csv/cuotas_y_pagos.csv + un target,
para medir qué columnas crudas se relacionan con la mora. No crea variables nuevas.

Una fila = una cuota (igual que el CSV).
Solo se limpian los textos de relleno para que las columnas numéricas sean números:
  «Sin pagos al 1 nov», «No completada al 1 nov», «No aplica»  ->  vacío

Target (definición de mora del reto: 7+ días de atraso):
  y = 1  si «Días de atraso» >= 7, o si la cuota no se completó y venció hace 7+ días
         al 1 nov (fecha esperada <= 25 oct) y no es «Refinanciada».
  y = 0  si se completó con menos de 7 días de atraso, o es «Refinanciada».
  vacío  si venció después del 25 oct y no se completó (aún no se sabe).

Genera dos tablas:
  data/tabla_cruda_misma_cuota.csv     columnas de la cuota  vs  mora de ESA MISMA cuota
  data/tabla_cruda_cuota_siguiente.csv columnas de la cuota  vs  mora de la SIGUIENTE cuota
                                       del mismo cliente (y_siguiente)

Uso:
    python tabla_cruda.py
    python analizar_correlacion.py data/tabla_cruda_cuota_siguiente.csv --target y ...
"""
# ⚠️ ARCHIVADO (29 nov 2026): usa reglas anteriores del reto (cortes semanales / tablas viejas).
# No es parte del flujo actual; ver README.md y docs/08_variables_aprobadas.md.


from pathlib import Path

import numpy as np
import pandas as pd

BASE = Path(__file__).resolve().parent.parent  # raíz del proyecto
ENTRADA = BASE / "data" / "csv" / "cuotas_y_pagos.csv"
SALIDA = BASE / "data"

CLIENTE = "Código de cliente"
CUOTA = "N° de cuota"
VENCE = "Fecha esperada de pago"
NUMERICAS = ["N° de pagos", "Días hasta el primer pago", "Días de atraso (hasta completar)"]
ULTIMO_VENC_CONOCIDO = pd.Timestamp("2026-10-25")  # 1 nov - 7 días


def main() -> None:
    df = pd.read_csv(ENTRADA, encoding="utf-8-sig")

    for c in NUMERICAS:
        df[c] = pd.to_numeric(df[c], errors="coerce")  # «No aplica» -> vacío
    for c in ["Fecha del primer pago", "Fecha en que se completó"]:
        df[c] = df[c].where(~df[c].astype(str).str.contains(" al 1 nov"))  # texto -> vacío

    vence = pd.to_datetime(df[VENCE], errors="coerce")
    atraso = df["Días de atraso (hasta completar)"]
    refi = df["Comentario"].fillna("").str.strip().eq("Refinanciada")
    completada = atraso.notna()

    y = pd.Series(np.nan, index=df.index)
    y[completada] = (atraso[completada] >= 7).astype(float)
    y[~completada & (vence <= ULTIMO_VENC_CONOCIDO)] = 1.0
    y[refi] = 0.0
    df["y"] = y

    df = df.sort_values([CLIENTE, CUOTA]).reset_index(drop=True)
    df.to_csv(SALIDA / "tabla_cruda_misma_cuota.csv", index=False, encoding="utf-8-sig")

    sig = df.copy()
    sig["y"] = sig.groupby(CLIENTE)["y"].shift(-1)  # mora de la cuota siguiente
    sig.to_csv(SALIDA / "tabla_cruda_cuota_siguiente.csv", index=False, encoding="utf-8-sig")

    for nombre, t in [("misma cuota", df), ("cuota siguiente", sig)]:
        con = t["y"].notna()
        print(f"✔ {nombre}: {len(t):,} cuotas, {con.sum():,} con target, "
              f"{t.loc[con, 'y'].mean():.1%} en mora")


if __name__ == "__main__":
    main()
