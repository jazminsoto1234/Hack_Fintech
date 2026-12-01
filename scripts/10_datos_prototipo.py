"""Paso 10: datos para el prototipo (agenda, ficha, contratos, resumen y reglas) -> prototipo/datos.js.

Junta predicciones por cuota y por contrato, motivo/acción de la bandeja ERP, señales de pago
al 1 nov y km por día del GPS (1 oct - 8 nov). Volver a correr cuando cambien las predicciones o el GPS.
Los datos son confidenciales (Ley 29733): el prototipo se abre en local, no se publica.
"""

import json

import numpy as np
import pandas as pd

from nucleo import rutas

SENALES_PAGO = ["atraso_actual", "n_cuotas_tarde_14d", "prom_dias_tarde_14d", "dias_desde_ultimo_pago",
                "nro_cuota", "racha_al_dia", "tuvo_refinanciada", "pago_parcial_vencida"]
GPS_DESDE, GPS_HASTA = "2026-10-01", "2026-11-08"


def _serie_km(unidad: str, min_horas: int) -> list | None:
    """km por día; null si ese día no hubo señal suficiente (sin señal ≠ 0 km)."""
    partes = []
    for carpeta, desde, hasta in [(rutas.GPS_DIARIO, GPS_DESDE, "2026-11-01"),
                                  (rutas.GPS_DIARIO_NOV, "2026-11-02", GPS_HASTA)]:
        ruta = carpeta / f"{unidad}.csv"
        if ruta.exists():
            df = pd.read_csv(ruta, encoding="utf-8-sig")
            partes.append(df[(df["fecha"] >= desde) & (df["fecha"] <= hasta)])
    if not partes:
        return None
    df = pd.concat(partes).set_index("fecha")
    dias = pd.date_range(GPS_DESDE, GPS_HASTA).strftime("%Y-%m-%d")
    df = df.reindex(dias)
    km = df["km_drive"].where(df["horas_con_senal"].fillna(0) >= min_horas)
    return [None if pd.isna(v) else round(float(v), 1) for v in km]


if __name__ == "__main__":
    reglas = rutas.cargar_reglas()
    corte = reglas["corte_prediccion"]
    min_horas = int(reglas["variables"]["min_horas_senal_dia_valido"])

    pc = pd.read_csv(rutas.PREDICCIONES_CUOTA, encoding="utf-8-sig")
    pk = pd.read_csv(rutas.PREDICCIONES_FINAL, encoding="utf-8-sig")[["codigo_cliente", "probabilidad"]]
    bandeja_completa = pd.read_csv(rutas.BANDEJA_ERP, encoding="utf-8-sig")
    bandeja = bandeja_completa[
        ["codigo_cliente", "nivel_riesgo", "canal_sugerido", "perfil_vehiculo", "motivo", "accion_sugerida"]]
    tp = pd.read_csv(rutas.TABLA, encoding="utf-8-sig")
    foto_contrato = tp[tp["fecha_corte"] == corte][["codigo_cliente", "codigo_unidad", *SENALES_PAGO]]
    tc = pd.read_csv(rutas.TABLA_CUOTAS, encoding="utf-8-sig")
    foto = tc[tc["fecha_corte"] == corte].drop_duplicates("codigo_cliente")[
        ["codigo_cliente", "codigo_unidad", *SENALES_PAGO]]

    d = (pc.merge(pk.rename(columns={"probabilidad": "prob_contrato"}), on="codigo_cliente", how="left")
         .merge(bandeja, on="codigo_cliente", how="left")
         .merge(foto, on="codigo_cliente", how="left")
         .sort_values(["probabilidad", "fecha_esperada"], ascending=[False, True]).reset_index(drop=True))
    d["ranking"] = np.arange(1, len(d) + 1)
    d["dias_para_vencer"] = (pd.to_datetime(d["fecha_esperada"]) - pd.Timestamp(corte)).dt.days

    clientes = {}
    for _, r in foto_contrato.iterrows():  # los 492 contratos (incluye a los 351 de cuotas)
        clientes[r["codigo_cliente"]] = {
            "senales": {c: (None if pd.isna(r[c]) else float(r[c])) for c in SENALES_PAGO},
            "km_dia": _serie_km(r["codigo_unidad"], min_horas),
        }

    cuotas = d.drop(columns=["codigo_unidad", *SENALES_PAGO]).assign(
        al_dia=(d["atraso_actual"] == 0)).replace({np.nan: None}).to_dict(orient="records")
    en_cuotas = set(pc["codigo_cliente"])
    contratos = (bandeja_completa.drop(columns=["fecha_corte"])
                 .merge(foto_contrato[["codigo_cliente", "atraso_actual"]], on="codigo_cliente", how="left")
                 .assign(al_dia=lambda x: x["atraso_actual"] == 0,
                         en_entregable2=lambda x: x["codigo_cliente"].isin(en_cuotas))
                 .sort_values("ranking_riesgo").replace({np.nan: None}).to_dict(orient="records"))

    def pooled(ruta, col):
        m = pd.read_csv(ruta, encoding="utf-8-sig")
        m = m[m["validacion"] == "POOLED_OOT"].sort_values(col, ascending=False)
        return [{"modelo": r["modelo"], "recall_top20": round(float(r[col]), 4), "auc": round(float(r["auc"]), 4)}
                for _, r in m.iterrows()]

    datos = {
        "corte": corte,
        "capacidad_diaria": int(reglas["cobranzas"]["capacidad_diaria_por_ejecutivo"]),
        "top_pct": float(reglas["evaluacion"]["top_pct"]),
        "gps_desde": GPS_DESDE,
        "gps_hasta": GPS_HASTA,
        "reglas": {"dias_atraso_minimo": reglas["target"]["dias_atraso_minimo"],
                   "fecha_limite_impaga": str((pd.Timestamp(corte) + pd.Timedelta(
                       days=reglas["target"]["dias_limite_impaga"])).date())},
        "cuotas": cuotas,
        "contratos": contratos,
        "clientes": clientes,
        "metricas": {"cuota": pooled(rutas.REPORTES / "cuota" / "metricas.csv", "recall_top20"),
                     "contrato": pooled(rutas.REPORTES / "modelos" / "metricas.csv", "captura_top20")},
        "reglas_json": reglas,
    }
    salida = rutas.RAIZ / "prototipo" / "datos.js"
    salida.parent.mkdir(exist_ok=True)
    salida.write_text("window.DATOS = " + json.dumps(datos, ensure_ascii=False) + ";\n", encoding="utf-8")
    con_gps = sum(1 for c in clientes.values() if c["km_dia"] and any(v is not None for v in c["km_dia"]))
    print(f"✔ {len(cuotas)} cuotas · {len(contratos)} contratos · {con_gps} clientes con GPS -> {salida}")
