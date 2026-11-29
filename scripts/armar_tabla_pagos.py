"""
Arma la tabla de PAGOS (una fila = contrato × fecha de corte) con las 7 variables
aprobadas y la respuesta `y`, tal como está documentado en docs/08_variables_aprobadas.md.

Las reglas del negocio (7 días, 29 días, refinanciadas, ventanas, cortes) se leen de
reglas.json: si Millennium cambia una regla, se cambia ahí, no aquí.

Entrada : data/csv/cuotas_y_pagos.csv  (hoja "Cuotas y pagos" del Excel)
Salida  : data/tabla_pagos.csv
          - cortes de entrenamiento (6, 13, 20, 27 sep) con `y` 0/1
          - corte de predicción (1 nov) con `y` vacío

Uso:
    python scripts/armar_tabla_pagos.py
    python scripts/armar_tabla_pagos.py --reglas otra_regla.json --salida data/otra_tabla.csv
"""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

BASE = Path(__file__).resolve().parent.parent  # raíz del proyecto
ENTRADA = BASE / "data" / "csv" / "cuotas_y_pagos.csv"
SALIDA = BASE / "data" / "tabla_pagos.csv"
REGLAS = BASE / "reglas.json"

COLUMNAS = {
    "Código de cliente": "codigo_cliente",
    "Código de unidad (API)": "codigo_unidad",
    "N° de cuota": "nro_cuota",
    "Fecha esperada de pago": "vence",
    "Fecha del primer pago": "primer_pago",
    "Fecha en que se completó": "completada",
    "Comentario": "comentario",
}
VARIABLES = [
    "atraso_actual",
    "n_cuotas_tarde_14d",
    "prom_dias_tarde_14d",
    "tiene_pago_parcial",
    "dias_desde_ultimo_pago",
    "nro_cuota",
    "tuvo_refinanciada",
]
DIA = pd.Timedelta(days=1)


def cargar_cuotas(ruta: Path) -> pd.DataFrame:
    """Lee el CSV original. Los textos «Sin pagos al 1 nov» / «No completada al 1 nov» quedan vacíos."""
    df = pd.read_csv(ruta, encoding="utf-8-sig", dtype=str)[list(COLUMNAS)].rename(columns=COLUMNAS)
    for c in ["vence", "primer_pago", "completada"]:
        df[c] = pd.to_datetime(df[c], format="%Y-%m-%d", errors="coerce")
    df["nro_cuota"] = pd.to_numeric(df["nro_cuota"])
    df["refinanciada"] = df["comentario"].fillna("").str.strip().eq("Refinanciada")
    return df


def calcular_y(ventana: pd.DataFrame, corte: pd.Timestamp, r: dict) -> pd.Series:
    """1 si alguna cuota de la ventana se completó con 7+ días de atraso, seguía impaga
    al límite (corte + 29) o terminó refinanciada."""
    limite = corte + r["dias_limite_impaga"] * DIA
    atraso = (ventana["completada"] - ventana["vence"]).dt.days
    tarde = ventana["completada"].notna() & (atraso >= r["dias_atraso_minimo"])
    impaga = ventana["completada"].isna() | (ventana["completada"] > limite)
    refi = ventana["refinanciada"] & r["refinanciada_cuenta_como_atraso"]
    return (tarde | impaga | refi).groupby(ventana["codigo_cliente"]).any().astype(int)


def calcular_variables(cu: pd.DataFrame, corte: pd.Timestamp, r: dict) -> pd.DataFrame:
    """Las 7 variables de docs/08, usando solo fechas <= corte."""
    d = cu.copy()
    completada_al_corte = d["completada"].notna() & (d["completada"] <= corte)
    vencida = d["vence"] <= corte
    # Refinanciamiento ya aprobado al corte (se aprueba 5-7 días después del vencimiento)
    refi_conocida = d["refinanciada"] & (d["vence"] <= corte - r["dias_aprobacion_refinanciamiento"] * DIA)
    en_ventana = (d["vence"] >= corte - (r["dias_ventana_historia"] - 1) * DIA) & vencida

    # 1. atraso_actual: días de la cuota vencida, no completada y no reprogramada, más antigua
    d["_atraso"] = np.where(vencida & ~completada_al_corte & ~refi_conocida,
                            (corte - d["vence"]).dt.days, 0)
    # 2. n_cuotas_tarde_14d: no estaba completa al final de su fecha esperada
    d["_tarde"] = en_ventana & ~(d["completada"].notna() & (d["completada"] <= d["vence"]))
    # 3. prom_dias_tarde_14d: solo cuotas completadas al corte
    d["_dias_tarde"] = (d["completada"] - d["vence"]).dt.days.where(en_ventana & completada_al_corte)
    # 4. tiene_pago_parcial: abonó algo pero no estaba completa al corte
    d["_parcial"] = d["primer_pago"].notna() & (d["primer_pago"] <= corte) & ~completada_al_corte
    # 5. dias_desde_ultimo_pago: fecha de pago más reciente visible (primer pago o completada) <= corte
    pagos = pd.concat([d["primer_pago"].where(d["primer_pago"] <= corte),
                       d["completada"].where(completada_al_corte)], axis=1).max(axis=1)
    d["_ultimo_pago"] = pagos
    # 6. nro_cuota: número de la próxima cuota (primera que vence después del corte)
    d["_nro_prox"] = d["nro_cuota"].where(d["vence"] > corte)
    # 7. tuvo_refinanciada
    d["_refi"] = refi_conocida

    g = d.groupby("codigo_cliente")
    out = pd.DataFrame({
        "atraso_actual": g["_atraso"].max(),
        "n_cuotas_tarde_14d": g["_tarde"].sum(),
        "prom_dias_tarde_14d": g["_dias_tarde"].mean(),
        "tiene_pago_parcial": g["_parcial"].any().astype(int),
        "dias_desde_ultimo_pago": (corte - g["_ultimo_pago"].max()).dt.days,
        "nro_cuota": g["_nro_prox"].min(),
        "tuvo_refinanciada": g["_refi"].any().astype(int),
    })
    out["codigo_unidad"] = g["codigo_unidad"].first()
    return out


def foto(cu: pd.DataFrame, corte: pd.Timestamp, reglas: dict, con_y: bool) -> pd.DataFrame:
    rt = reglas["target"]
    fin = corte + rt["dias_ventana_cuotas"] * DIA
    ventana = cu[(cu["vence"] > corte) & (cu["vence"] <= fin)]
    n_cuotas = ventana.groupby("codigo_cliente").size()
    # Regla de Millennium: "sus dos cuotas que vencen" en la ventana -> solo contratos con 2 cuotas
    n_cuotas = n_cuotas[n_cuotas == 2]
    clientes = n_cuotas.index

    t = calcular_variables(cu[cu["codigo_cliente"].isin(clientes)], corte, reglas["variables"])
    t["y"] = calcular_y(ventana, corte, rt) if con_y else np.nan
    t["fecha_corte"] = corte.date()
    t["n_cuotas_ventana"] = n_cuotas
    return t.reset_index()


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--entrada", default=str(ENTRADA))
    p.add_argument("--reglas", default=str(REGLAS))
    p.add_argument("--salida", default=str(SALIDA))
    a = p.parse_args()

    reglas = json.loads(Path(a.reglas).read_text(encoding="utf-8"))
    cu = cargar_cuotas(Path(a.entrada))

    fotos = [foto(cu, pd.Timestamp(c), reglas, con_y=True) for c in reglas["cortes_entrenamiento"]]
    fotos.append(foto(cu, pd.Timestamp(reglas["corte_prediccion"]), reglas, con_y=False))
    tabla = pd.concat(fotos, ignore_index=True)

    columnas = ["codigo_cliente", "codigo_unidad", "fecha_corte", *VARIABLES, "y"]
    salida = Path(a.salida)
    salida.parent.mkdir(parents=True, exist_ok=True)
    tabla[columnas].to_csv(salida, index=False, encoding="utf-8-sig")

    print(f"✔ {len(tabla):,} filas -> {salida}\n")
    print(f"{'corte':<12}{'contratos':>10}{'con 2 cuotas':>14}{'% y=1':>8}")
    for c, t in tabla.groupby("fecha_corte"):
        tasa = f"{t['y'].mean():.1%}" if t["y"].notna().any() else "—"
        print(f"{str(c):<12}{len(t):>10}{(t['n_cuotas_ventana'] == 2).sum():>14}{tasa:>8}")


if __name__ == "__main__":
    main()
