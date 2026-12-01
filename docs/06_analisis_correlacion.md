# 6. Script `scripts/3_analizar_correlacion.py`

Analiza cada variable de la **tabla FOTO** contra el target `y` y elimina las que sobran, antes de entrenar. Automatiza la **Prueba 2** y los pasos 1, 2, 3 y 5 de la sección 4.4 del [doc 04](04_variables_y_tablas.md).

## Qué necesita
Un `.csv` con **una fila por contrato × `fecha_corte`**, la columna target `y` (0/1) y las variables. Por defecto lee `data/tabla_pagos.csv` (paso 2) y escribe en `data/reportes/correlacion/`.

Las columnas de control **no se analizan** (no son variables): `codigo_cliente`, `id_contrato`, `fecha_corte`, `codigo_unidad`, `fold`, `semanas_historia`, `cobertura_gps_14d`. Se pueden agregar más con `--excluir`. La estabilidad se mide por **fecha de corte** (`--agrupar-periodo mes` para agrupar por mes).

La lógica está en `scripts/nucleo/correlacion.py` (umbrales en la clase `Opciones`).

```powershell
.\.venv\Scripts\python.exe scripts/3_analizar_correlacion.py                    # caso normal (tabla_pagos)
.\.venv\Scripts\python.exe scripts/3_analizar_correlacion.py --demo             # probar con datos sintéticos
.\.venv\Scripts\python.exe scripts/3_analizar_correlacion.py --proteger atraso_actual
.\.venv\Scripts\python.exe scripts/3_analizar_correlacion.py --umbral-corr 0.85 --guardar-tabla
```

## Qué hace, paso a paso

| Paso | Qué mide | Regla | Decisión |
|---|---|---|---|
| 1. Calidad | Valores únicos y % vacíos | Constante, o más de 95 % vacíos | ❌ ELIMINAR |
| 2. Relación con `y` | Spearman, Pearson, **AUC individual**, **IV**, % de atraso por quintil, tasa si está vacía | — | (información) |
| 3a. Fuga segura | AUC individual | ≥ 0.95 (casi perfecta = está viendo el futuro) | ❌ ELIMINAR |
| 3b. Fuga sospechosa | AUC o IV | AUC ≥ 0.85 o IV ≥ 0.5 | 🔎 REVISAR a mano |
| 4. Sin poder | IV y AUC | IV < 0.02 **y** AUC < 0.53 | ❌ ELIMINAR |
| 5. Estabilidad | AUC por mes (o por corte) | Misma dirección en < 60 % de los periodos | 🔎 REVISAR |
| 6. Redundancia | Spearman entre variables | \|r\| ≥ 0.90 → se queda la de **mayor IV** | ❌ ELIMINAR la otra |

Notas:
- **Las sospechosas de fuga no se borran solas.** Variables de pagos como `atraso_actual` pueden ser legítimamente fuertes (por ejemplo, si un contrato ya lleva 15 días de atraso, casi seguro seguirá con 7+). Revisen que usen solo datos de antes del corte y decidan.
- **`--proteger`** evita que una variable se elimine automáticamente, por ejemplo si la necesitan para explicar el motivo a cobranzas.
- Si una variable **vacía** tiene una tasa de atraso muy distinta a la llena, el reporte lo avisa: el vacío informa algo (típico de "sin señal") y **no** se debe rellenar con 0.
- En categóricas (como `producto`), el AUC es optimista porque usa la tasa de cada categoría calculada en la misma muestra.

## Qué entrega
Por defecto en `data/reportes/correlacion/` (carpeta **ignorada por git**, porque viene de datos confidenciales):

| Archivo | Contenido |
|---|---|
| `resumen_variables.csv` | Una fila por variable: métricas, decisión y motivo |
| `reporte.md` | Resumen legible: fuga, se mantienen, revisar, se eliminan |
| `tasa_por_quintil.csv` | % de atraso por quintil de cada variable (para graficar la Prueba 2) |
| `estabilidad_por_periodo.csv` | AUC de cada variable en cada mes |
| `pares_correlacionados.csv` | Pares con \|r\| ≥ umbral |
| `matriz_correlacion.csv` | Matriz de Spearman entre variables |
| `variables_seleccionadas.txt` | **Lista final para entrenar** |
| `tabla_filtrada.csv` | Solo con `--guardar-tabla`: tabla con llaves + variables que quedan + `y` |

## Cómo leer los números
| Métrica | Guía |
|---|---|
| **IV** | < 0.02 no sirve · 0.02–0.1 débil · 0.1–0.3 media · 0.3–0.5 fuerte · > 0.5 sospechosa |
| **AUC individual** | 0.5 = no separa · 0.55–0.65 útil · > 0.85 sospechosa · ≥ 0.95 fuga casi segura |
| **dirección** | `+` = más valor → más atraso · `-` = más valor → menos atraso |
| **monotonia_quintiles** | Cerca de +1 o −1 = sube o baja ordenado (bueno) · cerca de 0 = sin patrón |

## Resultado con `--demo` (datos sintéticos, sirve de referencia)
- ✅ Se mantienen: `ratio_km_7d_vs_base`, `horas_mov_dia_14d`, `pct_horas_sin_senal_7d`, `producto`, `dias_a_vencimiento`.
- 🔎 Revisar: `atraso_actual`, `max_atraso_8s` (fuertes, pero legítimas).
- ❌ Eliminadas: `max_atraso_proximas_2s` (fuga, AUC = 1.00), `km_dia_14d` (redundante con horas, r = 0.99), `ruido_aleatorio` y `constante` (no sirven).

## Importante
Este filtro mira **cada variable sola**. Una variable débil sola puede servir combinada con otra (por eso `paga_tarde_pero_trabaja` y las demás de la familia G se construyen a propósito). La decisión final se confirma con la **comparación de modelos** y la *permutation importance* sobre la validación por tiempo (doc 03).
