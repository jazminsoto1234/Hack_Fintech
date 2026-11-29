"""
Analiza la relación de cada variable con el target y elimina las que sobran.

Trabaja sobre la TABLA FOTO (una fila = id_contrato × fecha_corte, con la
columna target `y`). Ver docs/04_variables_y_tablas.md y docs/06_analisis_correlacion.md.

Qué hace:
  1. Calidad: elimina variables constantes o casi vacías.
  2. Relación con el target (cada variable sola):
       - correlación de Spearman y de Pearson (punto-biserial) con `y`
       - AUC individual (0.5 = no sirve; lejos de 0.5 = separa bien)
       - Information Value (IV) y tasa de atraso por quintil (¿sube ordenado?)
       - tasa de atraso cuando la variable está vacía vs. cuando no
  3. Fuga de futuro: elimina las variables casi perfectas (AUC >= 0.95) y manda a
     REVISAR las sospechosas (AUC >= 0.85 o IV >= 0.5). Ojo: las de pagos como
     atraso_actual pueden ser legítimamente fuertes, por eso no se borran solas.
  4. Sin poder: elimina variables que no separan nada.
  5. Estabilidad: AUC por periodo (mes o fecha de corte) y si mantiene la dirección.
  6. Redundancia: entre variables muy correlacionadas entre sí, se queda con
     la de mayor IV y elimina la otra.

Uso:
    python scripts/analizar_correlacion.py data/tabla_foto.csv
    python scripts/analizar_correlacion.py data/tabla_foto.parquet --target y --umbral-corr 0.85
    python scripts/analizar_correlacion.py data/tabla_foto.csv --proteger atraso_actual ratio_km_7d_vs_base
    python scripts/analizar_correlacion.py data/tabla_foto.csv --guardar-tabla
    python scripts/analizar_correlacion.py --demo        # prueba con datos sintéticos (no reales)

Salidas (por defecto en data/reportes/correlacion/, carpeta ignorada por git):
    resumen_variables.csv       una fila por variable: métricas + decisión + motivo
    tasa_por_quintil.csv        % de atraso por quintil de cada variable numérica
    estabilidad_por_periodo.csv AUC de cada variable en cada periodo
    pares_correlacionados.csv   pares de variables con |correlación| >= umbral
    matriz_correlacion.csv      matriz de Spearman entre variables
    variables_seleccionadas.txt lista final para entrenar
    reporte.md                  resumen legible
    tabla_filtrada.csv          (solo con --guardar-tabla) tabla con las variables que quedan

Requisitos: pip install pandas numpy   (pyarrow solo si se usa .parquet)
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

BASE = Path(__file__).resolve().parent.parent  # raíz del proyecto
SALIDA_POR_DEFECTO = BASE / "data" / "reportes" / "correlacion"

# Columnas de control: NO son variables del modelo (ver docs/04, sección 4.3.A)
EXCLUIR_POR_DEFECTO = [
    "id_contrato",
    "fecha_corte",
    "codigo_unidad",
    "fold",
    "semanas_historia",
    "cobertura_gps_14d",
]

EPS = 0.5  # suavizado para el WoE/IV cuando un grupo no tiene positivos o negativos


# ---------------------------------------------------------------------------
# Carga
# ---------------------------------------------------------------------------
def cargar(ruta: Path) -> pd.DataFrame:
    if ruta.suffix.lower() == ".parquet":
        return pd.read_parquet(ruta)
    return pd.read_csv(ruta, encoding="utf-8-sig")


def preparar(df: pd.DataFrame, target: str, excluir: list[str]) -> tuple[pd.DataFrame, list[str], list[str]]:
    """Valida el target y separa variables numéricas y categóricas."""
    if target not in df.columns:
        sys.exit(f"No encuentro la columna target '{target}'. Columnas: {list(df.columns)}")

    sin_target = df[target].isna().sum()
    if sin_target:
        print(f"⚠ {sin_target:,} filas sin target: se descartan del análisis.")
        df = df[df[target].notna()].copy()

    valores = set(pd.unique(df[target]))
    if not valores <= {0, 1, True, False}:
        sys.exit(f"El target debe ser 0/1. Valores encontrados: {sorted(valores)[:10]}")
    df[target] = df[target].astype(int)

    candidatas = [c for c in df.columns if c != target and c not in excluir]
    numericas, categoricas = [], []
    for c in candidatas:
        s = df[c]
        if pd.api.types.is_bool_dtype(s):
            df[c] = s.astype(float)
            numericas.append(c)
        elif pd.api.types.is_numeric_dtype(s):
            numericas.append(c)
        elif pd.api.types.is_datetime64_any_dtype(s):
            print(f"⚠ '{c}' es fecha: se ignora (las fechas no son variables; conviértela a días si la necesitas).")
        else:
            categoricas.append(c)
    return df, numericas, categoricas


# ---------------------------------------------------------------------------
# Métricas de una variable vs. el target
# ---------------------------------------------------------------------------
def auc_por_rangos(x: pd.Series, y: pd.Series) -> float:
    """AUC con la fórmula de Mann-Whitney (sin sklearn). Ignora vacíos."""
    m = x.notna()
    x, y = x[m], y[m]
    n1 = int(y.sum())
    n0 = len(y) - n1
    if n1 == 0 or n0 == 0:
        return np.nan
    rangos = x.rank(method="average")
    return float((rangos[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def agrupar_numerica(x: pd.Series, n_grupos: int) -> pd.Series:
    """Grupos por cuantiles; los vacíos quedan en su propio grupo 'VACIO'."""
    grupos = pd.Series("VACIO", index=x.index, dtype=object)
    m = x.notna()
    if m.sum() == 0:
        return grupos
    if x[m].nunique() <= n_grupos:
        grupos[m] = x[m].astype(str)
    else:
        cortes = pd.qcut(x[m], q=n_grupos, duplicates="drop")
        grupos[m] = cortes.astype(str)
    return grupos


def information_value(grupos: pd.Series, y: pd.Series) -> float:
    tabla = pd.crosstab(grupos, y)
    for col in (0, 1):
        if col not in tabla.columns:
            tabla[col] = 0
    buenos = tabla[0] + EPS
    malos = tabla[1] + EPS
    pct_b = buenos / buenos.sum()
    pct_m = malos / malos.sum()
    woe = np.log(pct_m / pct_b)
    return float(((pct_m - pct_b) * woe).sum())


def tasa_por_quintil(x: pd.Series, y: pd.Series, nombre: str) -> tuple[pd.DataFrame, float]:
    """% de atraso por quintil y qué tan ordenado sube/baja (Spearman de la curva)."""
    m = x.notna()
    if m.sum() == 0 or x[m].nunique() < 2:
        return pd.DataFrame(), np.nan
    if x[m].nunique() <= 5:
        q = x[m]
        etiquetas = q.astype(str)
    else:
        q = pd.qcut(x[m].rank(method="first"), q=5, labels=False)
        etiquetas = q.map(lambda i: f"Q{int(i) + 1}")
    t = (
        pd.DataFrame({"grupo": etiquetas, "orden": q, "valor": x[m], "y": y[m]})
        .groupby(["orden", "grupo"], observed=True)
        .agg(n=("y", "size"), tasa_atraso=("y", "mean"), valor_min=("valor", "min"), valor_max=("valor", "max"))
        .reset_index()
        .sort_values("orden")
    )
    t.insert(0, "variable", nombre)
    monotonia = t["orden"].rank().corr(t["tasa_atraso"].rank()) if len(t) >= 3 else np.nan
    return t.drop(columns="orden"), float(monotonia) if pd.notna(monotonia) else np.nan


def metricas_numerica(x: pd.Series, y: pd.Series, n_grupos: int) -> dict:
    m = x.notna()
    auc = auc_por_rangos(x, y)
    varia = m.sum() > 2 and x[m].nunique() > 1
    return {
        "tipo": "numerica",
        "pct_vacios": 1 - m.mean(),
        "n_unicos": x.nunique(),
        "corr_spearman": x[m].rank().corr(y[m]) if varia else np.nan,
        "corr_pearson": x[m].corr(y[m]) if varia else np.nan,
        "auc": auc,
        "auc_fuerza": max(auc, 1 - auc) if pd.notna(auc) else np.nan,
        "direccion": ("+" if auc > 0.5 else "-") if pd.notna(auc) else "",
        "iv": information_value(agrupar_numerica(x, n_grupos), y),
        "tasa_si_vacio": y[~m].mean() if (~m).any() else np.nan,
        "tasa_si_dato": y[m].mean() if m.any() else np.nan,
    }


def metricas_categorica(x: pd.Series, y: pd.Series, min_pct: float) -> dict:
    x = x.astype(object).where(x.notna(), "VACIO").astype(str)
    frec = x.value_counts(normalize=True)
    raras = frec[frec < min_pct].index
    x = x.where(~x.isin(raras), "OTRAS")
    # AUC usando la tasa de atraso de cada categoría (optimista: calculada en la misma muestra)
    codificada = x.map(y.groupby(x).mean())
    auc = auc_por_rangos(codificada, y)
    return {
        "tipo": "categorica",
        "pct_vacios": (x == "VACIO").mean(),
        "n_unicos": x.nunique(),
        "corr_spearman": np.nan,
        "corr_pearson": np.nan,
        "auc": auc,
        "auc_fuerza": max(auc, 1 - auc) if pd.notna(auc) else np.nan,
        "direccion": "cat",
        "iv": information_value(x, y),
        "tasa_si_vacio": y[x == "VACIO"].mean() if (x == "VACIO").any() else np.nan,
        "tasa_si_dato": y[x != "VACIO"].mean() if (x != "VACIO").any() else np.nan,
    }


# ---------------------------------------------------------------------------
# Estabilidad en el tiempo
# ---------------------------------------------------------------------------
def columna_periodo(df: pd.DataFrame, col: str | None, agrupar: str) -> pd.Series | None:
    if not col or col not in df.columns:
        return None
    s = df[col]
    if agrupar == "mes":
        fechas = pd.to_datetime(s, errors="coerce")
        if fechas.notna().mean() > 0.9:
            return fechas.dt.to_period("M").astype(str)
    return s.astype(str)


def estabilidad(df: pd.DataFrame, numericas: list[str], y: pd.Series, periodo: pd.Series,
                min_positivos: int) -> pd.DataFrame:
    filas = []
    for p, idx in periodo.groupby(periodo).groups.items():
        yp = y.loc[idx]
        if yp.sum() < min_positivos or (len(yp) - yp.sum()) < min_positivos:
            continue  # periodo con muy pocos casos: el AUC sería ruido
        for c in numericas:
            filas.append({"variable": c, "periodo": p, "n": len(yp), "positivos": int(yp.sum()),
                          "auc": auc_por_rangos(df.loc[idx, c], yp)})
    return pd.DataFrame(filas)


def resumir_estabilidad(est: pd.DataFrame, resumen: pd.DataFrame) -> pd.DataFrame:
    if est.empty:
        return pd.DataFrame(columns=["variable", "auc_min", "auc_max", "auc_desv", "pct_misma_direccion", "n_periodos"])
    direccion_global = resumen.set_index("variable")["direccion"]
    est = est.dropna(subset=["auc"]).copy()
    est["misma_dir"] = np.where(est["variable"].map(direccion_global) == "+", est["auc"] > 0.5, est["auc"] < 0.5)
    return (
        est.groupby("variable")
        .agg(auc_min=("auc", "min"), auc_max=("auc", "max"), auc_desv=("auc", "std"),
             pct_misma_direccion=("misma_dir", "mean"), n_periodos=("auc", "size"))
        .reset_index()
    )


# ---------------------------------------------------------------------------
# Redundancia entre variables
# ---------------------------------------------------------------------------
def eliminar_redundantes(df: pd.DataFrame, candidatas: list[str], resumen: pd.DataFrame,
                         umbral: float, proteger: set[str]) -> tuple[dict[str, str], pd.DataFrame, pd.DataFrame]:
    """Entre pares con |Spearman| >= umbral, se queda con la de mayor IV (las protegidas primero)."""
    if len(candidatas) < 2:
        return {}, pd.DataFrame(), pd.DataFrame()
    matriz = df[candidatas].corr(method="spearman", min_periods=30)

    pares = []
    for i, a in enumerate(candidatas):
        for b in candidatas[i + 1:]:
            r = matriz.loc[a, b]
            if pd.notna(r) and abs(r) >= umbral:
                pares.append({"variable_a": a, "variable_b": b, "corr_spearman": r})
    pares = pd.DataFrame(pares)

    iv = resumen.set_index("variable")["iv"]
    orden = sorted(candidatas, key=lambda c: (c not in proteger, -(iv.get(c, 0) or 0)))
    quedan: list[str] = []
    eliminadas: dict[str, str] = {}
    for c in orden:
        choque = next((k for k in quedan if pd.notna(matriz.loc[c, k]) and abs(matriz.loc[c, k]) >= umbral), None)
        if choque is None or c in proteger:
            quedan.append(c)
        else:
            eliminadas[c] = f"redundante con '{choque}' (|r|={abs(matriz.loc[c, choque]):.2f}, IV menor)"
    return eliminadas, pares, matriz


# ---------------------------------------------------------------------------
# Programa principal
# ---------------------------------------------------------------------------
def analizar(df: pd.DataFrame, args: argparse.Namespace) -> None:
    salida = Path(args.salida)
    salida.mkdir(parents=True, exist_ok=True)
    excluir = list(dict.fromkeys(EXCLUIR_POR_DEFECTO + (args.excluir or [])))
    proteger = set(args.proteger or [])

    df, numericas, categoricas = preparar(df, args.target, excluir)
    y = df[args.target]
    print(f"\n📊 {len(df):,} filas · {len(numericas)} numéricas · {len(categoricas)} categóricas · "
          f"tasa de atraso = {y.mean():.1%} ({int(y.sum()):,} positivos)\n")

    # 1-2. Métricas de cada variable
    filas, quintiles = [], []
    for c in numericas:
        met = metricas_numerica(df[c], y, args.grupos_iv)
        tq, mono = tasa_por_quintil(df[c], y, c)
        met["monotonia_quintiles"] = mono
        filas.append({"variable": c, **met})
        if not tq.empty:
            quintiles.append(tq)
    for c in categoricas:
        filas.append({"variable": c, **metricas_categorica(df[c], y, args.min_pct_categoria),
                      "monotonia_quintiles": np.nan})
    resumen = pd.DataFrame(filas)

    # 5. Estabilidad en el tiempo
    periodo = columna_periodo(df, args.periodo, args.agrupar_periodo)
    est_detalle = pd.DataFrame()
    if periodo is not None:
        est_detalle = estabilidad(df, numericas, y, periodo, args.min_positivos_periodo)
        resumen = resumen.merge(resumir_estabilidad(est_detalle, resumen), on="variable", how="left")
    else:
        print(f"ℹ Sin columna de periodo ('{args.periodo}'): se omite el análisis de estabilidad.")
        resumen["pct_misma_direccion"] = np.nan

    # 1, 3, 4. Reglas de eliminación
    decision, motivo, sospechas = {}, {}, {}
    for _, r in resumen.iterrows():
        v = r["variable"]
        razones = []
        if r["n_unicos"] <= 1:
            razones.append("constante")
        if r["pct_vacios"] > args.max_vacios:
            razones.append(f"casi vacía ({r['pct_vacios']:.0%} vacíos)")
        auc_f = r["auc_fuerza"] if pd.notna(r["auc_fuerza"]) else 0.5
        if auc_f >= args.fuga_auc_eliminar:
            razones.append(f"⚠ FUGA DE FUTURO casi segura (AUC={auc_f:.2f}, IV={r['iv']:.2f})")
        elif auc_f >= args.fuga_auc or r["iv"] >= args.fuga_iv:
            sospechas[v] = (f"⚠ posible FUGA DE FUTURO (AUC={auc_f:.2f}, IV={r['iv']:.2f}): "
                            "revisar que solo use datos anteriores al corte")
        if r["iv"] < args.iv_min and (pd.isna(r["auc_fuerza"]) or r["auc_fuerza"] < args.auc_min):
            razones.append(f"sin poder predictivo (IV={r['iv']:.3f}, AUC={r['auc_fuerza']:.2f})")
        if razones and v not in proteger:
            decision[v], motivo[v] = "ELIMINAR", "; ".join(razones)
        else:
            decision[v] = "MANTENER"
            notas = list(razones) + ([sospechas[v]] if v in sospechas else [])
            if pd.notna(r.get("pct_misma_direccion")) and r["pct_misma_direccion"] < args.min_estabilidad:
                notas.append(f"inestable: misma dirección solo en {r['pct_misma_direccion']:.0%} de periodos")
            if pd.notna(r["tasa_si_vacio"]) and pd.notna(r["tasa_si_dato"]) and r["pct_vacios"] > 0.01:
                if abs(r["tasa_si_vacio"] - r["tasa_si_dato"]) > 0.5 * max(y.mean(), 1e-9):
                    notas.append("los vacíos tienen otra tasa de atraso: el 'vacío' informa (no imputar con 0)")
            if v in proteger and razones:
                notas.insert(0, "protegida")
            motivo[v] = "; ".join(notas) if notas else "ok"
            if v not in proteger and any(("inestable" in n) or ("posible FUGA" in n) for n in notas):
                decision[v] = "REVISAR"

    # 6. Redundancia (solo entre numéricas que siguen vivas)
    vivas = [c for c in numericas if decision[c] != "ELIMINAR"]
    redundantes, pares, matriz = eliminar_redundantes(df, vivas, resumen, args.umbral_corr, proteger)
    for v, m in redundantes.items():
        decision[v], motivo[v] = "ELIMINAR", m

    resumen["decision"] = resumen["variable"].map(decision)
    resumen["motivo"] = resumen["variable"].map(motivo)
    orden_decision = {"MANTENER": 0, "REVISAR": 1, "ELIMINAR": 2}
    resumen = resumen.assign(_o=resumen["decision"].map(orden_decision)).sort_values(
        ["_o", "iv"], ascending=[True, False]).drop(columns="_o")
    seleccionadas = resumen.loc[resumen["decision"] != "ELIMINAR", "variable"].tolist()

    # Guardar
    resumen.to_csv(salida / "resumen_variables.csv", index=False, encoding="utf-8-sig")
    if quintiles:
        pd.concat(quintiles).to_csv(salida / "tasa_por_quintil.csv", index=False, encoding="utf-8-sig")
    if not est_detalle.empty:
        est_detalle.to_csv(salida / "estabilidad_por_periodo.csv", index=False, encoding="utf-8-sig")
    if not pares.empty:
        pares.to_csv(salida / "pares_correlacionados.csv", index=False, encoding="utf-8-sig")
    if not matriz.empty:
        matriz.to_csv(salida / "matriz_correlacion.csv", encoding="utf-8-sig")
    (salida / "variables_seleccionadas.txt").write_text("\n".join(seleccionadas) + "\n", encoding="utf-8")
    escribir_reporte(salida / "reporte.md", resumen, y, args)
    if args.guardar_tabla:
        llaves = [c for c in excluir if c in df.columns]
        df[llaves + seleccionadas + [args.target]].to_csv(
            salida / "tabla_filtrada.csv", index=False, encoding="utf-8-sig")

    # Consola
    pd.set_option("display.width", 160)
    cols = ["variable", "decision", "iv", "auc_fuerza", "direccion", "corr_spearman", "pct_vacios", "motivo"]
    print(resumen[cols].to_string(index=False, float_format=lambda v: f"{v:.3f}", max_colwidth=70))
    print(f"\n✔ Quedan {len(seleccionadas)} de {len(resumen)} variables. Reportes en: {salida}")


def escribir_reporte(ruta: Path, resumen: pd.DataFrame, y: pd.Series, args: argparse.Namespace) -> None:
    def tabla(df: pd.DataFrame) -> str:
        if df.empty:
            return "_(ninguna)_\n"
        cols = ["variable", "iv", "auc_fuerza", "direccion", "pct_vacios", "motivo"]
        lineas = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
        for _, r in df[cols].iterrows():
            lineas.append("| " + " | ".join(
                f"{r[c]:.3f}" if isinstance(r[c], float) else str(r[c]) for c in cols) + " |")
        return "\n".join(lineas) + "\n"

    fuga = resumen[resumen["motivo"].str.contains("FUGA", na=False)]
    texto = [
        "# Reporte de correlación con el target\n",
        f"- Filas: {len(y):,} · Tasa de atraso: {y.mean():.1%}",
        f"- Umbrales: fuga segura AUC ≥ {args.fuga_auc_eliminar} · sospecha AUC ≥ {args.fuga_auc} o IV ≥ {args.fuga_iv} · sin poder IV < {args.iv_min} y AUC < {args.auc_min}"
        f" · redundancia |r| ≥ {args.umbral_corr} · vacíos > {args.max_vacios:.0%}\n",
        "## ⚠ Posible fuga de futuro (revisar SIEMPRE a mano)\n", tabla(fuga),
        "## ✅ Se mantienen\n", tabla(resumen[resumen["decision"] == "MANTENER"]),
        "## 🔎 Revisar\n", tabla(resumen[resumen["decision"] == "REVISAR"]),
        "## ❌ Se eliminan\n", tabla(resumen[resumen["decision"] == "ELIMINAR"]),
        "\n> Guía IV: < 0.02 no sirve · 0.02–0.1 débil · 0.1–0.3 media · 0.3–0.5 fuerte · > 0.5 sospechosa.",
        "> AUC individual: 0.5 = no separa · 0.55–0.65 útil · > 0.85 sospechosa de fuga.",
    ]
    ruta.write_text("\n".join(texto) + "\n", encoding="utf-8")


# ---------------------------------------------------------------------------
# Datos sintéticos para probar el script (NO son datos reales)
# ---------------------------------------------------------------------------
def datos_demo(n_contratos: int = 400, n_cortes: int = 16, semilla: int = 7) -> pd.DataFrame:
    rng = np.random.default_rng(semilla)
    cortes = pd.date_range("2026-05-04", periods=n_cortes, freq="7D")
    n = n_contratos * n_cortes
    df = pd.DataFrame({
        "id_contrato": np.repeat([f"C{i:04d}" for i in range(n_contratos)], n_cortes),
        "fecha_corte": np.tile(cortes, n_contratos),
    })
    df["producto"] = rng.choice(["A", "B", "C"], n, p=[0.5, 0.3, 0.2])
    df["atraso_actual"] = rng.choice([0, 0, 0, 0, 2, 5, 9, 15], n)
    df["max_atraso_8s"] = df["atraso_actual"] + rng.integers(0, 6, n)
    df["dias_a_vencimiento"] = rng.integers(0, 15, n)
    df["ratio_km_7d_vs_base"] = np.clip(rng.normal(1.0, 0.3, n), 0, 2.5)
    df["km_dia_14d"] = np.clip(rng.normal(160, 50, n) * df["ratio_km_7d_vs_base"], 0, None)
    df["horas_mov_dia_14d"] = df["km_dia_14d"] / 22 + rng.normal(0, 0.3, n)  # casi copia de km → redundante
    df["pct_horas_sin_senal_7d"] = np.clip(rng.beta(1, 8, n), 0, 1)
    df["ruido_aleatorio"] = rng.normal(0, 1, n)  # no sirve
    df["constante"] = 1  # no sirve
    logit = (-3.2 + 0.12 * df["atraso_actual"] + 0.05 * df["max_atraso_8s"] - 0.06 * df["dias_a_vencimiento"]
             - 1.8 * (df["ratio_km_7d_vs_base"] - 1) + 2.5 * df["pct_horas_sin_senal_7d"]
             + df["producto"].map({"A": 0, "B": 0.3, "C": 0.6}))
    df["y"] = (rng.random(n) < 1 / (1 + np.exp(-logit))).astype(int)
    df["max_atraso_proximas_2s"] = df["y"] * rng.integers(7, 20, n) + (1 - df["y"]) * rng.integers(0, 4, n)  # FUGA
    df.loc[rng.random(n) < 0.15, "ratio_km_7d_vs_base"] = np.nan  # huecos sin señal
    return df


def main() -> None:
    p = argparse.ArgumentParser(description="Correlación de variables con el target y eliminación de las que sobran.")
    p.add_argument("tabla", nargs="?", help="Tabla FOTO (.csv o .parquet)")
    p.add_argument("--target", default="y", help="Columna target 0/1 (por defecto: y)")
    p.add_argument("--excluir", nargs="*", help="Columnas extra que no son variables (además de las de control)")
    p.add_argument("--proteger", nargs="*", help="Variables que nunca se eliminan automáticamente")
    p.add_argument("--periodo", default="fecha_corte", help="Columna para medir estabilidad (por defecto: fecha_corte)")
    p.add_argument("--agrupar-periodo", choices=["mes", "corte"], default="mes",
                   help="Agrupar la estabilidad por mes o por cada fecha de corte")
    p.add_argument("--umbral-corr", type=float, default=0.90, help="|Spearman| entre variables para considerarlas redundantes")
    p.add_argument("--fuga-auc", type=float, default=0.85, help="AUC individual desde el cual se sospecha fuga (→ REVISAR)")
    p.add_argument("--fuga-auc-eliminar", type=float, default=0.95,
                   help="AUC individual desde el cual se elimina por fuga casi segura")
    p.add_argument("--fuga-iv", type=float, default=0.50, help="IV desde el cual se sospecha fuga (→ REVISAR)")
    p.add_argument("--iv-min", type=float, default=0.02, help="IV mínimo para considerar que la variable sirve")
    p.add_argument("--auc-min", type=float, default=0.53, help="AUC individual mínimo para considerar que sirve")
    p.add_argument("--max-vacios", type=float, default=0.95, help="Proporción máxima de vacíos permitida")
    p.add_argument("--min-estabilidad", type=float, default=0.60,
                   help="Mínimo de periodos con la misma dirección; si no, se marca REVISAR")
    p.add_argument("--min-positivos-periodo", type=int, default=10, help="Positivos/negativos mínimos para usar un periodo")
    p.add_argument("--grupos-iv", type=int, default=10, help="Número de grupos (cuantiles) para el IV")
    p.add_argument("--min-pct-categoria", type=float, default=0.01, help="Categorías más raras que esto se juntan en OTRAS")
    p.add_argument("--salida", default=str(SALIDA_POR_DEFECTO), help="Carpeta de reportes")
    p.add_argument("--guardar-tabla", action="store_true", help="Guardar la tabla solo con las variables que quedan")
    p.add_argument("--demo", action="store_true", help="Probar con datos sintéticos")
    args = p.parse_args()

    if args.demo:
        print("🧪 Modo demo: datos sintéticos (no son datos de Millennium).")
        df = datos_demo()
    elif args.tabla:
        ruta = Path(args.tabla)
        if not ruta.exists():
            sys.exit(f"No encuentro el archivo: {ruta}")
        df = cargar(ruta)
    else:
        p.error("Indica la ruta de la tabla FOTO o usa --demo")
    analizar(df, args)


if __name__ == "__main__":
    main()
