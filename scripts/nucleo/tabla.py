"""Tabla contrato × corte: 7 variables aprobadas (docs/08) + variables extra de pagos + respuesta y."""

import numpy as np
import pandas as pd

# Las 7 aprobadas (docs/08, sección 8.2)
VARIABLES = [
    "atraso_actual",
    "n_cuotas_tarde_14d",
    "prom_dias_tarde_14d",
    "tiene_pago_parcial",
    "dias_desde_ultimo_pago",
    "nro_cuota",
    "tuvo_refinanciada",
]
# Agregadas por Eduardo (30 nov); también usan solo fechas <= corte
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
VARIABLES_AMPLIADAS = VARIABLES + VARIABLES_EXTRA
COLUMNAS = ["codigo_cliente", "codigo_unidad", "fecha_corte", *VARIABLES_AMPLIADAS, "n_cuotas_ventana", "y"]
DIA = pd.Timedelta(days=1)


def calcular_y(ventana: pd.DataFrame, corte: pd.Timestamp, r: dict) -> pd.Series:
    """1 si alguna cuota de la ventana: 7+ días de atraso, impaga a corte+29 o refinanciada.
    Las refinanciadas solo cuentan por la regla de refinanciadas, no como tarde/impaga."""
    limite = corte + r["dias_limite_impaga"] * DIA
    atraso = (ventana["completada"] - ventana["vence"]).dt.days
    no_refi = ~ventana["refinanciada"]
    tarde = no_refi & ventana["completada"].notna() & (atraso >= r["dias_atraso_minimo"])
    impaga = no_refi & (ventana["completada"].isna() | (ventana["completada"] > limite))
    refi = ventana["refinanciada"] & bool(r["refinanciada_cuenta_como_atraso"])
    return (tarde | impaga | refi).groupby(ventana["codigo_cliente"]).any().astype(int)


def _rachas(d: pd.DataFrame, completada: pd.Series, refi: pd.Series, corte: pd.Timestamp) -> tuple[pd.Series, pd.Series]:
    """racha_al_dia / racha_tarde: cuotas vencidas seguidas, de la más reciente hacia atrás."""
    v = d.loc[d["vence"] <= corte, ["codigo_cliente", "vence"]].copy()
    if v.empty:
        vacio = pd.Series(0, index=pd.Index(d["codigo_cliente"].unique(), name="codigo_cliente"))
        return vacio, vacio
    v["ok"] = ((completada & (d["completada"] <= d["vence"])) | refi)[v.index].astype(bool)
    v = v.sort_values(["codigo_cliente", "vence"], ascending=[True, False])
    corta_ok = (~v["ok"]).astype(int).groupby(v["codigo_cliente"]).cumsum()
    corta_tarde = v["ok"].astype(int).groupby(v["codigo_cliente"]).cumsum()
    racha_ok = (v["ok"] & (corta_ok == 0)).groupby(v["codigo_cliente"]).sum()
    racha_tarde = (~v["ok"] & (corta_tarde == 0)).groupby(v["codigo_cliente"]).sum()
    return racha_ok, racha_tarde


def calcular_variables(cu: pd.DataFrame, corte: pd.Timestamp, r: dict) -> pd.DataFrame:
    """Solo usa fechas <= corte."""
    d = cu.copy()
    completada = d["completada"].notna() & (d["completada"] <= corte)
    primer_pago = d["primer_pago"].notna() & (d["primer_pago"] <= corte)
    vencida = d["vence"] <= corte
    futura = ~vencida
    # el refinanciamiento se aprueba 5-7 días después del vencimiento
    refi = d["refinanciada"] & (d["vence"] <= corte - r["dias_aprobacion_refinanciamiento"] * DIA)
    reciente = vencida & (d["vence"] >= corte - (r["dias_ventana_historia"] - 1) * DIA)
    ult_7d = vencida & (d["vence"] >= corte - 6 * DIA)
    prev_7d = vencida & (d["vence"] >= corte - 13 * DIA) & (d["vence"] <= corte - 7 * DIA)
    a_tiempo = d["completada"].notna() & (d["completada"] <= d["vence"])
    impaga = vencida & ~completada & ~refi

    # 7 aprobadas
    d["_atraso"] = np.where(impaga, (corte - d["vence"]).dt.days, 0)
    d["_tarde"] = reciente & ~a_tiempo
    d["_dias_tarde"] = (d["completada"] - d["vence"]).dt.days.where(reciente & completada)
    d["_parcial"] = primer_pago & ~completada
    d["_ultimo_pago"] = pd.concat([d["primer_pago"].where(primer_pago),
                                   d["completada"].where(completada)], axis=1).max(axis=1)
    d["_nro_prox"] = d["nro_cuota"].where(futura)
    d["_refi"] = refi

    # extra (Eduardo)
    # atraso observado: días hasta completar, o días que lleva impaga al corte
    atraso_obs = pd.Series(np.where(vencida & completada, (d["completada"] - d["vence"]).dt.days,
                                    np.where(impaga, (corte - d["vence"]).dt.days, np.nan)), index=d.index)
    d["_parcial_vencida"] = vencida & primer_pago & ~completada
    d["_parcial_adelantada"] = futura & primer_pago & ~completada
    d["_adelantada_completa"] = futura & completada
    d["_impaga"] = impaga
    d["_max_atraso_14d"] = atraso_obs.where(reciente)
    d["_dias_pp_14d"] = (d["primer_pago"] - d["vence"]).dt.days.where(reciente & primer_pago)
    d["_atraso_hist"] = atraso_obs
    d["_vencida_no_refi"] = vencida & ~refi
    d["_tarde_hist"] = vencida & ~refi & ~a_tiempo
    d["_atraso_7d_rec"] = atraso_obs.where(ult_7d)
    d["_atraso_7d_prev"] = atraso_obs.where(prev_7d)
    d["_vence_prox"] = d["vence"].where(futura)

    g = d.groupby("codigo_cliente")
    racha_ok, racha_tarde = _rachas(d, completada, refi, corte)
    t = pd.DataFrame({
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
        "ratio_cuotas_tarde_hist": g["_tarde_hist"].sum() / g["_vencida_no_refi"].sum().replace(0, np.nan),
        "prom_dias_tarde_hist": g["_atraso_hist"].mean(),
        "tendencia_atraso_7d": g["_atraso_7d_rec"].mean() - g["_atraso_7d_prev"].mean(),
        "dias_a_prox_cuota": (g["_vence_prox"].min() - corte).dt.days,
        "codigo_unidad": g["codigo_unidad"].first(),
    })
    t["racha_al_dia"] = racha_ok.reindex(t.index).fillna(0).astype(int)
    t["racha_tarde"] = racha_tarde.reindex(t.index).fillna(0).astype(int)
    return t


def foto(cu: pd.DataFrame, corte: pd.Timestamp, reglas: dict, con_y: bool) -> pd.DataFrame:
    """Una fila por contrato con sus 2 cuotas en (corte, corte + 14]."""
    rt = reglas["target"]
    ventana = cu[(cu["vence"] > corte) & (cu["vence"] <= corte + rt["dias_ventana_cuotas"] * DIA)]
    n_cuotas = ventana.groupby("codigo_cliente").size()
    n_cuotas = n_cuotas[n_cuotas == rt.get("cuotas_esperadas_ventana", 2)]  # "sus dos cuotas" (Millennium)
    ventana = ventana[ventana["codigo_cliente"].isin(n_cuotas.index)]

    t = calcular_variables(cu[cu["codigo_cliente"].isin(n_cuotas.index)], corte, reglas["variables"])
    t["y"] = calcular_y(ventana, corte, rt) if con_y else np.nan
    t["fecha_corte"] = corte.date()
    t["n_cuotas_ventana"] = n_cuotas
    return t.reset_index()


def armar_tabla(cu: pd.DataFrame, reglas: dict) -> pd.DataFrame:
    """Cortes de entrenamiento (con y) + corte de predicción (sin y)."""
    fotos = [foto(cu, pd.Timestamp(c), reglas, con_y=True) for c in reglas["cortes_entrenamiento"]]
    fotos.append(foto(cu, pd.Timestamp(reglas["corte_prediccion"]), reglas, con_y=False))
    return pd.concat(fotos, ignore_index=True)[COLUMNAS]


def comparar_con_plantilla(tabla: pd.DataFrame, plantilla: pd.DataFrame) -> str:
    pred = set(tabla.loc[tabla["y"].isna(), "codigo_cliente"])
    pl = set(plantilla["codigo_cliente"])
    if pred == pl:
        return f"✔ Coincidencia exacta con la plantilla ({len(pl)} contratos)"
    return f"⚠ Diferencia con la plantilla: faltan {len(pl - pred)}, sobran {len(pred - pl)}"
