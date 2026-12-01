"""
Arma la tabla de PAGOS (una fila = contrato × fecha de corte) leyendo todas las reglas
desde reglas.json.

Incluye las 7 variables base aprobadas (VARIABLES_BASE) más variables adicionales de pagos
sin fuga de futuro (solo fechas <= corte), manteniendo compatibilidad total hacia atrás.

Entrada : data/csv/cuotas_y_pagos.csv
Salida  : data/tabla_pagos.csv

Uso:
    python scripts/armar_tabla_pagos.py
    python scripts/armar_tabla_pagos.py --reglas otra_regla.json --salida data/otra_tabla.csv
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

BASE = Path(__file__).resolve().parent.parent
ENTRADA = BASE / "data" / "csv" / "cuotas_y_pagos.csv"
SALIDA = BASE / "data" / "tabla_pagos.csv"
REGLAS = BASE / "reglas.json"
PLANTILLA_DEFECTO = BASE / "data" / "raw" / "plantilla_predicciones.csv"

COLUMNAS = {
    "Código de cliente": "codigo_cliente",
    "Código de unidad (API)": "codigo_unidad",
    "N° de cuota": "nro_cuota",
    "Fecha esperada de pago": "vence",
    "Fecha del primer pago": "primer_pago",
    "Fecha en que se completó": "completada",
    "Comentario": "comentario",
}

VARIABLES_BASE = [
    "atraso_actual",
    "n_cuotas_tarde_14d",
    "prom_dias_tarde_14d",
    "tiene_pago_parcial",
    "dias_desde_ultimo_pago",
    "nro_cuota",
    "tuvo_refinanciada",
]

VARIABLES_EXTRA = [
    "pago_parcial_vencida",
    "pago_parcial_adelantada",
    "cuotas_adelantadas_completas",
    "n_cuotas_impagas",
    "max_atraso_14d",
    "prom_dias_primer_pago_14d",
    "ratio_cuotas_tarde_hist",
    "prom_dias_tarde_hist",
    "tendencia_atraso_7d",
    "racha_al_dia",
    "racha_tarde",
    "dias_a_prox_cuota",
]

VARIABLES = VARIABLES_BASE + VARIABLES_EXTRA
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
    """1 si alguna cuota de la ventana (no refinanciada) se completó con atraso >= min o seguía impaga
    al límite (corte + dias_limite_impaga), o si es refinanciada y refinanciada_cuenta_como_atraso=True."""
    limite = corte + r["dias_limite_impaga"] * DIA
    atraso = (ventana["completada"] - ventana["vence"]).dt.days
    no_refi = ~ventana["refinanciada"]
    tarde = no_refi & ventana["completada"].notna() & (atraso >= r["dias_atraso_minimo"])
    impaga = no_refi & (ventana["completada"].isna() | (ventana["completada"] > limite))
    refi = ventana["refinanciada"] & bool(r["refinanciada_cuenta_como_atraso"])
    return (tarde | impaga | refi).groupby(ventana["codigo_cliente"]).any().astype(int)


def _rachas_al_corte(
    d: pd.DataFrame,
    completada_al_corte: pd.Series,
    refi_conocida: pd.Series,
    corte: pd.Timestamp,
) -> tuple[pd.Series, pd.Series]:
    """Calcula racha_al_dia y racha_tarde sobre cuotas vencidas al corte (de la más reciente hacia atrás)."""
    v = d.loc[d["vence"] <= corte, ["codigo_cliente", "vence"]].copy()
    if v.empty:
        idx = pd.Index(d["codigo_cliente"].unique(), name="codigo_cliente")
        return pd.Series(0, index=idx), pd.Series(0, index=idx)

    pagada_a_tiempo = (completada_al_corte & (d["completada"] <= d["vence"]))[v.index] | refi_conocida[v.index]
    v["ok"] = pagada_a_tiempo.astype(bool)
    v = v.sort_values(["codigo_cliente", "vence"], ascending=[True, False])

    v["corta_ok"] = (~v["ok"]).astype(int).groupby(v["codigo_cliente"]).cumsum()
    racha_ok = (v["ok"] & (v["corta_ok"] == 0)).groupby(v["codigo_cliente"]).sum()

    v["corta_tarde"] = v["ok"].astype(int).groupby(v["codigo_cliente"]).cumsum()
    racha_tarde = ((~v["ok"]) & (v["corta_tarde"] == 0)).groupby(v["codigo_cliente"]).sum()
    return racha_ok, racha_tarde


def calcular_variables(cu: pd.DataFrame, corte: pd.Timestamp, r: dict) -> pd.DataFrame:
    """Calcula las 7 variables base y las variables adicionales de pagos usando solo fechas <= corte."""
    d = cu.copy()
    completada_al_corte = d["completada"].notna() & (d["completada"] <= corte)
    primer_pago_al_corte = d["primer_pago"].notna() & (d["primer_pago"] <= corte)
    vencida = d["vence"] <= corte
    futura = d["vence"] > corte
    refi_conocida = d["refinanciada"] & (d["vence"] <= corte - r["dias_aprobacion_refinanciamiento"] * DIA)

    ventana_hist = int(r["dias_ventana_historia"])
    en_ventana = (d["vence"] >= corte - (ventana_hist - 1) * DIA) & vencida
    en_7d_reciente = (d["vence"] >= corte - 6 * DIA) & vencida
    en_7d_previa = (d["vence"] >= corte - 13 * DIA) & (d["vence"] <= corte - 7 * DIA) & vencida

    # Variables base (docs/08)
    d["_atraso"] = np.where(vencida & ~completada_al_corte & ~refi_conocida, (corte - d["vence"]).dt.days, 0)
    d["_tarde"] = en_ventana & ~(d["completada"].notna() & (d["completada"] <= d["vence"]))
    d["_dias_tarde"] = (d["completada"] - d["vence"]).dt.days.where(en_ventana & completada_al_corte)
    d["_parcial"] = primer_pago_al_corte & ~completada_al_corte
    pagos = pd.concat([
        d["primer_pago"].where(primer_pago_al_corte),
        d["completada"].where(completada_al_corte),
    ], axis=1).max(axis=1)
    d["_ultimo_pago"] = pagos
    d["_nro_prox"] = d["nro_cuota"].where(futura)
    d["_refi"] = refi_conocida

    # Variables extra sin fuga
    d["_parcial_vencida"] = vencida & primer_pago_al_corte & ~completada_al_corte
    d["_parcial_adelantada"] = futura & primer_pago_al_corte & ~completada_al_corte
    d["_adelantada_completa"] = futura & completada_al_corte
    d["_impaga"] = vencida & ~completada_al_corte & ~refi_conocida

    atraso_obs_14d = np.where(
        en_ventana & completada_al_corte,
        (d["completada"] - d["vence"]).dt.days,
        np.where(en_ventana & ~completada_al_corte & ~refi_conocida, (corte - d["vence"]).dt.days, np.nan),
    )
    d["_max_atraso_14d"] = atraso_obs_14d
    d["_dias_pp_14d"] = (d["primer_pago"] - d["vence"]).dt.days.where(en_ventana & primer_pago_al_corte)

    atraso_obs_hist = np.where(
        vencida & completada_al_corte,
        (d["completada"] - d["vence"]).dt.days,
        np.where(vencida & ~completada_al_corte & ~refi_conocida, (corte - d["vence"]).dt.days, np.nan),
    )
    d["_atraso_hist"] = atraso_obs_hist
    d["_vencida_no_refi"] = vencida & ~refi_conocida
    d["_tarde_hist"] = vencida & ~refi_conocida & ~(d["completada"].notna() & (d["completada"] <= d["vence"]))
    d["_atraso_7d_rec"] = pd.Series(atraso_obs_hist, index=d.index).where(en_7d_reciente)
    d["_atraso_7d_prev"] = pd.Series(atraso_obs_hist, index=d.index).where(en_7d_previa)
    d["_vence_prox"] = d["vence"].where(futura)

    g = d.groupby("codigo_cliente")
    n_venc_nr = g["_vencida_no_refi"].sum().replace(0, np.nan)
    racha_ok, racha_tarde = _rachas_al_corte(d, completada_al_corte, refi_conocida, corte)

    out = pd.DataFrame({
        "atraso_actual": g["_atraso"].max(),
        "n_cuotas_tarde_14d": g["_tarde"].sum(),
        "prom_dias_tarde_14d": g["_dias_tarde"].mean(),
        "tiene_pago_parcial": g["_parcial"].any().astype(int),
        "dias_desde_ultimo_pago": (corte - g["_ultimo_pago"].max()).dt.days,
        "nro_cuota": g["_nro_prox"].min(),
        "tuvo_refinanciada": g["_refi"].any().astype(int),
        "pago_parcial_vencida": g["_parcial_vencida"].any().astype(int),
        "pago_parcial_adelantada": g["_parcial_adelantada"].any().astype(int),
        "cuotas_adelantadas_completas": g["_adelantada_completa"].sum(),
        "n_cuotas_impagas": g["_impaga"].sum(),
        "max_atraso_14d": g["_max_atraso_14d"].max(),
        "prom_dias_primer_pago_14d": g["_dias_pp_14d"].mean(),
        "ratio_cuotas_tarde_hist": g["_tarde_hist"].sum() / n_venc_nr,
        "prom_dias_tarde_hist": g["_atraso_hist"].mean(),
        "tendencia_atraso_7d": g["_atraso_7d_rec"].mean() - g["_atraso_7d_prev"].mean(),
        "dias_a_prox_cuota": (g["_vence_prox"].min() - corte).dt.days,
    })
    out["racha_al_dia"] = racha_ok.reindex(out.index).fillna(0).astype(int)
    out["racha_tarde"] = racha_tarde.reindex(out.index).fillna(0).astype(int)
    out["codigo_unidad"] = g["codigo_unidad"].first()
    return out


def foto(cu: pd.DataFrame, corte: pd.Timestamp, reglas: dict, con_y: bool) -> pd.DataFrame:
    rt = reglas["target"]
    fin = corte + int(rt["dias_ventana_cuotas"]) * DIA
    cuotas_req = int(rt.get("cuotas_esperadas_ventana", max(1, int(rt["dias_ventana_cuotas"]) // 7)))
    ventana = cu[(cu["vence"] > corte) & (cu["vence"] <= fin)]
    n_cuotas = ventana.groupby("codigo_cliente").size()
    n_cuotas = n_cuotas[n_cuotas == cuotas_req]
    clientes = n_cuotas.index

    t = calcular_variables(cu[cu["codigo_cliente"].isin(clientes)], corte, reglas["variables"])
    t["y"] = calcular_y(ventana[ventana["codigo_cliente"].isin(clientes)], corte, rt) if con_y else np.nan
    t["fecha_corte"] = corte.date()
    t["n_cuotas_ventana"] = n_cuotas
    return t.reset_index()


def generar_tabla_pagos(
    entrada: Path = ENTRADA,
    reglas_path: Path = REGLAS,
    salida: Path = SALIDA,
    plantilla: Path | None = PLANTILLA_DEFECTO,
) -> pd.DataFrame:
    reglas = json.loads(Path(reglas_path).read_text(encoding="utf-8"))
    cu = cargar_cuotas(Path(entrada))

    fotos = [foto(cu, pd.Timestamp(c), reglas, con_y=True) for c in reglas["cortes_entrenamiento"]]
    fotos.append(foto(cu, pd.Timestamp(reglas["corte_prediccion"]), reglas, con_y=False))
    tabla = pd.concat(fotos, ignore_index=True)

    columnas = ["codigo_cliente", "codigo_unidad", "fecha_corte", *VARIABLES, "n_cuotas_ventana", "y"]
    salida_p = Path(salida)
    salida_p.parent.mkdir(parents=True, exist_ok=True)
    tabla[columnas].to_csv(salida_p, index=False, encoding="utf-8-sig")

    if plantilla and Path(plantilla).exists():
        pl = pd.read_csv(plantilla, encoding="utf-8-sig")
        pred_ids = set(tabla.loc[tabla["y"].isna(), "codigo_cliente"])
        pl_ids = set(pl["codigo_cliente"])
        if pred_ids != pl_ids:
            print(f"⚠ Diferencia con plantilla: faltan {len(pl_ids - pred_ids)}, sobran {len(pred_ids - pl_ids)}")
        else:
            print(f"✔ Coincidencia exacta con plantilla ({len(pl_ids)} contratos)")

    print(f"✔ {len(tabla):,} filas -> {salida_p}\n")
    print(f"{'corte':<12}{'contratos':>10}{'en ventana':>12}{'% y=1':>8}")
    for c, t in tabla.groupby("fecha_corte"):
        tasa = f"{t['y'].mean():.1%}" if t["y"].notna().any() else "—"
        print(f"{str(c):<12}{len(t):>10}{len(t):>12}{tasa:>8}")
    return tabla


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--entrada", default=str(ENTRADA))
    p.add_argument("--reglas", default=str(REGLAS))
    p.add_argument("--salida", default=str(SALIDA))
    p.add_argument("--plantilla", default=str(PLANTILLA_DEFECTO))
    a = p.parse_args()
    generar_tabla_pagos(Path(a.entrada), Path(a.reglas), Path(a.salida), Path(a.plantilla) if a.plantilla else None)


if __name__ == "__main__":
    main()
