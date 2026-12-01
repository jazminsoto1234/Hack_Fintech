"""
Genera la bandeja diaria accionable de Cobranzas lista para importar al ERP:
  predicciones/bandeja_cobranzas_erp.csv

Características:
  - Lee umbrales, capacidad (40 clientes activos/ejecutivo/día), canales y catálogo
    de acciones desde reglas.json.
  - Explica cada contrato usando contribuciones TreeSHAP nativas de LightGBM
    (predict(..., pred_contrib=True)) en lenguaje de negocio (vehículo/contrato).
  - Enriquecido automáticamente con señales GPS para los vehículos con telemetría disponible.
  - 100% anonimizado (sin codigo_unidad, coordenadas ni fechas crudas de pago; Ley 29733).

Uso:
    python scripts/generar_alertas_cobranza.py
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from armar_tabla_pagos import VARIABLES as VARIABLES_PAGOS_AMPLIADAS
from entrenar_modelos import gradient_boosting, pesos_temporales

BASE = Path(__file__).resolve().parent.parent
TABLA_PAGOS = BASE / "data" / "tabla_pagos.csv"
TABLA_GPS = BASE / "data" / "tabla_pagos_gps.csv"
PRED_FINAL = BASE / "predicciones" / "predicciones_final.csv"
REGLAS = BASE / "reglas.json"
SALIDA = BASE / "predicciones" / "bandeja_cobranzas_erp.csv"


def _motivo_y_accion_contrato(
    row: pd.Series, acciones: dict[str, str], top_shap_var: str, nivel_riesgo: str
) -> tuple[str, str, str]:
    """Genera (perfil_vehiculo, motivo, accion_sugerida) entendibles sin ayuda técnica."""
    razones = []

    atraso = float(row.get("atraso_actual", 0) or 0)
    tarde_14 = int(row.get("n_cuotas_tarde_14d", 0) or 0)
    parcial_v = int(row.get("pago_parcial_vencida", 0) or 0)
    refi = int(row.get("tuvo_refinanciada", 0) or 0)
    adelantadas = int(row.get("cuotas_adelantadas_completas", 0) or 0)
    nro_cuota = row.get("nro_cuota", np.nan)

    # Señales GPS si están disponibles para la unidad
    tiene_gps = pd.notna(row.get("efic_jornada_14d")) or pd.notna(row.get("pct_sin_senal_7d"))
    sin_senal_7 = row.get("pct_sin_senal_7d", np.nan)
    ev_riesgo = row.get("ev_riesgo_gps_14d", np.nan)
    efic_14 = row.get("efic_jornada_14d", np.nan)
    ratio_km = row.get("ratio_km_7d_vs_base", np.nan)
    pct_noche = row.get("pct_noche_14d", np.nan)

    if pd.notna(sin_senal_7) and sin_senal_7 >= 0.40:
        razones.append(f"vehículo sin señal GPS en {sin_senal_7:.0%} de los últimos 7 días")
    if pd.notna(ev_riesgo) and ev_riesgo >= 3.0:
        razones.append("alertas recientes de cobertura o desconexión de energía GPS")
    if pd.notna(ratio_km) and ratio_km <= 0.75:
        razones.append(f"uso semanal cayó {(1 - ratio_km):.0%} frente a su promedio propio")
    if pd.notna(efic_14) and efic_14 < 0.60:
        razones.append(f"baja eficiencia de jornada ({efic_14:.0%} tiempo en movimiento vs detenido)")
    if pd.notna(pct_noche) and pct_noche >= 0.25:
        razones.append(f"alta operación nocturna ({pct_noche:.0%} de km entre 22h y 06h)")

    if atraso > 0:
        razones.append(f"mantiene {int(atraso)} días de atraso en cuota vencida")
    if tarde_14 > 0:
        razones.append(f"{tarde_14} cuota(s) pagada(s) tarde en las últimas 2 semanas")
    if parcial_v == 1:
        razones.append("tiene un abono parcial vencido con saldo pendiente")
    if refi == 1:
        razones.append("registró una cuota refinanciada recientemente")
    if pd.notna(nro_cuota) and nro_cuota >= 60 and atraso == 0 and tarde_14 == 0:
        razones.append(f"contrato maduro (cuota N° {int(nro_cuota)})")
    if adelantadas > 0 and atraso == 0:
        razones.append(f"mantiene {adelantadas} cuota(s) futura(s) pagada(s) por adelantado")

    if not razones:
        mapa_shap = {
            "atraso_actual": "sin atraso vigente pero patrón cercano al umbral de riesgo",
            "prom_dias_tarde_14d": "tendencia reciente en el tiempo hasta completar cuotas",
            "nro_cuota": "perfil por etapa del contrato de leasing",
            "dias_desde_ultimo_pago": "intervalo reciente desde el último pago registrado",
            "n_cuotas_tarde_14d": "frecuencia reciente de pagos fuera de fecha",
            "racha_al_dia": "estabilidad de pagos en semanas consecutivas",
        }
        razones.append(mapa_shap.get(top_shap_var, "comportamiento estable en pagos recientes"))

    # Perfil del vehículo/contrato y acción configurable
    if pd.notna(sin_senal_7) and sin_senal_7 >= 0.40:
        perfil = "Riesgo tecnico GPS (sin senal)"
        accion = acciones.get("sin_senal_gps", "Verificar equipo GPS antes de concluir inactividad")
    elif pd.notna(ev_riesgo) and ev_riesgo >= 5.0 and atraso > 0:
        perfil = "Alerta tecnica GPS + mora"
        accion = acciones.get("evento_gps_alerta", "Revisar evento técnico GPS y contactar al titular")
    elif atraso >= 7 and ((pd.notna(efic_14) and efic_14 < 0.62) or tarde_14 >= 1):
        perfil = "En espiral (atraso + presion operativa)"
        accion = acciones.get("en_espiral_atraso_y_baja_eficiencia", "Prioridad máxima: ofrecer acuerdo de pago tras revisión humana")
    elif nivel_riesgo == "Critico":
        perfil = "Riesgo critico de atraso"
        accion = acciones.get("en_espiral_atraso_y_baja_eficiencia", "Prioridad máxima (revisión humana): llamada urgente para prevenir mora de 7+ días")
    elif atraso == 0 and pd.notna(ratio_km) and ratio_km <= 0.78:
        perfil = "Al dia con caida de actividad"
        accion = acciones.get("al_dia_caida_actividad", "Llamar antes del vencimiento por posible falla/siniestro (Lizzo+)")
    elif pd.notna(efic_14) and efic_14 < 0.60:
        perfil = "Sobretrabajo con baja eficiencia"
        accion = acciones.get("sobretrabajo_baja_eficiencia", "Contacto preventivo por baja eficiencia en jornada")
    elif parcial_v == 1 or refi == 1:
        perfil = "Saldo parcial o refinanciado"
        accion = acciones.get("pago_parcial_o_refinanciado", "Seguimiento de saldo pendiente antes de los 7 días")
    elif atraso > 0 or tarde_14 >= 1:
        perfil = "Paga tarde pero activo" if tiene_gps else "Historial con atrasos recientes"
        accion = acciones.get("pago_tarde_pero_activo", "Recordatorio amable por WhatsApp para cuidar nivel Lizzo+")
    else:
        perfil = "Al dia / estable"
        accion = acciones.get("preventivo_general", "Recordatorio automático D-1 por WhatsApp")

    motivo = "; ".join(razones[:3]).capitalize() + "."
    return perfil, motivo, accion


def generar_bandeja(
    tabla_pagos_path: Path = TABLA_PAGOS,
    tabla_gps_path: Path = TABLA_GPS,
    pred_path: Path = PRED_FINAL,
    reglas_path: Path = REGLAS,
    salida_path: Path = SALIDA,
) -> pd.DataFrame:
    reglas = json.loads(Path(reglas_path).read_text(encoding="utf-8"))
    rc = reglas.get("cobranzas", {})
    top_pct = float(reglas.get("evaluacion", {}).get("top_pct", 0.20))
    cap_ej = int(rc.get("capacidad_diaria_por_ejecutivo", 40))
    u_crit = float(rc.get("umbral_critico", 0.75))
    u_alto = float(rc.get("umbral_alto", 0.45))
    u_med = float(rc.get("umbral_medio", 0.25))
    atraso_visita = int(rc.get("atraso_visita_dias", 21))
    acciones = rc.get("acciones_por_perfil", {})

    tp = pd.read_csv(tabla_pagos_path, encoding="utf-8-sig")
    pred = pd.read_csv(pred_path, encoding="utf-8-sig")

    train_p = tp[tp["y"].notna()].copy()
    foto_p = tp[tp["y"].isna()].copy()
    sw = pesos_temporales(train_p["fecha_corte"])
    gbm = gradient_boosting(min_child=25, reg_lambda=2.5).fit(train_p[VARIABLES_PAGOS_AMPLIADAS], train_p["y"].astype(int), sample_weight=sw)

    df = foto_p.merge(pred, on=["codigo_cliente", "fecha_corte"], how="inner")
    if tabla_gps_path.exists():
        tg = pd.read_csv(tabla_gps_path, encoding="utf-8-sig")
        tg_pred = tg[tg["y"].isna()].drop(columns=[c for c in tg.columns if c in df.columns and c not in ("codigo_cliente", "fecha_corte")])
        df = df.merge(tg_pred, on=["codigo_cliente", "fecha_corte"], how="left")

    df = df.sort_values(["probabilidad", "atraso_actual"], ascending=[False, False]).reset_index(drop=True)

    # TreeSHAP nativo de LightGBM sobre las variables de pagos (ya ordenado)
    contribs_ord = gbm.predict(df[VARIABLES_PAGOS_AMPLIADAS], pred_contrib=True)[:, :-1]
    top_vars_ord = [VARIABLES_PAGOS_AMPLIADAS[int(i)] for i in np.argmax(np.abs(contribs_ord), axis=1)]

    n_top20 = int(np.ceil(top_pct * len(df)))
    df["ranking_riesgo"] = np.arange(1, len(df) + 1)
    df["en_top_20"] = (df["ranking_riesgo"] <= n_top20).astype(int)

    crit = (df["probabilidad"] >= u_crit) | (df["atraso_actual"] >= 14)
    alto = (~crit) & ((df["probabilidad"] >= u_alto) | (df["atraso_actual"].between(1, 13)) | (df["pago_parcial_vencida"] == 1))
    med = (~crit) & (~alto) & ((df["probabilidad"] >= u_med) | (df["n_cuotas_tarde_14d"] >= 1) | (df["tuvo_refinanciada"] == 1))

    df["nivel_riesgo"] = np.select(
        [crit, alto, med],
        ["Critico", "Alto", "Medio"],
        default="Bajo",
    )

    df["canal_sugerido"] = np.select(
        [crit & (df["atraso_actual"] >= atraso_visita), crit, alto, med],
        ["Visita + Llamada", "Llamada urgente + Acuerdo", "Llamada preventiva", "WhatsApp personalizado"],
        default="WhatsApp automatico D-1",
    )

    # Prioridad diaria respetando cupo de 40 clientes activos/ejecutivo/día
    prioridades = []
    for rnk, niv in zip(df["ranking_riesgo"], df["nivel_riesgo"]):
        if rnk <= cap_ej:
            prioridades.append(f"Dia 1 (Top {cap_ej})")
        elif rnk <= 2 * cap_ej:
            prioridades.append(f"Dia 2 ({cap_ej+1}-{2*cap_ej})")
        elif rnk <= n_top20:
            prioridades.append(f"Dia 3 ({2*cap_ej+1}-{n_top20})")
        elif niv in ("Alto", "Medio"):
            prioridades.append("Cola preventiva WA")
        else:
            prioridades.append("Recordatorio D-1")
    df["prioridad_dia"] = prioridades

    perfiles, motivos, acciones_col = [], [], []
    for i, row in df.iterrows():
        p_txt, m_txt, a_txt = _motivo_y_accion_contrato(row, acciones, top_vars_ord[i], row["nivel_riesgo"])
        perfiles.append(p_txt)
        motivos.append(m_txt)
        acciones_col.append(a_txt)

    df["perfil_vehiculo"] = perfiles
    df["motivo"] = motivos
    df["accion_sugerida"] = acciones_col

    cols_erp = [
        "codigo_cliente",
        "fecha_corte",
        "probabilidad",
        "ranking_riesgo",
        "en_top_20",
        "nivel_riesgo",
        "prioridad_dia",
        "canal_sugerido",
        "perfil_vehiculo",
        "motivo",
        "accion_sugerida",
    ]
    out = df[cols_erp]
    salida_path.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(salida_path, index=False, encoding="utf-8-sig")

    print(f"✔ Bandeja ERP ({len(out)} contratos) -> {salida_path}")
    print("  Distribución por nivel_riesgo y canal:")
    for (n, c), cnt in out.groupby(["nivel_riesgo", "canal_sugerido"]).size().items():
        print(f"    - {n:<8} | {c:<26}: {cnt}")
    return out


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--tabla-pagos", default=str(TABLA_PAGOS))
    p.add_argument("--tabla-gps", default=str(TABLA_GPS))
    p.add_argument("--predicciones", default=str(PRED_FINAL))
    p.add_argument("--reglas", default=str(REGLAS))
    p.add_argument("--salida", default=str(SALIDA))
    a = p.parse_args()
    generar_bandeja(Path(a.tabla_pagos), Path(a.tabla_gps), Path(a.predicciones), Path(a.reglas), Path(a.salida))


if __name__ == "__main__":
    main()
