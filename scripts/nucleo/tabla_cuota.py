"""Entregable 2: tabla cuota × corte (cambio de regla del 30 nov).

Una fila por cada una de las 2 cuotas que vencen en (corte, corte + 14], solo para contratos
que NO estaban en mora al corte. Variables = las 19 de pagos del contrato al corte + 2 de la cuota.
"""

import numpy as np
import pandas as pd

from nucleo.tabla import DIA, VARIABLES_AMPLIADAS, calcular_variables

VARIABLES_CUOTA = ["orden_cuota_ventana", "dias_hasta_vencimiento"]
VARIABLES = VARIABLES_AMPLIADAS + VARIABLES_CUOTA
COLUMNAS = ["codigo_cliente", "codigo_unidad", "fecha_corte", "n_cuota", "fecha_esperada", *VARIABLES, "y"]


def en_mora(cu: pd.DataFrame, corte: pd.Timestamp, rc: dict) -> set:
    """Contratos con alguna cuota vencida hasta corte - 7 días sin completar al corte
    (incluidas las refinanciadas). Al 1 nov: vencidas hasta el 25 oct."""
    vieja = cu["vence"] <= corte - rc["dias_mora_al_corte"] * DIA
    sin_completar = ~(cu["completada"].notna() & (cu["completada"] <= corte))
    if rc["refinanciada_en_mora"]:
        sin_completar |= cu["refinanciada"]
    return set(cu.loc[vieja & sin_completar, "codigo_cliente"])


def y_cuota(ventana: pd.DataFrame, corte: pd.Timestamp, rt: dict, rc: dict) -> pd.Series:
    """1 si la cuota se pagó con 7+ días de atraso o seguía impaga al corte + 29 (30 nov)."""
    limite = corte + rt["dias_limite_impaga"] * DIA
    atraso = (ventana["completada"] - ventana["vence"]).dt.days
    tarde = ventana["completada"].notna() & (atraso >= rt["dias_atraso_minimo"])
    impaga = ventana["completada"].isna() | (ventana["completada"] > limite)
    refi = ventana["refinanciada"] & bool(rc["refinanciada_cuenta_como_atraso"])
    return (tarde | impaga | refi).astype(int)


def foto_cuotas(cu: pd.DataFrame, corte: pd.Timestamp, reglas: dict, con_y: bool) -> pd.DataFrame:
    rt, rc = reglas["target"], reglas["cuota"]
    ventana = cu[(cu["vence"] > corte) & (cu["vence"] <= corte + rt["dias_ventana_cuotas"] * DIA)]
    n = ventana.groupby("codigo_cliente").size()
    clientes = set(n[n == rt["cuotas_esperadas_ventana"]].index) - en_mora(cu, corte, rc)
    ventana = ventana[ventana["codigo_cliente"].isin(clientes)].sort_values(["codigo_cliente", "vence"])

    contrato = calcular_variables(cu[cu["codigo_cliente"].isin(clientes)], corte, reglas["variables"])
    t = ventana[["codigo_cliente", "nro_cuota", "vence"]].rename(columns={"nro_cuota": "n_cuota",
                                                                          "vence": "fecha_esperada"})
    t["orden_cuota_ventana"] = t.groupby("codigo_cliente").cumcount() + 1
    t["dias_hasta_vencimiento"] = (t["fecha_esperada"] - corte).dt.days
    t["y"] = y_cuota(ventana, corte, rt, rc) if con_y else np.nan
    t = t.merge(contrato, left_on="codigo_cliente", right_index=True, how="left")
    t["fecha_corte"] = corte.strftime("%Y-%m-%d")
    t["fecha_esperada"] = t["fecha_esperada"].dt.strftime("%Y-%m-%d")
    return t


def armar_tabla_cuotas(cu: pd.DataFrame, reglas: dict) -> pd.DataFrame:
    fotos = [foto_cuotas(cu, pd.Timestamp(c), reglas, con_y=True) for c in reglas["cortes_entrenamiento"]]
    fotos.append(foto_cuotas(cu, pd.Timestamp(reglas["corte_prediccion"]), reglas, con_y=False))
    return pd.concat(fotos, ignore_index=True)[COLUMNAS]


def comparar_con_plantilla(tabla: pd.DataFrame, plantilla: pd.DataFrame) -> str:
    pred = set(zip(tabla.loc[tabla["y"].isna(), "codigo_cliente"], tabla.loc[tabla["y"].isna(), "n_cuota"]))
    pl = set(zip(plantilla["codigo_cliente"], plantilla["n_cuota"]))
    if pred == pl:
        return f"✔ Coincidencia exacta con la plantilla de cuotas ({len(pl)} cuotas)"
    return f"⚠ Diferencia con la plantilla de cuotas: faltan {len(pl - pred)}, sobran {len(pred - pl)}"
