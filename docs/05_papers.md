# 5. Papers e investigaciones relacionadas

> 🔄 **Revisado el 29 nov 2026** con las reglas vigentes del reto. **Los papers se mantienen**: respaldan la **lógica** (caída de uso → menos ingreso → atraso), y eso no cambió. Lo que cambió es **qué variables se pueden construir** con nuestros datos (ver 5.3 y 5.5).

> **Resumen:** no encontramos ningún paper que haga exactamente esto (GPS de carros en leasing para choferes de app → predecir atraso). Hay **un estudio muy cercano** (camiones) y varios grupos de evidencia que respaldan partes de la hipótesis.

## 5.1 El más cercano: Chen et al. (2024), *Transportation Research Part E*
- **Problema:** predecir impago de préstamos para camiones **después de entregado el préstamo**, con GPS a gran escala.
- **Por qué importa:** casi todos los estudios predicen al **aprobar** con datos fijos; muy pocos **vigilan el comportamiento después**. Ese es nuestro hueco.
- **Variables:** comportamiento espacio-temporal en 3 escalas → **corto plazo**, **periodicidad** (patrones repetidos) y **tendencia de largo plazo**, más el **tipo de lugares donde se detiene**.
- **Modelo:** redes de grafos + LSTM; una regresión para explicar qué atributos del GPS se asocian a más riesgo.
- **Resultado:** el GPS sirve para predecir el impago y revela información socioeconómica. *(No pudimos abrir el texto completo: no tenemos sus métricas exactas.)*
- **Qué tomamos:** sus 3 escalas = `ratio_km_7d_vs_base`, `variabilidad_km` / días trabajados, `pendiente_km_4s`. "Dónde se detiene" = nuestras **zonas**.

## 5.2 Evidencia por partes

### A. "Cuando cae el ingreso, después viene el atraso"

| Estudio | Contexto | Hallazgo | Qué tomamos |
|---|---|---|---|
| **JPMorgan Chase Institute** | Hipotecas EE. UU., cuentas bancarias | Los que dejaron de pagar **casi siempre tuvieron caída de ingreso antes**; caídas más fuertes y largas → peores atrasos. Lo que más protegía: **ahorro de ~3 cuotas**. | Confirma la lógica del reto. GPS = **proxy del ingreso**. Variable: `cuotas_adelantadas` (colchón). |
| **Mocetti y Viviano (BCE)** | Hogares en Europa | Caída de 10 % del ingreso → +0.2 a 0.3 puntos de probabilidad de atraso | El tamaño de la caída importa → usar **ratios continuos** |

### B. "Datos de uso, no crediticios, predicen el pago"

| Estudio | Contexto | Variables | Resultado | Qué tomamos |
|---|---|---|---|---|
| **Björkegren y Grissen (Banco Mundial)** | Préstamos a personas con poco historial; datos de uso del celular | Cómo maneja su uso en el tiempo (regularidad, variación), conexiones, capacidad potencial de pago | AUC **0.61–0.76** vs. **0.51–0.57** del buró. Quintil más riesgoso se atrasa **2.8×** más | Sin historial, **el comportamiento le gana al buró**. Regularidad → `variabilidad_km`, `dias_trabajo` |
| **PAYGo solar** (Ruanda y Kenia, +220 mil usuarios) | Paneles pagados en cuotitas | Patrones de pago en el tiempo | **Pagar tarde seguido NO lleva necesariamente a dejar de pagar.** Impagos al final del contrato. | Respalda el grupo 🟢 "se pone al día solo" → mezclar pagos con GPS |

### C. Riesgo vehicular

| Estudio | Hallazgo | Qué tomamos |
|---|---|---|
| **Experian (autos EE. UU.)** | Más impago en carros **viejos y con mucho kilometraje** (reporte de la empresa) | Variable `odometro_km` |
| **Reserva Federal (autos eléctricos)** | Dueños de eléctricos dejan de pagar **30 % menos**; posible canal: menos gasto en combustible | Km = ingreso **y** costo; contexto de combustible |
| **Georgetown (choferes Uber, D. C.)** | 32 % con deudas por el trabajo; choferes que **no cubrían la cuota aun con 16 h/día** | Más horas ≠ buena señal → `km_por_hora_activa` |
| **Choferes de app en Chicago** | Los que trabajan **de noche** ganan más por viaje y por hora | Si un nocturno deja la noche, puede ganar menos → `cambio_pct_nocturno` |

### D. Método: construir variables y validar

| Estudio | Hallazgo | Qué tomamos |
|---|---|---|
| **LightGBM para impago (arXiv 2024)** | Variables **"último valor − promedio de la persona"** para detectar cambios antes del impago | Valida nuestras variables de cambio y el uso de Gradient Boosting |
| **Revisión de datos de comportamiento** | Variables de frecuencia, recencia y totales con retraso; **validar avanzando en el tiempo** | Ventanas 7/14/28 días y walk-forward |
| **Albanesi y Domossy (NBER)** | Deep learning con buró: AUC ~0.93 vs ~0.82 del score; estable en crisis | ML le gana a scores simples, pero con millones de datos. **Con pocos datos, Gradient Boosting** |

## 5.3 Variables respaldadas por la literatura

| Variable nuestra | Respaldo | Fuerza | ¿Se puede con nuestros datos? |
|---|---|---|---|
| `ratio_km_7d_vs_base` | Chen 2024, JPMorgan, LightGBM 2024 | 🟢 Fuerte | ⚠️ Sí, pero con base corta: el GPS empieza el 31 ago |
| Regularidad / variabilidad del uso | Björkegren, Chen | 🟢 Fuerte | ✅ Sí (API) |
| `pendiente_km_4s` | Chen, JPMorgan | 🟢 Fuerte | ✅ Sí (API) |
| Historial de pagos tardíos | Todos (con el matiz PAYGo) | 🟢 Fuerte, mezclada con uso | ✅ Sí (fechas del Excel) |
| Zonas / lugares | Chen | 🟡 Media | ✅ Si la API trae la zona |
| `km_por_hora_activa` | Georgetown | 🟡 Media, idea nueva | ✅ Sí (API) |
| `cambio_pct_nocturno` | Chicago | 🟡 Media | ✅ Sí (API) |
| `odometro_km` | Experian | 🟡 Media, nueva | ✅ Si la API trae `io16` |
| `cuotas_adelantadas` | JPMorgan | 🟡 Media, nueva | ⚠️ Solo como "pagó antes de la fecha"; no hay montos |
| Horas sin señal | Práctica (Moove, Watu, trampas del reto) | 🟠 Propia, a probar | ✅ Sí (API) |
| Contexto flota / combustible | Reserva Federal, Watu | 🟠 Indirecta | ⚠️ Flota sí (comparar carros); combustible no |

## 5.4 Diapositiva sugerida: "Qué dice la evidencia"
1. "Primero cae el ingreso y luego viene el atraso" (JPMorgan Chase Institute).
2. "Sin historial crediticio, los datos de comportamiento predicen mejor que el buró" (Banco Mundial).
3. "El GPS ya se usó para vigilar préstamos de camiones; nosotros lo aplicamos a choferes de app en Lima" (Chen 2024).

> ⚠️ Varios estudios son de hipotecas, celulares o paneles solares. Úsenlos como **respaldo de la lógica**, no como prueba de que funcionará igual. La prueba real son las 4 pruebas del doc 04 con los datos de Millennium.

## 5.5 Qué cambió con las reglas vigentes (29 nov)

| Antes suponíamos | Ahora | Qué implica para los papers |
|---|---|---|
| GPS desde el 2 de marzo (~8 meses) | API solo del **31 ago al 1 nov** (~9 semanas) | La "tendencia de largo plazo" de Chen 2024 queda limitada. Las comparaciones "vs. su normal" usan ventanas **cortas** |
| Muchas fotos semanales con respuesta conocida | **Una sola fecha de corte** (1 nov) para la entrega | La validación "avanzando en el tiempo" sigue siendo la recomendada, pero con pocas fechas pasadas (⏸️ por decidir) |
| Tablas con producto y monto de la cuota | Solo fechas de pago y comentarios | Sin montos: el "colchón" de JPMorgan solo se mide como pagos adelantados. PAYGo ("impagos al final del contrato") no se puede usar: no sabemos cuántas cuotas tiene cada contrato |
| Muchos contratos y semanas | **492 contratos** | Refuerza a Albanesi y Chen: con pocos datos, **Gradient Boosting o regresión**, no redes profundas (Chen usó grafos + LSTM con miles de camiones) |

## Fuentes
- [Chen et al. 2024, *Transportation Research Part E*](https://ideas.repec.org/a/eee/transe/v183y2024ics1366554524000358.html)
- [JPMorgan Chase Institute: ingreso, ahorro y atraso hipotecario](https://www.jpmorganchase.com/content/dam/jpmc/jpmorgan-chase-and-co/institute/pdf/insight-income-shocks-mortgage-default.pdf)
- [JPMorgan Chase Institute: Trading Equity for Liquidity](https://www.jpmorganchase.com/content/dam/jpmc/jpmorgan-chase-and-co/institute/pdf/institute-trading-equity-for-liquidity.pdf)
- [JPMorgan Chase Institute: tres meses de colchón](https://www.jpmorganchase.com/institute/news-events/institute-prevent-mortgage-default)
- [Mocetti y Viviano (BCE)](https://www.ecb.europa.eu/press/conferences/shared/pdf/20151217_4th_conference_hfcs/Mocetti_Viviano.pdf)
- [Björkegren y Grissen (arXiv)](https://arxiv.org/abs/1712.05840)
- [Björkegren y Grissen (Banco Mundial, PDF)](https://documents1.worldbank.org/curated/en/811881575657172759/pdf/Behavior-Revealed-in-Mobile-Phone-Usage-Predicts-Credit-Repayment.pdf)
- [PAYGo solar en Ruanda y Kenia (ScienceDirect)](https://www.sciencedirect.com/science/article/pii/S0973082623001527)
- [Pagos de sistemas solares e impagos (Nature)](https://www.nature.com/articles/s44458-026-00121-y)
- [Experian: impacto del historial del vehículo](https://www.experian.com/content/dam/marketing/na/automotive/white-paper/auto-autocheck-lender-whitepaper.pdf)
- [Reserva Federal: Auto Finance in the EV Transition](https://www.federalreserve.gov/econres/feds/files/2024065pap.pdf)
- [Georgetown: choferes de apps](https://www.georgetown.edu/news/on-demand-ride-hail-drivers-face-debt-danger-says-study-recommending-dc-action/)
- [Choferes de app en Chicago (arXiv)](https://arxiv.org/pdf/2502.08893)
- [LightGBM / XGBoost para impago (arXiv 2024)](https://arxiv.org/html/2402.17979)
- [ML con datos de comportamiento y transacciones](https://www.researchgate.net/publication/393147041_Machine_learning_for_credit_scoring_and_loan_default_prediction_using_behavioral_and_transactional_financial_data)
- [Albanesi y Domossy (NBER)](https://www.nber.org/system/files/working_papers/w26165/w26165.pdf)
