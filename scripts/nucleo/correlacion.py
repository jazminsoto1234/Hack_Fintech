"""Relación de cada variable con y: AUC, IV, quintiles, estabilidad, fuga y redundancia (docs/06)."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

EPS = 0.5  # suavizado del WoE/IV cuando un grupo no tiene positivos o negativos


@dataclass
class Opciones:
    target: str = "y"
    excluir: list[str] = field(default_factory=lambda: [
        "codigo_cliente", "id_contrato", "fecha_corte", "codigo_unidad", "fold", "semanas_historia", "n_cuotas_ventana",
        "cobertura_gps_14d"])
    proteger: list[str] = field(default_factory=list)
    periodo: str = "fecha_corte"
    agrupar_periodo: str = "corte"  # "corte" o "mes"
    umbral_corr: float = 0.90
    fuga_auc: float = 0.85
    fuga_auc_eliminar: float = 0.95
    fuga_iv: float = 0.50
    iv_min: float = 0.02
    auc_min: float = 0.53
    max_vacios: float = 0.95
    min_estabilidad: float = 0.60
    min_positivos_periodo: int = 10
    grupos_iv: int = 10
    min_pct_categoria: float = 0.01
    guardar_tabla: bool = False


# --- Preparación -----------------------------------------------------------
def preparar(df: pd.DataFrame, target: str, excluir: list[str]) -> tuple[pd.DataFrame, list[str], list[str]]:
    """Quita filas sin target y separa variables numéricas y categóricas."""
    if target not in df.columns:
        raise SystemExit(f"No encuentro la columna target '{target}'. Columnas: {list(df.columns)}")
    if df[target].isna().any():
        print(f"⚠ {df[target].isna().sum():,} filas sin target: se descartan del análisis.")
        df = df[df[target].notna()].copy()
    valores = set(pd.unique(df[target]))
    if not valores <= {0, 1, True, False}:
        raise SystemExit(f"El target debe ser 0/1. Valores encontrados: {sorted(valores)[:10]}")
    df[target] = df[target].astype(int)

    numericas, categoricas = [], []
    for c in [c for c in df.columns if c != target and c not in excluir]:
        s = df[c]
        if pd.api.types.is_bool_dtype(s):
            df[c] = s.astype(float)
            numericas.append(c)
        elif pd.api.types.is_numeric_dtype(s):
            numericas.append(c)
        elif pd.api.types.is_datetime64_any_dtype(s):
            print(f"⚠ '{c}' es fecha: se ignora.")
        else:
            categoricas.append(c)
    return df, numericas, categoricas


# --- Métricas de una variable ----------------------------------------------
def auc_por_rangos(x: pd.Series, y: pd.Series) -> float:
    """AUC por Mann-Whitney, ignorando vacíos."""
    m = x.notna()
    x, y = x[m], y[m]
    n1 = int(y.sum())
    n0 = len(y) - n1
    if n1 == 0 or n0 == 0:
        return np.nan
    return float((x.rank(method="average")[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def agrupar_numerica(x: pd.Series, n_grupos: int) -> pd.Series:
    grupos = pd.Series("VACIO", index=x.index, dtype=object)
    m = x.notna()
    if m.sum() == 0:
        return grupos
    grupos[m] = (x[m].astype(str) if x[m].nunique() <= n_grupos
                 else pd.qcut(x[m], q=n_grupos, duplicates="drop").astype(str))
    return grupos


def information_value(grupos: pd.Series, y: pd.Series) -> float:
    tabla = pd.crosstab(grupos, y)
    for col in (0, 1):
        if col not in tabla.columns:
            tabla[col] = 0
    pct_b = (tabla[0] + EPS) / (tabla[0] + EPS).sum()
    pct_m = (tabla[1] + EPS) / (tabla[1] + EPS).sum()
    return float(((pct_m - pct_b) * np.log(pct_m / pct_b)).sum())


def tasa_por_quintil(x: pd.Series, y: pd.Series, nombre: str) -> tuple[pd.DataFrame, float]:
    """% de atraso por quintil y qué tan ordenado sube o baja."""
    m = x.notna()
    if m.sum() == 0 or x[m].nunique() < 2:
        return pd.DataFrame(), np.nan
    if x[m].nunique() <= 5:
        q, etiquetas = x[m], x[m].astype(str)
    else:
        q = pd.qcut(x[m].rank(method="first"), q=5, labels=False)
        etiquetas = q.map(lambda i: f"Q{int(i) + 1}")
    t = (pd.DataFrame({"grupo": etiquetas, "orden": q, "valor": x[m], "y": y[m]})
         .groupby(["orden", "grupo"], observed=True)
         .agg(n=("y", "size"), tasa_atraso=("y", "mean"), valor_min=("valor", "min"), valor_max=("valor", "max"))
         .reset_index().sort_values("orden"))
    t.insert(0, "variable", nombre)
    mono = t["orden"].rank().corr(t["tasa_atraso"].rank()) if len(t) >= 3 else np.nan
    return t.drop(columns="orden"), float(mono) if pd.notna(mono) else np.nan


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
    x = x.where(~x.isin(frec[frec < min_pct].index), "OTRAS")
    auc = auc_por_rangos(x.map(y.groupby(x).mean()), y)  # optimista: misma muestra
    vacio = x == "VACIO"
    return {
        "tipo": "categorica",
        "pct_vacios": vacio.mean(),
        "n_unicos": x.nunique(),
        "corr_spearman": np.nan,
        "corr_pearson": np.nan,
        "auc": auc,
        "auc_fuerza": max(auc, 1 - auc) if pd.notna(auc) else np.nan,
        "direccion": "cat",
        "iv": information_value(x, y),
        "tasa_si_vacio": y[vacio].mean() if vacio.any() else np.nan,
        "tasa_si_dato": y[~vacio].mean() if (~vacio).any() else np.nan,
    }


# --- Estabilidad en el tiempo ----------------------------------------------
def columna_periodo(df: pd.DataFrame, col: str | None, agrupar: str) -> pd.Series | None:
    if not col or col not in df.columns:
        return None
    if agrupar == "mes":
        fechas = pd.to_datetime(df[col], errors="coerce")
        if fechas.notna().mean() > 0.9:
            return fechas.dt.to_period("M").astype(str)
    return df[col].astype(str)


def estabilidad(df: pd.DataFrame, numericas: list[str], y: pd.Series, periodo: pd.Series,
                min_positivos: int) -> pd.DataFrame:
    filas = []
    for p, idx in periodo.groupby(periodo).groups.items():
        yp = y.loc[idx]
        if yp.sum() < min_positivos or (len(yp) - yp.sum()) < min_positivos:
            continue  # muy pocos casos: el AUC sería ruido
        for c in numericas:
            filas.append({"variable": c, "periodo": p, "n": len(yp), "positivos": int(yp.sum()),
                          "auc": auc_por_rangos(df.loc[idx, c], yp)})
    return pd.DataFrame(filas)


def resumir_estabilidad(est: pd.DataFrame, resumen: pd.DataFrame) -> pd.DataFrame:
    if est.empty:
        return pd.DataFrame(columns=["variable", "auc_min", "auc_max", "auc_desv", "pct_misma_direccion", "n_periodos"])
    direccion = resumen.set_index("variable")["direccion"]
    est = est.dropna(subset=["auc"]).copy()
    est["misma_dir"] = np.where(est["variable"].map(direccion) == "+", est["auc"] > 0.5, est["auc"] < 0.5)
    return (est.groupby("variable")
            .agg(auc_min=("auc", "min"), auc_max=("auc", "max"), auc_desv=("auc", "std"),
                 pct_misma_direccion=("misma_dir", "mean"), n_periodos=("auc", "size"))
            .reset_index())


# --- Redundancia -----------------------------------------------------------
def eliminar_redundantes(df: pd.DataFrame, candidatas: list[str], resumen: pd.DataFrame,
                         umbral: float, proteger: set[str]) -> tuple[dict[str, str], pd.DataFrame, pd.DataFrame]:
    """Entre pares con |Spearman| >= umbral se queda la de mayor IV (protegidas primero)."""
    if len(candidatas) < 2:
        return {}, pd.DataFrame(), pd.DataFrame()
    matriz = df[candidatas].corr(method="spearman", min_periods=30)
    pares = pd.DataFrame([{"variable_a": a, "variable_b": b, "corr_spearman": matriz.loc[a, b]}
                          for i, a in enumerate(candidatas) for b in candidatas[i + 1:]
                          if pd.notna(matriz.loc[a, b]) and abs(matriz.loc[a, b]) >= umbral])

    iv = resumen.set_index("variable")["iv"]
    quedan, eliminadas = [], {}
    for c in sorted(candidatas, key=lambda c: (c not in proteger, -(iv.get(c, 0) or 0))):
        choque = next((k for k in quedan if pd.notna(matriz.loc[c, k]) and abs(matriz.loc[c, k]) >= umbral), None)
        if choque is None or c in proteger:
            quedan.append(c)
        else:
            eliminadas[c] = f"redundante con '{choque}' (|r|={abs(matriz.loc[c, choque]):.2f}, IV menor)"
    return eliminadas, pares, matriz


# --- Decisión por variable -------------------------------------------------
def decidir(resumen: pd.DataFrame, y: pd.Series, op: Opciones) -> tuple[dict, dict]:
    """MANTENER / REVISAR / ELIMINAR según calidad, fuga, poder y estabilidad."""
    proteger = set(op.proteger)
    decision, motivo = {}, {}
    for _, r in resumen.iterrows():
        v, razones, sospecha = r["variable"], [], None
        if r["n_unicos"] <= 1:
            razones.append("constante")
        if r["pct_vacios"] > op.max_vacios:
            razones.append(f"casi vacía ({r['pct_vacios']:.0%} vacíos)")
        auc_f = r["auc_fuerza"] if pd.notna(r["auc_fuerza"]) else 0.5
        if auc_f >= op.fuga_auc_eliminar:
            razones.append(f"⚠ FUGA DE FUTURO casi segura (AUC={auc_f:.2f}, IV={r['iv']:.2f})")
        elif auc_f >= op.fuga_auc or r["iv"] >= op.fuga_iv:
            sospecha = (f"⚠ posible FUGA DE FUTURO (AUC={auc_f:.2f}, IV={r['iv']:.2f}): "
                        "revisar que solo use datos anteriores al corte")
        if r["iv"] < op.iv_min and (pd.isna(r["auc_fuerza"]) or r["auc_fuerza"] < op.auc_min):
            razones.append(f"sin poder predictivo (IV={r['iv']:.3f}, AUC={r['auc_fuerza']:.2f})")

        if razones and v not in proteger:
            decision[v], motivo[v] = "ELIMINAR", "; ".join(razones)
            continue
        notas = razones + ([sospecha] if sospecha else [])
        if pd.notna(r.get("pct_misma_direccion")) and r["pct_misma_direccion"] < op.min_estabilidad:
            notas.append(f"inestable: misma dirección solo en {r['pct_misma_direccion']:.0%} de periodos")
        if pd.notna(r["tasa_si_vacio"]) and pd.notna(r["tasa_si_dato"]) and r["pct_vacios"] > 0.01:
            if abs(r["tasa_si_vacio"] - r["tasa_si_dato"]) > 0.5 * max(y.mean(), 1e-9):
                notas.append("los vacíos tienen otra tasa de atraso: el 'vacío' informa (no imputar con 0)")
        if v in proteger and razones:
            notas.insert(0, "protegida")
        motivo[v] = "; ".join(notas) if notas else "ok"
        revisar = v not in proteger and any(("inestable" in n) or ("posible FUGA" in n) for n in notas)
        decision[v] = "REVISAR" if revisar else "MANTENER"
    return decision, motivo


# --- Análisis completo -----------------------------------------------------
def analizar(df: pd.DataFrame, op: Opciones, salida: Path) -> pd.DataFrame:
    salida.mkdir(parents=True, exist_ok=True)
    df, numericas, categoricas = preparar(df, op.target, op.excluir)
    y = df[op.target]
    print(f"\n📊 {len(df):,} filas · {len(numericas)} numéricas · {len(categoricas)} categóricas · "
          f"tasa de atraso = {y.mean():.1%} ({int(y.sum()):,} positivos)\n")

    filas, quintiles = [], []
    for c in numericas:
        tq, mono = tasa_por_quintil(df[c], y, c)
        filas.append({"variable": c, **metricas_numerica(df[c], y, op.grupos_iv), "monotonia_quintiles": mono})
        if not tq.empty:
            quintiles.append(tq)
    for c in categoricas:
        filas.append({"variable": c, **metricas_categorica(df[c], y, op.min_pct_categoria),
                      "monotonia_quintiles": np.nan})
    resumen = pd.DataFrame(filas)

    periodo = columna_periodo(df, op.periodo, op.agrupar_periodo)
    est = pd.DataFrame()
    if periodo is not None:
        est = estabilidad(df, numericas, y, periodo, op.min_positivos_periodo)
        resumen = resumen.merge(resumir_estabilidad(est, resumen), on="variable", how="left")
    else:
        print(f"ℹ Sin columna de periodo ('{op.periodo}'): se omite la estabilidad.")
        resumen["pct_misma_direccion"] = np.nan

    decision, motivo = decidir(resumen, y, op)
    vivas = [c for c in numericas if decision[c] != "ELIMINAR"]
    redundantes, pares, matriz = eliminar_redundantes(df, vivas, resumen, op.umbral_corr, set(op.proteger))
    for v, m in redundantes.items():
        decision[v], motivo[v] = "ELIMINAR", m

    resumen["decision"] = resumen["variable"].map(decision)
    resumen["motivo"] = resumen["variable"].map(motivo)
    orden = {"MANTENER": 0, "REVISAR": 1, "ELIMINAR": 2}
    resumen = (resumen.assign(_o=resumen["decision"].map(orden))
               .sort_values(["_o", "iv"], ascending=[True, False]).drop(columns="_o"))
    seleccionadas = resumen.loc[resumen["decision"] != "ELIMINAR", "variable"].tolist()

    _guardar(salida, resumen, quintiles, est, pares, matriz, seleccionadas, y, op)
    if op.guardar_tabla:
        llaves = [c for c in op.excluir if c in df.columns]
        df[llaves + seleccionadas + [op.target]].to_csv(salida / "tabla_filtrada.csv", index=False,
                                                        encoding="utf-8-sig")
    return resumen


def _guardar(salida, resumen, quintiles, est, pares, matriz, seleccionadas, y, op) -> None:
    resumen.to_csv(salida / "resumen_variables.csv", index=False, encoding="utf-8-sig")
    if quintiles:
        pd.concat(quintiles).to_csv(salida / "tasa_por_quintil.csv", index=False, encoding="utf-8-sig")
    if not est.empty:
        est.to_csv(salida / "estabilidad_por_periodo.csv", index=False, encoding="utf-8-sig")
    if not pares.empty:
        pares.to_csv(salida / "pares_correlacionados.csv", index=False, encoding="utf-8-sig")
    if not matriz.empty:
        matriz.to_csv(salida / "matriz_correlacion.csv", encoding="utf-8-sig")
    (salida / "variables_seleccionadas.txt").write_text("\n".join(seleccionadas) + "\n", encoding="utf-8")
    _reporte_md(salida / "reporte.md", resumen, y, op)


def _reporte_md(ruta: Path, resumen: pd.DataFrame, y: pd.Series, op: Opciones) -> None:
    def tabla(df: pd.DataFrame) -> str:
        if df.empty:
            return "_(ninguna)_\n"
        cols = ["variable", "iv", "auc_fuerza", "direccion", "pct_vacios", "motivo"]
        lineas = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
        for _, r in df[cols].iterrows():
            lineas.append("| " + " | ".join(f"{r[c]:.3f}" if isinstance(r[c], float) else str(r[c])
                                            for c in cols) + " |")
        return "\n".join(lineas) + "\n"

    texto = [
        "# Reporte de correlación con el target\n",
        f"- Filas: {len(y):,} · Tasa de atraso: {y.mean():.1%}",
        f"- Umbrales: fuga segura AUC ≥ {op.fuga_auc_eliminar} · sospecha AUC ≥ {op.fuga_auc} o IV ≥ {op.fuga_iv}"
        f" · sin poder IV < {op.iv_min} y AUC < {op.auc_min} · redundancia |r| ≥ {op.umbral_corr}"
        f" · vacíos > {op.max_vacios:.0%}\n",
        "## ⚠ Posible fuga de futuro (revisar SIEMPRE a mano)\n",
        tabla(resumen[resumen["motivo"].str.contains("FUGA", na=False)]),
        "## ✅ Se mantienen\n", tabla(resumen[resumen["decision"] == "MANTENER"]),
        "## 🔎 Revisar\n", tabla(resumen[resumen["decision"] == "REVISAR"]),
        "## ❌ Se eliminan\n", tabla(resumen[resumen["decision"] == "ELIMINAR"]),
        "\n> Guía IV: < 0.02 no sirve · 0.02–0.1 débil · 0.1–0.3 media · 0.3–0.5 fuerte · > 0.5 sospechosa.",
        "> AUC individual: 0.5 = no separa · 0.55–0.65 útil · > 0.85 sospechosa de fuga.",
    ]
    ruta.write_text("\n".join(texto) + "\n", encoding="utf-8")


# --- Datos sintéticos para probar (NO son datos reales) --------------------
def datos_demo(n_contratos: int = 400, n_cortes: int = 16, semilla: int = 7) -> pd.DataFrame:
    rng = np.random.default_rng(semilla)
    cortes = pd.date_range("2026-05-04", periods=n_cortes, freq="7D")
    n = n_contratos * n_cortes
    df = pd.DataFrame({"id_contrato": np.repeat([f"C{i:04d}" for i in range(n_contratos)], n_cortes),
                       "fecha_corte": np.tile(cortes, n_contratos)})
    df["producto"] = rng.choice(["A", "B", "C"], n, p=[0.5, 0.3, 0.2])
    df["atraso_actual"] = rng.choice([0, 0, 0, 0, 2, 5, 9, 15], n)
    df["max_atraso_8s"] = df["atraso_actual"] + rng.integers(0, 6, n)
    df["dias_a_vencimiento"] = rng.integers(0, 15, n)
    df["ratio_km_7d_vs_base"] = np.clip(rng.normal(1.0, 0.3, n), 0, 2.5)
    df["km_dia_14d"] = np.clip(rng.normal(160, 50, n) * df["ratio_km_7d_vs_base"], 0, None)
    df["horas_mov_dia_14d"] = df["km_dia_14d"] / 22 + rng.normal(0, 0.3, n)  # casi copia de km
    df["pct_horas_sin_senal_7d"] = np.clip(rng.beta(1, 8, n), 0, 1)
    df["ruido_aleatorio"] = rng.normal(0, 1, n)
    df["constante"] = 1
    logit = (-3.2 + 0.12 * df["atraso_actual"] + 0.05 * df["max_atraso_8s"] - 0.06 * df["dias_a_vencimiento"]
             - 1.8 * (df["ratio_km_7d_vs_base"] - 1) + 2.5 * df["pct_horas_sin_senal_7d"]
             + df["producto"].map({"A": 0, "B": 0.3, "C": 0.6}))
    df["y"] = (rng.random(n) < 1 / (1 + np.exp(-logit))).astype(int)
    df["max_atraso_proximas_2s"] = df["y"] * rng.integers(7, 20, n) + (1 - df["y"]) * rng.integers(0, 4, n)  # fuga
    df.loc[rng.random(n) < 0.15, "ratio_km_7d_vs_base"] = np.nan
    return df
