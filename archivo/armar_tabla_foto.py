"""
# ⚠️ ARCHIVADO (29 nov 2026): usa reglas anteriores del reto (cortes semanales / tablas viejas).
# No es parte del flujo actual; ver README.md y docs/08_variables_aprobadas.md.

Arma la TABLA FOTO (una fila = id_contrato × fecha_corte) a partir de
data/csv/cuotas_y_pagos.csv. Ver docs/03_modelo.md y docs/04_variables_y_tablas.md.

Qué hace:
  1. Lee las cuotas y las limpia (fechas, "Sin pagos al 1 nov" → vacío, etc.).
  2. Crea una foto por contrato en cada domingo de corte (fin de semana ISO),
     del 6 sep al 1 nov 2026.
  3. Calcula las variables de PAGOS usando SOLO lo que se sabía al cierre del
     día de corte (regla anti-futuro):
       - una cuota cuenta como pagada si se completó en una fecha <= corte
       - un pago parcial cuenta si el primer pago fue <= corte
       - una cuota "Refinanciada" solo se reconoce como tal desde el día en que
         el cliente pagó la cuota siguiente
       - NO se usan "N° de pagos" ni "Comentario" de fraccionadas, porque
         describen la situación al 1 nov (serían fuga de futuro)
  4. Calcula el target `y`:
       y = 1 si el contrato llega a 7+ días de atraso en algún día de
           (corte, corte + 14 días]. Las refinanciadas no cuentan como impagas.
       y = vacío si la ventana pasa del 1 nov (todavía no se puede saber).
           Así quedan sin etiqueta los cortes 25 oct y 1 nov: el del 1 nov es
           la foto que hay que predecir (cuotas del 2 al 15 nov).

Supuestos (revisar si el reto aclara otra cosa):
  - El atraso del contrato en un día = el mayor atraso de sus cuotas vencidas e
    impagas ese día. El reto lo mide 1 vez por semana (estados_semanales); aquí
    se aproxima día a día porque solo tenemos el archivo de cuotas.
  - Antes del 31 ago no hay datos: un contrato pudo traer atraso de antes y no
    lo vemos. Por eso va la columna de control `semanas_historia`.
  - Solo entran contratos con al menos una cuota vencida a la fecha de corte.

Uso:
    python armar_tabla_foto.py
    python armar_tabla_foto.py --entrada data/csv/cuotas_y_pagos.csv --salida data/tabla_foto.csv
    python armar_tabla_foto.py --sin-mora-al-corte   # quita fotos que ya tienen 7+ días de atraso
    python armar_tabla_foto.py --guardar-cuotas      # guarda también la tabla por cuota (nivel 2)

Después:
    python analizar_correlacion.py data/tabla_foto.csv

Requisitos: pip install pandas numpy
"""
# ⚠️ ARCHIVADO (29 nov 2026): usa reglas anteriores del reto (cortes semanales / tablas viejas).
# No es parte del flujo actual; ver README.md y docs/08_variables_aprobadas.md.


from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

BASE = Path(__file__).resolve().parent.parent  # raíz del proyecto
ENTRADA_POR_DEFECTO = BASE / "data" / "csv" / "cuotas_y_pagos.csv"
SALIDA_POR_DEFECTO = BASE / "data" / "tabla_foto.csv"

FECHA_DATOS = pd.Timestamp("2026-11-01")  # último día con pagos registrados
PRIMER_CORTE = pd.Timestamp("2026-09-06")  # primer domingo con al menos una semana de historia
DIAS_VENTANA = 14  # la etiqueta mira 14 días después del corte
DIAS_MORA = 7  # "atraso" = 7+ días
SEMANAS_HISTORIA = 8

COLUMNAS = {
    "Código de cliente": "id_contrato",
    "Código de unidad (API)": "codigo_unidad",
    "N° de cuota": "nro_cuota",
    "Fecha esperada de pago": "fecha_vencimiento",
    "N° de pagos": "n_pagos_al_1nov",
    "Fecha del primer pago": "fecha_primer_pago",
    "Fecha en que se completó": "fecha_completada",
    "Días hasta el primer pago": "dias_hasta_primer_pago",
    "Días de atraso (hasta completar)": "dias_atraso_final",
    "Comentario": "comentario",
}


# ---------------------------------------------------------------------------
# Tabla por cuota (nivel 2)
# ---------------------------------------------------------------------------
def cargar_cuotas(ruta: Path) -> pd.DataFrame:
    df = pd.read_csv(ruta, encoding="utf-8-sig")
    faltan = [c for c in COLUMNAS if c not in df.columns]
    if faltan:
        sys.exit(f"Faltan columnas en {ruta}: {faltan}")
    df = df.rename(columns=COLUMNAS)

    # Textos como "Sin pagos al 1 nov" / "No completada al 1 nov" / "No aplica" → vacío
    for c in ("fecha_vencimiento", "fecha_primer_pago", "fecha_completada"):
        df[c] = pd.to_datetime(df[c], errors="coerce", format="mixed", dayfirst=False)
    for c in ("dias_hasta_primer_pago", "dias_atraso_final"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    if df["fecha_vencimiento"].isna().any():
        sys.exit("Hay cuotas sin fecha de vencimiento válida.")

    df["refinanciada"] = df["comentario"].fillna("").str.strip().eq("Refinanciada")

    # Duplicados exactos de cuota (por si acaso)
    antes = len(df)
    df = df.drop_duplicates(subset=["id_contrato", "nro_cuota"], keep="last")
    if len(df) < antes:
        print(f"⚠ Se quitaron {antes - len(df)} cuotas duplicadas.")

    df = df.sort_values(["id_contrato", "nro_cuota"]).reset_index(drop=True)

    # Una refinanciada "se sabe" desde que el cliente pagó la cuota siguiente
    siguiente_pago = df.groupby("id_contrato")["fecha_primer_pago"].shift(-1)
    df["refi_conocida_desde"] = siguiente_pago.where(df["refinanciada"])
    return df


# ---------------------------------------------------------------------------
# Variables de una foto (todas las cuotas vistas desde una fecha de corte)
# ---------------------------------------------------------------------------
def variables_al_corte(cu: pd.DataFrame, corte: pd.Timestamp) -> pd.DataFrame:
    d = cu.copy()
    venc = d["fecha_vencimiento"]

    pagada = d["fecha_completada"].notna() & (d["fecha_completada"] <= corte)
    con_pago = d["fecha_primer_pago"].notna() & (d["fecha_primer_pago"] <= corte)
    refi = d["refinanciada"] & d["refi_conocida_desde"].notna() & (d["refi_conocida_desde"] <= corte)
    vencida = venc <= corte

    # Atraso de cada cuota visto desde el corte (vacío si aún no vence y no está pagada)
    dias_hasta_corte = (corte - venc).dt.days
    atraso = pd.Series(np.nan, index=d.index)
    atraso[pagada] = (d.loc[pagada, "fecha_completada"] - venc[pagada]).dt.days
    abierta = vencida & ~pagada
    atraso[abierta] = dias_hasta_corte[abierta]
    atraso[refi & ~pagada] = np.nan  # refinanciada: no se trata como impaga

    impaga = abierta & ~refi & (venc < corte)
    dias_primer_pago = (d["fecha_primer_pago"] - venc).dt.days.where(con_pago)

    en_8s = vencida & (venc > corte - pd.Timedelta(weeks=SEMANAS_HISTORIA))
    en_4s = vencida & (venc > corte - pd.Timedelta(weeks=4))
    en_4s_previas = en_8s & ~en_4s
    futura = venc > corte

    d = d.assign(
        _atraso=atraso,
        _atraso_pos=atraso.clip(lower=0),
        _impaga=impaga,
        _atraso_impaga=dias_hasta_corte.where(impaga),
        _atraso_8s=atraso.where(en_8s),
        _atraso_pos_8s=atraso.clip(lower=0).where(en_8s),
        _tarde_8s=(en_8s & (atraso > 0)),
        _atraso_4s=atraso.where(en_4s),
        _atraso_4s_prev=atraso.where(en_4s_previas),
        _primer_pago_8s=dias_primer_pago.where(en_8s),
        _parcial=con_pago & ~pagada,
        _adelantada=futura & pagada,
        _adelanto_parcial=futura & con_pago & ~pagada,
        _vencida=vencida,
        _a_tiempo=vencida & pagada & (atraso <= 0),
        _refi=refi,
        _venc_futura_pend=venc.where(futura & ~pagada),
        _por_vencer_14d=futura & ~pagada & (venc <= corte + pd.Timedelta(days=DIAS_VENTANA)),
        _nro_vencida=d["nro_cuota"].where(vencida),
        _ult_pago=pd.concat([d["fecha_primer_pago"].where(con_pago),
                             d["fecha_completada"].where(pagada)], axis=1).max(axis=1),
    )

    g = d.groupby("id_contrato", sort=True)
    foto = pd.DataFrame({
        "codigo_unidad": g["codigo_unidad"].first(),
        "semanas_historia": g["_vencida"].sum(),
        # B. Pagos e historial
        "atraso_actual": g["_atraso_impaga"].max().fillna(0),
        "n_cuotas_impagas": g["_impaga"].sum(),
        "max_atraso_8s": g["_atraso_pos_8s"].max(),
        "n_cuotas_tarde_8s": g["_tarde_8s"].sum(),
        "prom_dias_tarde_8s": g["_atraso_8s"].mean(),
        "tendencia_atraso": g["_atraso_4s"].mean() - g["_atraso_4s_prev"].mean(),
        "prom_dias_primer_pago_8s": g["_primer_pago_8s"].mean(),
        "n_pagos_parciales": g["_parcial"].sum(),
        "cuotas_adelantadas": g["_adelantada"].sum(),
        "pagos_adelantados_parciales": g["_adelanto_parcial"].sum(),
        "dias_a_vencimiento": (g["_venc_futura_pend"].min() - corte).dt.days,
        "n_cuotas_por_vencer_14d": g["_por_vencer_14d"].sum(),
        "dias_desde_ultimo_pago": (corte - g["_ult_pago"].max()).dt.days,
        "pct_cuotas_a_tiempo": g["_a_tiempo"].sum() / g["_vencida"].sum().replace(0, np.nan),
        "n_refinanciadas": g["_refi"].sum(),
        # C. Contrato
        "antiguedad_semanas": g["_nro_vencida"].max(),
    })
    foto["racha_al_dia"] = racha_al_dia(d, pagada, corte)
    foto = foto[foto["semanas_historia"] > 0]  # el contrato aún no empezaba a pagar
    foto.insert(0, "fecha_corte", corte)
    return foto.reset_index()


def racha_al_dia(d: pd.DataFrame, pagada: pd.Series, corte: pd.Timestamp) -> pd.Series:
    """Cuotas vencidas seguidas (de la más reciente hacia atrás) pagadas a tiempo."""
    v = d.loc[d["_vencida"], ["id_contrato", "fecha_vencimiento"]].copy()
    v["ok"] = (pagada & (d["_atraso"] <= 0))[v.index] | d.loc[v.index, "_refi"]
    v = v.sort_values(["id_contrato", "fecha_vencimiento"], ascending=[True, False])
    v["corta"] = (~v["ok"]).astype(int).groupby(v["id_contrato"]).cumsum()
    return (v["ok"] & (v["corta"] == 0)).groupby(v["id_contrato"]).sum()


# ---------------------------------------------------------------------------
# Target
# ---------------------------------------------------------------------------
def target_al_corte(cu: pd.DataFrame, corte: pd.Timestamp) -> pd.Series:
    """1 si alguna cuota (no refinanciada) llega a 7+ días de atraso en (corte, corte+14]."""
    fin = corte + pd.Timedelta(days=DIAS_VENTANA)
    if fin > FECHA_DATOS:
        return pd.Series(np.nan, index=pd.Index(cu["id_contrato"].unique(), name="id_contrato"))
    dia_mora = cu["fecha_vencimiento"] + pd.Timedelta(days=DIAS_MORA)  # día en que llega a 7
    primer_dia = dia_mora.where(dia_mora > corte, corte + pd.Timedelta(days=1))
    sigue_impaga = cu["fecha_completada"].isna() | (cu["fecha_completada"] >= primer_dia)
    llega = ~cu["refinanciada"] & (primer_dia <= fin) & sigue_impaga
    return llega.groupby(cu["id_contrato"]).any().astype(int)


# ---------------------------------------------------------------------------
# Programa principal
# ---------------------------------------------------------------------------
def armar(cu: pd.DataFrame, cortes: list[pd.Timestamp]) -> pd.DataFrame:
    fotos = []
    for i, corte in enumerate(cortes, start=1):
        f = variables_al_corte(cu, corte)
        f["y"] = f["id_contrato"].map(target_al_corte(cu, corte))
        f.insert(2, "fold", i)
        fotos.append(f)
    tabla = pd.concat(fotos, ignore_index=True)
    control = ["id_contrato", "fecha_corte", "codigo_unidad", "fold", "semanas_historia"]
    resto = [c for c in tabla.columns if c not in control and c != "y"]
    return tabla[control + resto + ["y"]]


def main() -> None:
    p = argparse.ArgumentParser(description="Arma la tabla FOTO (contrato × fecha de corte) desde cuotas_y_pagos.csv")
    p.add_argument("--entrada", default=str(ENTRADA_POR_DEFECTO), help="CSV de cuotas y pagos")
    p.add_argument("--salida", default=str(SALIDA_POR_DEFECTO), help="Dónde guardar la tabla FOTO (.csv)")
    p.add_argument("--primer-corte", default=str(PRIMER_CORTE.date()), help="Primer domingo de corte (aaaa-mm-dd)")
    p.add_argument("--ultimo-corte", default=str(FECHA_DATOS.date()), help="Último domingo de corte (aaaa-mm-dd)")
    p.add_argument("--sin-mora-al-corte", action="store_true",
                   help="Quitar fotos que ya tienen 7+ días de atraso al corte")
    p.add_argument("--guardar-cuotas", action="store_true", help="Guardar también la tabla por cuota limpia")
    args = p.parse_args()

    entrada = Path(args.entrada)
    if not entrada.exists():
        sys.exit(f"No encuentro el archivo: {entrada}")
    cu = cargar_cuotas(entrada)
    print(f"📥 {len(cu):,} cuotas · {cu['id_contrato'].nunique():,} contratos · "
          f"vencimientos del {cu['fecha_vencimiento'].min().date()} al {cu['fecha_vencimiento'].max().date()}")

    cortes = list(pd.date_range(args.primer_corte, args.ultimo_corte, freq="7D"))
    if any(c.day_of_week != 6 for c in cortes):
        print("⚠ Algún corte no cae en domingo; revisa --primer-corte.")
    tabla = armar(cu, cortes)

    if args.sin_mora_al_corte:
        antes = len(tabla)
        tabla = tabla[tabla["atraso_actual"] < DIAS_MORA]
        print(f"ℹ Se quitaron {antes - len(tabla):,} fotos con {DIAS_MORA}+ días de atraso al corte.")

    salida = Path(args.salida)
    salida.parent.mkdir(parents=True, exist_ok=True)
    tabla.to_csv(salida, index=False, encoding="utf-8-sig", date_format="%Y-%m-%d")
    if args.guardar_cuotas:
        ruta_cuotas = salida.with_name("tabla_cuotas.csv")
        cu.to_csv(ruta_cuotas, index=False, encoding="utf-8-sig", date_format="%Y-%m-%d")
        print(f"💾 Tabla por cuota: {ruta_cuotas}")

    resumen = tabla.groupby("fecha_corte").agg(
        fotos=("id_contrato", "size"),
        positivos=("y", "sum"),
        tasa_atraso=("y", "mean"),
        con_etiqueta=("y", "count"),
    )
    resumen["positivos"] = resumen["positivos"].where(resumen["con_etiqueta"] > 0)
    print("\n" + resumen.drop(columns="con_etiqueta").to_string(
        float_format=lambda v: f"{v:.1%}" if v < 1 else f"{v:.0f}"))
    con_y = tabla["y"].notna()
    print(f"\n✔ {len(tabla):,} fotos ({con_y.sum():,} con etiqueta, tasa de atraso {tabla.loc[con_y, 'y'].mean():.1%}) "
          f"· {tabla.shape[1]} columnas → {salida}")
    print("  Fotos sin etiqueta (y vacía): su ventana de 14 días pasa del 1 nov; la del 1 nov es la que se predice.")


if __name__ == "__main__":
    main()
