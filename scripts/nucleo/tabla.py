"""Tabla contrato × corte: 7 variables de pagos + respuesta y (docs/08)."""

import numpy as np
import pandas as pd

VARIABLES = [
    "atraso_actual",
    "n_cuotas_tarde_14d",
    "prom_dias_tarde_14d",
    "tiene_pago_parcial",
    "dias_desde_ultimo_pago",
    "nro_cuota",
    "tuvo_refinanciada",
]
COLUMNAS = ["codigo_cliente", "codigo_unidad", "fecha_corte", *VARIABLES, "y"]
DIA = pd.Timedelta(days=1)


def calcular_y(ventana: pd.DataFrame, corte: pd.Timestamp, r: dict) -> pd.Series:
    """1 si alguna cuota de la ventana: 7+ días de atraso, impaga a corte+29 o refinanciada."""
    limite = corte + r["dias_limite_impaga"] * DIA
    atraso = (ventana["completada"] - ventana["vence"]).dt.days
    tarde = ventana["completada"].notna() & (atraso >= r["dias_atraso_minimo"])
    impaga = ventana["completada"].isna() | (ventana["completada"] > limite)
    refi = ventana["refinanciada"] & r["refinanciada_cuenta_como_atraso"]
    return (tarde | impaga | refi).groupby(ventana["codigo_cliente"]).any().astype(int)


def calcular_variables(cu: pd.DataFrame, corte: pd.Timestamp, r: dict) -> pd.DataFrame:
    """Solo usa fechas <= corte."""
    d = cu.copy()
    completada = d["completada"].notna() & (d["completada"] <= corte)
    vencida = d["vence"] <= corte
    # el refinanciamiento se aprueba 5-7 días después del vencimiento
    refi = d["refinanciada"] & (d["vence"] <= corte - r["dias_aprobacion_refinanciamiento"] * DIA)
    reciente = vencida & (d["vence"] >= corte - (r["dias_ventana_historia"] - 1) * DIA)

    d["_atraso"] = np.where(vencida & ~completada & ~refi, (corte - d["vence"]).dt.days, 0)
    d["_tarde"] = reciente & ~(d["completada"].notna() & (d["completada"] <= d["vence"]))
    d["_dias_tarde"] = (d["completada"] - d["vence"]).dt.days.where(reciente & completada)
    d["_parcial"] = d["primer_pago"].notna() & (d["primer_pago"] <= corte) & ~completada
    d["_ultimo_pago"] = pd.concat([d["primer_pago"].where(d["primer_pago"] <= corte),
                                   d["completada"].where(completada)], axis=1).max(axis=1)
    d["_nro_prox"] = d["nro_cuota"].where(d["vence"] > corte)
    d["_refi"] = refi

    g = d.groupby("codigo_cliente")
    return pd.DataFrame({
        "atraso_actual": g["_atraso"].max(),
        "n_cuotas_tarde_14d": g["_tarde"].sum(),
        "prom_dias_tarde_14d": g["_dias_tarde"].mean(),
        "tiene_pago_parcial": g["_parcial"].any().astype(int),
        "dias_desde_ultimo_pago": (corte - g["_ultimo_pago"].max()).dt.days,
        "nro_cuota": g["_nro_prox"].min(),
        "tuvo_refinanciada": g["_refi"].any().astype(int),
        "codigo_unidad": g["codigo_unidad"].first(),
    })


def foto(cu: pd.DataFrame, corte: pd.Timestamp, reglas: dict, con_y: bool) -> pd.DataFrame:
    """Una fila por contrato con sus 2 cuotas en (corte, corte + 14]."""
    rt = reglas["target"]
    ventana = cu[(cu["vence"] > corte) & (cu["vence"] <= corte + rt["dias_ventana_cuotas"] * DIA)]
    n_cuotas = ventana.groupby("codigo_cliente").size()
    n_cuotas = n_cuotas[n_cuotas == 2]  # "sus dos cuotas" (regla de Millennium)

    t = calcular_variables(cu[cu["codigo_cliente"].isin(n_cuotas.index)], corte, reglas["variables"])
    t["y"] = calcular_y(ventana, corte, rt) if con_y else np.nan
    t["fecha_corte"] = corte.date()
    return t.reset_index()


def armar_tabla(cu: pd.DataFrame, reglas: dict) -> pd.DataFrame:
    """Cortes de entrenamiento (con y) + corte de predicción (sin y)."""
    fotos = [foto(cu, pd.Timestamp(c), reglas, con_y=True) for c in reglas["cortes_entrenamiento"]]
    fotos.append(foto(cu, pd.Timestamp(reglas["corte_prediccion"]), reglas, con_y=False))
    return pd.concat(fotos, ignore_index=True)[COLUMNAS]
