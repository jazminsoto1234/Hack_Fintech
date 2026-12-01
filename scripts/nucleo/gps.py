"""Variables GPS al corte (sin fuga de futuro) -> tabla de pagos + GPS.

Reglas (reglas.json, sección "variables"):
  - Sin señal no es 0 km: se deja vacío cuando horas_con_senal < min_horas_senal_dia_valido
  - No usa Encendido ni totaldistance
  - Solo fechas <= fecha_corte
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from nucleo import rutas

DAILY_DIR = rutas.GPS_DIARIO
EVENTS_DIR = rutas.GPS_EVENTOS
REPORTE_DIR = rutas.REPORTES / "gps"

DIA = pd.Timedelta(days=1)

VARIABLES_GPS_PARSIMONIOSAS = [
    "efic_jornada_14d",
    "pct_dias_trab_14d",
    "pct_noche_14d",
    "km_por_hora_drive_14d",
    "ratio_km_7d_vs_base",
    "ratio_drive_7d_vs_base",
    "ev_riesgo_gps_14d",
]

VARIABLES_GPS_TODAS = [
    *VARIABLES_GPS_PARSIMONIOSAS,
    "efic_jornada_7d",
    "stop_sobre_drive_14d",
    "dias_trab_7d",
    "racha_inact_14d",
    "cambio_turno_14d",
    "km_dia_7d",
    "km_dia_14d",
    "drive_horas_7d",
    "pct_sin_senal_7d",
    "ev_cobertura_14d",
    "ev_manip_100km_14d",
    "ev_energia_desc_14d",
    "ev_bruscos_100km_14d",
]


def _racha_inact(trabajo_arr: np.ndarray) -> float:
    valid = ~np.isnan(trabajo_arr)
    if valid.sum() == 0:
        return np.nan
    max_r, cur = 0, 0
    for v in trabajo_arr:
        if np.isnan(v):
            continue
        if v == 0:
            cur += 1
            if cur > max_r:
                max_r = cur
        else:
            cur = 0
    return float(max_r)


def _leer(carpeta, unidades, desde: str, hasta: str) -> list[pd.DataFrame]:
    """CSV por unidad de una carpeta, recortados a [desde, hasta] (evita días repetidos entre descargas)."""
    out = []
    for u in unidades:
        ruta = carpeta / f"{u}.csv"
        if ruta.exists():
            df = pd.read_csv(ruta, encoding="utf-8-sig")
            out.append(df[(df["fecha"] >= desde) & (df["fecha"] <= hasta)])
    return out


def cargar_panel_gps(unidades_objetivo: list[str], r_vars: dict, incluir_semana_nov: bool = False) -> pd.DataFrame | None:
    """Panel unidad × día. Entregable 1: 1 sep - 31 oct. Entregable 2 (incluir_semana_nov): + 1-8 nov."""
    fin = "2026-11-08" if incluir_semana_nov else "2026-10-31"
    partes_d = _leer(DAILY_DIR, unidades_objetivo, "2026-09-01", "2026-11-01" if incluir_semana_nov else fin)
    if incluir_semana_nov:
        partes_d += _leer(rutas.GPS_DIARIO_NOV, unidades_objetivo, "2026-11-02", fin)
    if not partes_d:
        return None

    df_d = pd.concat(partes_d, ignore_index=True)
    unidades = sorted(df_d["codigo_unidad"].unique())

    partes_e = _leer(EVENTS_DIR, unidades, "2026-09-01", "2026-11-01" if incluir_semana_nov else fin)
    if incluir_semana_nov:
        partes_e += _leer(rutas.GPS_EVENTOS_NOV, unidades, "2026-11-02", fin)
    ev_raw = pd.concat(partes_e, ignore_index=True) if partes_e else pd.DataFrame()
    if not ev_raw.empty:
        df_e = ev_raw.pivot_table(index=["codigo_unidad", "fecha"], columns="cat", values="conteo", aggfunc="sum", fill_value=0).reset_index()
    else:
        df_e = pd.DataFrame(columns=["codigo_unidad", "fecha"])

    fechas = pd.date_range("2026-09-01", fin, freq="D").strftime("%Y-%m-%d").tolist()
    grid = pd.MultiIndex.from_product([unidades, fechas], names=["codigo_unidad", "fecha"]).to_frame(index=False)

    panel = grid.merge(df_d, on=["codigo_unidad", "fecha"], how="left").merge(df_e, on=["codigo_unidad", "fecha"], how="left")
    panel["horas_con_senal"] = panel["horas_con_senal"].fillna(0)
    min_horas = int(r_vars.get("min_horas_senal_dia_valido", 4))
    umbral_km = float(r_vars.get("umbral_km_dia_trabajo", 20.0))

    panel["dia_con_senal"] = panel["horas_con_senal"] >= min_horas
    for c in ["km_drive", "km_manana", "km_tarde", "km_noche", "drive_horas", "stop_horas", "stop_corto_horas", "n_viajes"]:
        panel[c] = np.where(panel["dia_con_senal"], panel[c].fillna(0.0), np.nan)

    panel["trabajo"] = np.where(panel["dia_con_senal"], (panel["km_drive"] >= umbral_km).astype(float), np.nan)
    panel["eficiencia_jornada"] = np.where(
        panel["dia_con_senal"] & ((panel["drive_horas"] + panel["stop_corto_horas"]) > 0.25),
        panel["drive_horas"] / (panel["drive_horas"] + panel["stop_corto_horas"]),
        np.nan,
    )
    panel["km_por_hora_drive"] = np.where(
        panel["dia_con_senal"] & (panel["drive_horas"] >= 0.5),
        panel["km_drive"] / panel["drive_horas"],
        np.nan,
    )

    ev_cols = [c for c in df_e.columns if c not in ("codigo_unidad", "fecha")]
    for c in ev_cols:
        panel[c] = panel[c].fillna(0)
    return panel


def features_gps_corte(panel: pd.DataFrame, unidades: list[str], corte_str: str, r_vars: dict) -> pd.DataFrame:
    corte = pd.Timestamp(corte_str)
    d_rec = int(r_vars.get("dias_ventana_gps_reciente", 7))
    d_med = int(r_vars.get("dias_ventana_gps_media", 14))
    b_min = int(r_vars.get("dias_base_gps_min_offset", 14))
    b_max = int(r_vars.get("dias_base_gps_max_offset", 41))

    f_corte = corte.strftime("%Y-%m-%d")
    f_7d = (corte - (d_rec - 1) * DIA).strftime("%Y-%m-%d")
    f_14d = (corte - (d_med - 1) * DIA).strftime("%Y-%m-%d")
    f_b_fin = (corte - b_min * DIA).strftime("%Y-%m-%d")
    f_b_ini = (corte - b_max * DIA).strftime("%Y-%m-%d")

    sub = panel[(panel["codigo_unidad"].isin(unidades)) & (panel["fecha"] <= f_corte)]
    w7 = sub[sub["fecha"] >= f_7d]
    w14 = sub[sub["fecha"] >= f_14d]
    wb = sub[(sub["fecha"] >= f_b_ini) & (sub["fecha"] <= f_b_fin)]
    wb_fb = sub[sub["fecha"] < f_7d]

    def sum_ev(df_x: pd.DataFrame, col: str) -> float:
        return float(df_x[col].sum()) if col in df_x.columns else 0.0

    rows = []
    for u in unidades:
        u7 = w7[w7["codigo_unidad"] == u]
        u14 = w14[w14["codigo_unidad"] == u]
        ub = wb[wb["codigo_unidad"] == u]
        if ub["dia_con_senal"].sum() < 5:
            ub = wb_fb[wb_fb["codigo_unidad"] == u]

        km_7 = u7["km_drive"].mean()
        km_14 = u14["km_drive"].mean()
        km_base = ub["km_drive"].mean() if ub["dia_con_senal"].sum() >= 3 else np.nan
        ratio_km = (km_7 / km_base) if (pd.notna(km_7) and pd.notna(km_base) and km_base > 5) else np.nan

        drv_7 = u7["drive_horas"].mean()
        drv_base = ub["drive_horas"].mean() if ub["dia_con_senal"].sum() >= 3 else np.nan
        ratio_drv = (drv_7 / drv_base) if (pd.notna(drv_7) and pd.notna(drv_base) and drv_base > 0.5) else np.nan

        km_tot_14 = u14["km_drive"].sum()
        km_tot_b = ub["km_drive"].sum()
        if pd.notna(km_tot_14) and km_tot_14 > 20:
            s14 = np.array([u14["km_manana"].sum(), u14["km_tarde"].sum(), u14["km_noche"].sum()]) / km_tot_14
            pct_noche = float(s14[2])
        else:
            s14 = np.array([np.nan, np.nan, np.nan])
            pct_noche = np.nan

        if pd.notna(km_tot_b) and km_tot_b > 20 and not np.isnan(s14).any():
            sb = np.array([ub["km_manana"].sum(), ub["km_tarde"].sum(), ub["km_noche"].sum()]) / km_tot_b
            cambio_turno = float(0.5 * np.abs(s14 - sb).sum())
        else:
            cambio_turno = np.nan

        ev_cob = sum_ev(u14, "custom:Error Cobertura") + sum_ev(u14, "custom:Error Cobertura - Frenado Brusco")
        ev_ener = sum_ev(u14, "custom:Energía Externa Desconectada") + sum_ev(u14, "unplugged")
        ev_manip = sum_ev(u14, "custom:Posible Manipulacion")
        ev_off = sum_ev(u14, "offline_duration")
        ev_bruscos = sum_ev(u14, "custom:Frenado brusco") + sum_ev(u14, "custom:Aceleracion brusca") + sum_ev(u14, "custom:Giro brusco")

        km_denom = max(float(km_tot_14) if pd.notna(km_tot_14) else 0.0, 50.0)
        rows.append({
            "codigo_unidad": u,
            "fecha_corte": corte_str,
            "efic_jornada_7d": u7["eficiencia_jornada"].mean(),
            "efic_jornada_14d": u14["eficiencia_jornada"].mean(),
            "stop_sobre_drive_14d": (u14["stop_corto_horas"].sum() / max(u14["drive_horas"].sum(), 0.5)) if u14["dia_con_senal"].any() else np.nan,
            "dias_trab_7d": u7["trabajo"].sum() if u7["trabajo"].notna().any() else np.nan,
            "pct_dias_trab_14d": u14["trabajo"].mean(),
            "racha_inact_14d": _racha_inact(u14.sort_values("fecha")["trabajo"].to_numpy()),
            "pct_noche_14d": pct_noche,
            "cambio_turno_14d": cambio_turno,
            "km_dia_7d": km_7,
            "km_dia_14d": km_14,
            "drive_horas_7d": drv_7,
            "ratio_km_7d_vs_base": ratio_km,
            "ratio_drive_7d_vs_base": ratio_drv,
            "km_por_hora_drive_14d": u14["km_por_hora_drive"].mean(),
            "pct_sin_senal_7d": 1.0 - float(u7["dia_con_senal"].mean()) if len(u7) else np.nan,
            "ev_cobertura_14d": ev_cob,
            "ev_manip_100km_14d": ev_manip / km_denom * 100.0,
            "ev_energia_desc_14d": ev_ener,
            "ev_bruscos_100km_14d": ev_bruscos / km_denom * 100.0,
            "ev_riesgo_gps_14d": ev_cob + 2.0 * ev_ener + ev_off + 0.05 * ev_manip,
        })
    return pd.DataFrame(rows)


def gps_para_cuotas(tc: pd.DataFrame, reglas: dict) -> pd.DataFrame:
    """Entregable 2: variables GPS a corte + 7 días (al 1 nov -> hasta el 8 nov, semana nueva permitida).
    En los cortes de entrenamiento se repite igual (6 sep -> GPS hasta el 13 sep)."""
    r_vars = reglas.get("variables", {})
    dias = int(reglas["cuota"]["dias_gps_despues_corte"])
    panel = cargar_panel_gps(sorted(tc["codigo_unidad"].dropna().unique()), r_vars, incluir_semana_nov=True)
    if panel is None:
        return pd.DataFrame(columns=["codigo_unidad", "fecha_corte", *VARIABLES_GPS_TODAS])
    con_gps = set(panel["codigo_unidad"])
    feats = []
    for c in sorted(tc["fecha_corte"].unique()):
        us = [u for u in tc.loc[tc["fecha_corte"] == c, "codigo_unidad"].unique() if u in con_gps]
        f = features_gps_corte(panel, us, (pd.Timestamp(c) + dias * DIA).strftime("%Y-%m-%d"), r_vars)
        f["fecha_corte"] = c
        feats.append(f)
    return pd.concat(feats, ignore_index=True)


def procesar_gps(
    tabla_pagos_path: Path = rutas.TABLA,
    reglas_path: Path = rutas.REGLAS,
    salida_path: Path = rutas.TABLA_GPS,
) -> pd.DataFrame | None:
    reglas = rutas.cargar_reglas(reglas_path)
    tp = pd.read_csv(tabla_pagos_path, encoding="utf-8-sig")
    unidades_flota = sorted(tp["codigo_unidad"].dropna().unique().tolist())

    panel = cargar_panel_gps(unidades_flota, reglas.get("variables", {}))
    if panel is None:
        print("ℹ Sin archivos GPS en data/gps_daily/; se omite procesamiento GPS.")
        return None

    unidades_gps = sorted(panel["codigo_unidad"].unique())
    sub = tp[tp["codigo_unidad"].isin(unidades_gps)].copy()

    feats = []
    for c_str in sorted(sub["fecha_corte"].unique()):
        us = sub.loc[sub["fecha_corte"] == c_str, "codigo_unidad"].unique().tolist()
        feats.append(features_gps_corte(panel, us, c_str, reglas.get("variables", {})))
    df_gps = pd.concat(feats, ignore_index=True)

    merged = sub.merge(df_gps, on=["codigo_unidad", "fecha_corte"], how="inner")
    salida_path.parent.mkdir(parents=True, exist_ok=True)
    merged.to_csv(salida_path, index=False, encoding="utf-8-sig")

    corte_pred = reglas["corte_prediccion"]
    n_pred_flota = int((tp["fecha_corte"] == corte_pred).sum())
    n_pred_gps = int((merged["fecha_corte"] == corte_pred).sum())
    cobertura = n_pred_gps / max(n_pred_flota, 1)

    REPORTE_DIR.mkdir(parents=True, exist_ok=True)
    resumen = {
        "unidades_con_gps": len(unidades_gps),
        "unidades_flota_pred": n_pred_flota,
        "unidades_pred_con_gps": n_pred_gps,
        "cobertura_prediccion": round(cobertura, 4),
        "filas_merged": int(len(merged)),
    }
    (REPORTE_DIR / "resumen_cobertura_gps.json").write_text(json.dumps(resumen, indent=2), encoding="utf-8")
    print(f"✔ Tabla Pagos + GPS: {len(merged):,} filas ({len(unidades_gps)} unidades, cobertura pred={cobertura:.1%}) -> {salida_path}")
    return merged
