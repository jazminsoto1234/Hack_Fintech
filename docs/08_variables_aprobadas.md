# 8. Decisiones y variables aprobadas

> Registro de lo que el equipo **ya decidió**. Lo que no está aquí, todavía no se construye.
> Reglas del reto vigentes: [`../RETO_EXPLICADO.md`](../RETO_EXPLICADO.md).

---

## 8.1 Decisión 1 — Cómo armar los ejemplos para entrenar (29 nov 2026)

**Problema:** la entrega es una sola foto al **1 nov**, y su respuesta (qué pasa en noviembre) **todavía no existe**. Sin respuesta no se puede medir correlación ni entrenar.

**Decisión: regla exacta.** Repetimos **la misma pregunta de Millennium** en domingos pasados donde la respuesta ya se conoce.

| Paso | Qué se hace |
|---|---|
| 1. Corte **C** (domingo) | Solo se usa información con fecha **≤ C** |
| 2. Cuotas a mirar | Las que vencen entre **C + 1 y C + 14** (sus 2 cuotas siguientes) |
| 3. Respuesta **`y`** | **1** si alguna se completó con **7+ días de atraso**, **no estaba completada a C + 29** o terminó **refinanciada**; si no, **0** |
| 4. ¿Quiénes entran? | **Todos** los contratos con 2 cuotas en la ventana, estén al día o ya atrasados al corte |

En la entrega oficial: C = 1 nov, cuotas del 2 al 15 nov, límite 30 nov (= C + 29).

**Cortes de entrenamiento:** **6, 13, 20 y 27 de septiembre de 2026.**
- Son los únicos donde se puede ver la regla completa con datos hasta el 1 nov (27 sep + 29 = 26 oct).
- Desde el 4 oct ya faltan días de datos.

**Limitaciones aceptadas:**
- Pocos ejemplos: ~2 000 filas (4 cortes × ~490 contratos).
- Poca historia antes de cada corte: los datos empiezan el 31 ago, así que hay entre **1 y 4 semanas**.
- Por eso las variables miran **ventanas cortas** (últimos 14 días) y se calculan **exactamente igual** en los cortes de septiembre y en el del 1 nov.

**Opción descartada:** relajar la regla a "solo 7+ días de atraso" para sumar cortes de octubre. Daba más datos, pero no era idéntica a la regla oficial.

---

## 8.2 Decisión 2 — Primeras variables: solo pagos (29 nov 2026)

**Por qué empezar con pagos:**
- El reto exige comparar contra un **modelo de solo pagos**.
- El GPS aún no está descargado.

**Fuente:** hoja **"Cuotas y pagos"** (`data/csv/cuotas_y_pagos.csv`). Solo se usan las **fechas**, siempre **≤ C**.

### Palabras que se usan abajo

| Término | Significa |
|---|---|
| Cuota **vencida al corte** | Su "Fecha esperada de pago" es ≤ C |
| Cuota **completada al corte** | Su "Fecha en que se completó" es ≤ C |
| **Últimos 14 días** | Cuotas cuya fecha esperada está entre C − 13 y C |

### Las 7 variables (6 aprobadas el 29 nov + 1 agregada tras la respuesta sobre refinanciadas, ver 8.5)

| # | Nombre | Qué mide, en simple | Cómo se calcula (al corte C) | Si no hay dato | Fundamento |
|---|---|---|---|---|---|
| 1 | `atraso_actual` | ¿Cuántos días lleva sin completar su cuota vencida más antigua? | C − fecha esperada de la cuota vencida **no completada al corte** más antigua. **No cuenta** las refinanciadas que vencieron hace 7+ días (ya reprogramadas, ver 8.5-A) | 0 (está al día) | El reto: *"historial de pagos: atrasos previos"*. Quien ya está atrasado suele seguir atrasado |
| 2 | `n_cuotas_tarde_14d` | ¿Cuántas cuotas recientes pagó tarde? | Cuotas de los últimos 14 días que **no** estaban completadas al final de su fecha esperada | 0 | Hábito de pagar tarde (doc 04, ⭐⭐⭐) |
| 3 | `prom_dias_tarde_14d` | Cuando paga, ¿cuántos días tarde suele hacerlo? | Promedio de (fecha completada − fecha esperada) de las cuotas de los últimos 14 días **completadas al corte**. Negativo = pagó antes | Vacío (no se rellena con 0) | No es lo mismo pagar 1 día tarde que 6 (doc 04, ⭐⭐) |
| 4 | `tiene_pago_parcial` | ¿Hizo un abono, pero la cuota quedó con saldo? | 1 si alguna cuota tiene primer pago ≤ C y **no** está completada al corte; si no, 0 | 0 | Hoja Definiciones: *"pagó una parte, pero quedaba saldo"*. Señal de que no le alcanza |
| 5 | `dias_desde_ultimo_pago` | ¿Hace cuánto no paga nada? | C − la fecha más reciente (≤ C) entre "primer pago" y "se completó" de todas sus cuotas | Vacío (no pagó nada en los datos) | Mucho tiempo sin pagar es una alerta |
| 6 | `nro_cuota` | ¿Cliente nuevo o antiguo? | "N° de cuota" de su **próxima** cuota (la primera que vence después de C) | — | Columna original del Excel. Los primeros meses suelen ser más riesgosos (doc 04) |
| 7 | `tuvo_refinanciada` | ¿Ya tuvo que reprogramar alguna cuota? | 1 si tiene alguna cuota con Comentario "Refinanciada" cuya fecha esperada es **≤ C − 7**; si no, 0 | 0 | Millennium: *"es una señal de que el cliente tuvo dificultades para pagar"* (ver 8.5-B) |

### Columnas de control (no son variables, no entran al modelo)

| Columna | Para qué |
|---|---|
| `codigo_cliente` | Llave (así se llama en la entrega) |
| `codigo_unidad` | Llave para unir con el GPS más adelante |
| `fecha_corte` | El domingo de la foto |
| `y` | La respuesta (vacía en la foto del 1 nov) |

### Lo que **no** se usa y por qué

| Columna del Excel | Motivo |
|---|---|
| Comentario "Fraccionada" | Está escrito **al 1 nov**. En septiembre todavía no se sabía → sería "ver el futuro" |
| Comentario "Refinanciada" de cuotas que vencieron hace **menos de 7 días** | El refinanciamiento se aprueba 5–7 días después del vencimiento: al corte todavía no se sabía. *(Las que vencieron hace 7+ días sí se usan, variables 1 y 7)* |
| "N° de pagos", "Días hasta el primer pago", "Días de atraso" tal cual | Medidos **al 1 nov**. Se recalculan con las fechas (variables 1 a 5) |
| Código de cliente / unidad como variable | Son identificadores, no comportamiento |

### Limitación de los datos
El Excel solo trae la fecha del **primer** pago y la fecha en que se **completó** cada cuota. Los pagos intermedios (por ejemplo, el 2.º abono de una cuota fraccionada) **no se ven**. Por eso `dias_desde_ultimo_pago` puede quedar un poco más alto de lo real.

---

## 8.3 Construcción ✅ (29 nov)

**Script:** `scripts/armar_tabla_pagos.py` · **Reglas:** `reglas.json` · **Salida:** `data/tabla_pagos.csv` (no se sube a git)

```powershell
.\.venv\Scripts\python.exe scripts/armar_tabla_pagos.py
```

Las reglas (7 días, 29 días, ventana de 14 días, refinanciadas, cortes) están en **`reglas.json`**. Si Millennium cambia una regla, se cambia ahí y se vuelve a correr el script.

**Resultado:**

| Corte | Contratos | % con `y` = 1 |
|---|---|---|
| 6 sep | 497 | 24.5 % |
| 13 sep | 496 | 26.4 % |
| 20 sep | 496 | 28.6 % |
| 27 sep | 497 | 28.8 % |
| **1 nov (predicción)** | **492** | — |

- Total: **2 478 filas** (1 986 con respuesta para entrenar + 492 para predecir).
- ✅ El 1 nov salen **exactamente 492 contratos**: los mismos de la plantilla. Los otros 6 clientes del Excel no tienen cuotas entre el 2 y el 15 nov.
- En septiembre se dejaron fuera 1 o 2 contratos por corte que no tenían **2** cuotas en la ventana (regla: *"sus dos cuotas"*).
- Vacíos esperados: `prom_dias_tarde_14d` (382, no completó ninguna cuota reciente) y `dias_desde_ultimo_pago` (190, no tiene pagos visibles antes del corte).

**Verificación a mano** con un cliente que tiene una cuota refinanciada (vence el 12 sep): las 7 variables y `y` coinciden en los 5 cortes. Ejemplo del corte 20 sep:
- `atraso_actual` = 15: la cuota del 5 sep sigue impaga. La refinanciada del 12 sep **no** cuenta porque ya estaba reprogramada.
- `tuvo_refinanciada` = 1.
- `y` = 0: sus 2 cuotas siguientes se pagaron con 0 y 2 días de atraso.

> Ese cliente muestra algo importante: puede tener **atraso alto** por una deuda vieja y aun así `y` = 0, porque Millennium solo evalúa las **2 cuotas siguientes**.

## 8.4 Respuestas de Millennium (29 nov, 5:55 p. m.)

**"Nuevos" atrasos:** solo se evalúan las 2 cuotas del 2–15 nov. Un atraso de 7+ días en ellas (o impaga al 30 nov) es "nuevo atraso" **aunque el contrato ya estuviera atrasado**. Lo anterior al corte es historia para predecir. → **Entran todos los contratos** (regla 4 de 8.1).

**Refinanciadas:** depende de cuándo venció la cuota.

| Cuándo | Cómo se trata | Dónde lo aplicamos |
|---|---|---|
| **Historia** (hasta el 1 nov) | No es una impaga "sin gestión": se reprogramó con Millennium. **Pero sí es señal de dificultad** | Variables 1 y 7 (ver 8.5) |
| **Evaluación** (cuotas a predecir) | **Cuenta como atraso** | Respuesta `y` (regla 3 de 8.1) |

Dato clave: el refinanciamiento se aprueba **entre 5 y 7 días después del vencimiento**.

La regla queda **configurable** por el cambio de regla del lunes 30 nov.

## 8.5 Decisión 3 — Refinanciadas en las variables ✅ (aprobada el 29 nov)

Con la respuesta sobre refinanciadas se pueden usar en las variables **sin ver el futuro**: si la cuota venció hace **7+ días** antes del corte, el refinanciamiento ya estaba aprobado.

| Cambio | Qué hace |
|---|---|
| **A. Ajustar `atraso_actual`** | Una cuota refinanciada (vencida hace 7+ días) **no** cuenta como "días sin pagar", porque fue reprogramada |
| **B. Nueva variable `tuvo_refinanciada`** | 1 si tiene alguna cuota refinanciada que venció hace 7+ días antes del corte. Es la "señal de dificultad" que menciona Millennium |

## 8.6 Correlación de las 7 variables con `y` (29 nov)

```powershell
.\.venv\Scripts\python.exe scripts/analizar_correlacion.py data/tabla_pagos.csv --excluir codigo_cliente codigo_unidad --periodo fecha_corte --agrupar-periodo corte --salida data/reportes/pagos
```

Se analizan las **1 986 filas con respuesta** (cortes de septiembre). En promedio, **27 %** se atrasó.

**Cómo leer:** AUC 0.50 = lanzar una moneda · 0.60 = ayuda un poco · 0.70–0.80 = buena. "% de atraso" = cuántos de ese grupo tuvieron `y` = 1.

| Variable | AUC | Qué muestran los datos | Resultado del script | Lectura |
|---|---|---|---|---|
| `atraso_actual` | **0.79** | Al día: **9 %** se atrasa. Con atraso: **56 %** (3+ días: 64 %) | REVISAR (posible fuga) | ✅ **La más fuerte.** No es fuga (ver abajo) |
| `n_cuotas_tarde_14d` | **0.76** | 0 tarde: **7 %** · 1 tarde: **28 %** · 2 tarde: **53 %** | REVISAR (posible fuga) | ✅ Muy fuerte y ordenada |
| `prom_dias_tarde_14d` | **0.78** | Paga a tiempo: ~9 %. Paga 3+ días tarde: **56 %**. Vacío (no completó ninguna reciente): **66 %** | REVISAR (posible fuga) | ✅ Fuerte. Débil en el corte del 6 sep (AUC 0.60, solo 1 semana de historia). Se parece a `n_cuotas_tarde_14d` (0.86) |
| `nro_cuota` | 0.61 | Cuotas 3–34 (nuevos): **18 %** · cuotas 88+ (antiguos): **36 %** | MANTENER | ✅ Moderada. **Al revés de lo esperado:** los antiguos se atrasan más |
| `dias_desde_ultimo_pago` | 0.54 | Sin pagos visibles: **59 %**. 5+ días sin pagar: 34 %. El resto ~20 % | MANTENER | 🟡 Débil. Sirve sobre todo el **vacío** ("no pagó nada") |
| `tiene_pago_parcial` | 0.53 | Con pago a medias: **41 %** · sin: 26 % | MANTENER | 🟡 Débil, pero la diferencia existe |
| `tuvo_refinanciada` | 0.51 | Con refinanciada: **43 %** · sin: 27 %. **Solo 30 casos** | ELIMINAR (sin poder predictivo) | ✅ **Se mantiene** (decisión 4, abajo) |

**Estabilidad:** las 6 primeras dan casi el mismo AUC en los 4 cortes (salvo `prom_dias_tarde_14d` el 6 sep).

### Sobre el aviso de "posible FUGA"
El script avisa cuando una variable predice **muy** bien, por si usa datos del futuro. Aquí **no es fuga**:
- Las 3 variables se calculan **solo con fechas ≤ corte** (verificado a mano en 8.3).
- Su AUC (~0.78) es normal para historial de pagos: **quien ya paga tarde, suele seguir pagando tarde**.
- Es lo que se espera del "modelo de solo pagos" contra el que compite el GPS.

### Decisión 4 — `tuvo_refinanciada` se mantiene ✅ (29 nov)
- El script la marca para eliminar porque **solo 30 filas** la tienen: con tan pocos casos, el AUC casi no se mueve.
- Pero los que la tienen se atrasan **43 %** vs 27 %, y **Millennium dijo que es señal de dificultad**.
- **Decisión: se mantiene**, por el respaldo del negocio y porque es un motivo fácil de explicar a cobranzas ("ya tuvo que reprogramar una cuota").

## 8.7 Modelos de solo pagos (29 nov)

**Script:** `scripts/entrenar_modelos.py` · **Salida:** `data/reportes/modelos/` · Librerías instaladas en `.venv`: `scikit-learn`, `lightgbm`.

```powershell
.\.venv\Scripts\python.exe scripts/entrenar_modelos.py
```

**Modelos** (pasos 0, 1 y 2 del doc 03): con las **7 variables** de 8.2.

| Paso | Modelo | Qué es, en simple |
|---|---|---|
| 0 | Regla: ordenar por `atraso_actual` | Sin modelo: "el más atrasado primero". Es el piso a superar |
| 1 | Regresión logística | Suma ponderada de las variables. Fácil de explicar |
| 2 | LightGBM (Gradient Boosting) | Muchos árboles pequeños que combinan variables. Árboles poco profundos porque hay pocos datos |

**Validación por tiempo** (nunca al azar), con un corte de hueco entre entrenar y probar:

| Validación | Entrena con | Hueco | Prueba con |
|---|---|---|---|
| Principal | 6 y 13 sep (993 filas) | 20 sep | **27 sep** (497 filas) |
| Secundaria | 6 sep (497 filas) | 13 sep | **20 sep** (496 filas) |

**Métricas:**
- **Captura top 20 %** (la que usa Millennium): de los que **realmente** se atrasaron, ¿qué % quedó en el 20 % marcado como más riesgoso?
- **Precisión top 20 %:** del 20 % marcado, ¿qué % realmente se atrasó?
- **AUC** y **PR-AUC:** qué tan bien ordena en general.

> ⚠️ **Techo de la captura:** en la prueba se atrasa ~29 % de los contratos, pero el top 20 % solo tiene espacio para 20 %. Aunque el modelo fuera perfecto, la captura máxima sería **~70 %**.

### Resultados

| Modelo | Captura top 20 % (principal) | Precisión top 20 % | AUC | Captura top 20 % (secundaria) |
|---|---|---|---|---|
| 0. Regla `atraso_actual` | 46 % | 66 % | 0.77 | 47 % |
| 1. Regresión logística | 53 % | 76 % | 0.82 | 47 % |
| 2. **LightGBM** | **57 %** | **81 %** | **0.84** | 49 % |

**Lectura:**
- Los dos modelos **le ganan a la regla simple**: combinar variables ayuda.
- En la validación principal, **LightGBM** es el mejor: atrapa **57 %** de los atrasados (de un máximo posible de ~70 %), y **8 de cada 10** clientes que marca sí se atrasan.
- En la secundaria (entrena con solo 1 corte, 497 filas), los tres quedan parejos: con tan pocos datos de entrenamiento, el modelo aprende menos.
- **Ojo:** con ~140 atrasados por corte, 3 a 4 puntos de diferencia son ~5 personas. Las diferencias pequeñas pueden ser azar.

### ¿Qué variables pesan más? (validación principal)

| Variable | Peso en LightGBM | Coef. logística |
|---|---|---|
| `atraso_actual` | **56 %** | +0.60 |
| `prom_dias_tarde_14d` | **19 %** | +0.86 |
| `nro_cuota` | **15 %** | +0.28 |
| `dias_desde_ultimo_pago` | 5 % | +0.24 |
| `n_cuotas_tarde_14d` | 3 % | +0.03 |
| `tiene_pago_parcial` | 2 % | −0.23 |
| `tuvo_refinanciada` | 0 % | +0.06 |

- Coeficiente positivo = más valor → más riesgo.
- `n_cuotas_tarde_14d` pesa poco **dentro del modelo** porque su información ya la trae `prom_dias_tarde_14d` (se parecen 0.86).
- `tiene_pago_parcial` y `tuvo_refinanciada` casi no aportan al **orden**. Se mantienen porque sirven como **motivo** para cobranzas.

## 8.8 Próximos pasos

1. **Modelo de solo pagos listo** → es la base contra la que se compara el GPS. ✅ CSV de respaldo generado (ver 8.9).
2. GPS: descargar la API y **proponer** variables de uso del carro (se aprueban antes de construirlas).

## 8.9 CSV de respaldo: predicciones de solo pagos ✅ (29 nov)

**Script:** `scripts/generar_predicciones.py` · **Salida:** `predicciones/predicciones_solo_pagos.csv`

```powershell
.\.venv\Scripts\python.exe scripts/generar_predicciones.py
```

- **Modelo:** LightGBM (el mejor en la validación, 8.7), entrenado con los **4 cortes de septiembre** (1 986 filas).
- **Predice:** la foto del **1 nov**, con **492 contratos**, una fila cada uno.
- **Formato pedido por Millennium:**

```csv
codigo_cliente,fecha_corte,probabilidad
CLI10027,2026-11-01,0.1019
```

- **Controles automáticos:** fecha de corte siempre `2026-11-01`, sin contratos repetidos, sin vacíos y probabilidades entre 0 y 1. Avisa si no son 492.
- **Probabilidades:** mínima 0.03 · mediana 0.17 · máxima 0.94. El top 20 % (los ~98 más riesgosos) tiene probabilidad ≥ 0.80.

**Pendientes / Actualizaciones (30 nov 2026):**
- ✅ **Plantilla oficial verificada:** coincidencia 100 % con los 492 contratos (`CLI30106`, `CLI54992`, `CLI56216`, `CLI73397`, `CLI78909`, `CLI82784` no tienen cuotas del 2–15 nov).
- ✅ **`.gitignore`:** excepción configurada para `predicciones/*.csv`.
- ✅ **Bug de refinanciadas corregido + cortes de octubre (4 oct y 11 oct):** 0 casos ambiguos al 1 nov, sumando +994 filas etiquetadas (2,980 en total).
- ✅ **Mejora de pagos (`EnsamblePagos`) y pipeline GPS (`descargar_gps.py` + `procesar_gps.py`):** en validación OOT de 3 folds (1,491 filas), `EnsamblePagos` sube la captura Top 20 % de 58.1 % a **59.3 %** (AUC **0.866**, PR-AUC **0.785**). Con GPS (`41` unidades), `EnsamblePagosGPS` eleva AUC/PR-AUC a **0.889 / 0.843**.
- ✅ **Orquestador único y bandeja ERP:** `scripts/ejecutar_pipeline.py` genera `predicciones/predicciones_final.csv`, `predicciones/predicciones_solo_pagos.csv` y `predicciones/bandeja_cobranzas_erp.csv` (40 clientes/ejecutivo/día).
