# 4. Variables, tablas y cómo comprobar la hipótesis

> 🔄 **Actualizado el 29 nov 2026** con la respuesta de Millennium: los datos son **solo** el Excel "Cuotas y pagos" y la API de recorridos (31 ago – 1 nov). Ya **no** existen `estados_semanales`, `contratos`, `pagos`, `viajes`, `puntos_gps` ni `evaluacion`.
> Este catálogo es una **lista de ideas**, no una decisión: cada variable se acuerda con el equipo antes de construirla. ❌ = no se puede calcular con los datos disponibles.
> ✅ Las variables **ya aprobadas** están en [08_variables_aprobadas.md](08_variables_aprobadas.md).

> **Hipótesis del reto:** *"Antes de que un chofer deje de pagar, su forma de usar el carro cambia."*

## 4.1 Cómo comprobarla o desmentirla (4 pruebas)

### Prueba 1 — El gráfico de "antes del atraso"
- Tomar los contratos que llegaron a 7+ días de atraso y poner en **semana 0** la semana en que pasó.
- Graficar el **km diario ÷ su propio normal**, de la semana -8 a la +2.
- Hacer lo mismo con contratos que **nunca** se atrasaron, en fechas al azar (grupo de comparación).

| Resultado | Qué significa |
|---|---|
| Los atrasados bajan en las semanas -4 a -1 y los otros se mantienen | ✅ Se cumple, y vemos **con cuánta anticipación** |
| La caída ocurre **después** de la semana 0 | ❌ Es consecuencia, no aviso (¿inmovilización o recuperación del carro?) |
| Ambos grupos bajan igual | ❌ Efecto general (feriados, paros, combustible) |

👉 Probablemente **la diapositiva más fuerte del pitch**.

### Prueba 2 — Cada variable por separado
- Dividir en **quintiles** y calcular el **% de atraso** de cada grupo. Si sube de forma ordenada, la variable sirve.
- Apoyo: **AUC individual** e **Information Value (IV)**. Referencia: IV < 0.02 no sirve · 0.1–0.3 buena · > 0.5 sospecha de fuga.
- 👉 Esto lo automatiza `scripts/3_analizar_correlacion.py` (doc 06).

### Prueba 3 — ¿El GPS aporta algo que los pagos no ven? (decisiva)
1. **Comparar modelos:** solo pagos vs. pagos + GPS, en el top 20 %, en varios cortes. La mejora debe repetirse.
2. **Historial limpio:** solo contratos que **nunca** se atrasaron. Si la caída de km igual separa a los que se van a atrasar, es **la prueba más pura**.

### Prueba 4 — Descartar explicaciones falsas
- **Efecto flota:** comparar el carro con la flota esa misma semana.
- **Falla del GPS:** repetir la Prueba 1 solo con días de buena cobertura.
- **Rastreador:** el patrón debe cumplirse en ambos modelos de rastreador (si la API lo informa). ❌ El producto (A, B, C) no viene en el Excel.

## 4.2 Arquitectura de tablas (3 niveles)

```
NIVEL 1 (crudo)                      NIVEL 2 (intermedio)         NIVEL 3 (modelo)
API de recorridos GPS          ───►  Tabla DIARIA por carro  ──┐
Excel: hoja "Cuotas y pagos"   ───►  Tabla por CUOTA          ──┴──►  Tabla FOTO
                                                                     (contrato × fecha_corte)
```

El atraso ya no viene de una tabla semanal: se calcula con las **fechas de pago** de cada cuota.

### Tabla diaria por carro (fila = carro × día)

| Columna | Descripción |
|---|---|
| `codigo_unidad`, `fecha` | Llave |
| `horas_con_senal` | Horas del día con reporte GPS |
| `cobertura_dia` | horas_con_senal ÷ 24 |
| `dia_valido` | 1 si cobertura ≥ umbral (ej. 50 %); si no, el día es **desconocido** |
| `km_dia` | Suma de `distance` (km) sin duplicados; vacío si el día no es válido |
| `horas_movimiento` | Horas con velocidad > 0 (sin `ignition`) |
| `n_viajes` | Cantidad de viajes |
| `km_nocturno_pct` | % de km entre 22:00 y 6:00 |
| `zonas_distintas`, `pct_zona_alta_demanda` | Variedad de zonas y % del tiempo en zonas de alta demanda |
| `n_excesos_velocidad` | Eventos sobre un umbral de velocidad |
| `odometro_km` | `io16` ÷ 1000 (último valor del día) |
| `trabajo` | 1 si se usó para trabajar (ej. > 30 km) |

### Tabla por cuota (fila = cuota) — es la hoja "Cuotas y pagos"

| Columna del Excel | Descripción |
|---|---|
| Código de cliente, N° de cuota | Llave |
| Código de unidad (API) | Llave para el GPS |
| Fecha esperada de pago | Cuándo vence |
| Fecha del primer pago, Fecha en que se completó | **Solo se usan si ocurrieron antes del corte** |
| N° de pagos, Días hasta el primer pago, Días de atraso | Medidos **al 1 nov** (ojo con el corte temporal) |
| Comentario | Fraccionada (completada / en curso) o Refinanciada |

❌ No hay **monto** de la cuota ni **monto pagado**: un pago parcial solo se ve como "pagó algo, pero no completó".

### Tabla FOTO (fila = contrato × fecha de corte)

- **Predicción:** una foto por contrato al **1 nov 2026** (los 492 de la plantilla).
- **Entrenamiento:** ⏸️ fotos en fechas anteriores, **por decidir con el equipo** (ver doc 03, "Ejemplos para entrenar").

```
  semanas -8 ... -3          -2  -1  │ CORTE │  +1  +2  ...  30 nov
  └── "su normal" ──┘   └─reciente─┘ │       │ └─ETIQUETA────────┘
       (línea base)    (últimos 14d) │       │ (¿alguna de las 2 cuotas siguientes
                                     │       │  se paga con 7+ días o sigue impaga?)
  ◄────────── solo datos de antes ───┘       └──► solo para la etiqueta
```

La línea base termina 2 semanas antes del corte **a propósito**, para que la caída reciente no contamine "su normal". Con el GPS desde el 31 ago, al 1 nov hay unas 9 semanas de historia.

## 4.3 Catálogo de variables (tabla FOTO)

Prioridad esperada: ⭐⭐⭐ muy importante · ⭐⭐ importante · ⭐ complementaria. Se confirma con las pruebas de 4.1.

### A. Columnas de control (NO entran al modelo)

| Columna | Para qué |
|---|---|
| `codigo_cliente`, `fecha_corte` | Llave (en la entrega se llama `codigo_cliente`) |
| `fold` | Grupo de validación por tiempo |
| `semanas_historia` | Cuánta historia tiene el contrato |
| `cobertura_gps_14d` | Analizar resultados según calidad de señal |
| **`y`** | **1 si alguna de sus 2 cuotas siguientes se paga con 7+ días de atraso o sigue impaga a la fecha límite** (regla oficial para el corte del 1 nov: cuotas del 2–15 nov, límite 30 nov) |

### B. Pagos e historial (el modelo "solo pagos" usa B + C)

| Variable | Cálculo | Qué esperamos | Prioridad |
|---|---|---|---|
| `atraso_actual` | Días de atraso al corte, calculados con las fechas de pago de las cuotas | Más atraso → más riesgo | ⭐⭐⭐ |
| `max_atraso_8s` | Máximo atraso de las últimas 8 semanas | Si ya se atrasó, se repite | ⭐⭐⭐ |
| `n_cuotas_tarde_8s` | Cuotas pagadas tarde en 8 semanas | Hábito de pagar tarde | ⭐⭐⭐ |
| `prom_dias_tarde` | Promedio de días tarde por cuota | Qué tan tarde suele pagar | ⭐⭐ |
| `tendencia_atraso` | Atraso últimas 4 sem − 4 anteriores | Si va empeorando | ⭐⭐ |
| `dias_a_vencimiento` | Días del corte al próximo vencimiento | Vence dentro de la ventana → riesgo inmediato | ⭐⭐⭐ |
| `n_pagos_parciales_8s` | Pagos incompletos | No le alcanza | ⭐⭐ |
| `racha_al_dia` | Semanas seguidas sin atraso | Estabilidad | ⭐⭐ |
| `cuotas_adelantadas` 🆕 | Cuotas o saldo pagado por adelantado | Su "colchón" (JPMorgan Chase Institute) | ⭐⭐ |

### C. Contrato

| Variable | Cálculo | Qué esperamos | Prioridad |
|---|---|---|---|
| `producto` ❌ | A, B o C | Riesgo distinto por producto | No viene en el Excel |
| `antiguedad_semanas` | Semanas desde el inicio (se aproxima con el N° de cuota) | Primeros meses más riesgosos | ⭐⭐ |
| `pct_pagado` ❌ | Cuotas pagadas ÷ total | Cerca del final, más motivación | No sabemos el total de cuotas del contrato |
| `monto_cuota` ❌ | Monto de la cuota | Más carga | No viene en el Excel |
| `modelo_rastreador` | Modelo 1 o 2 | Corrige diferencias de reporte | ⭐ (control, si la API lo informa) |

### D. GPS — nivel

| Variable | Cálculo | Qué esperamos | Prioridad |
|---|---|---|---|
| `km_dia_14d` | Km promedio por día válido (14 días) | Menos km → menos ingreso | ⭐⭐ |
| `dias_trabajo_7d` | Días con `trabajo = 1` (7 días) | Menos días → más riesgo | ⭐⭐ |
| `horas_mov_dia_14d` | Horas de movimiento por día válido | Menos horas → menos ingreso | ⭐⭐ |
| `km_por_hora_activa` 🆕 | km ÷ horas de movimiento | Muchas horas con pocos km = no le rinde (Georgetown) | ⭐⭐ |
| `odometro_km` 🆕 | Último odómetro | Carro gastado → más taller, menos ingreso (Experian) | ⭐ |

### E. GPS — cambio vs. su propio normal (corazón de la hipótesis)

| Variable | Cálculo | Qué esperamos | Prioridad |
|---|---|---|---|
| `ratio_km_7d_vs_base` | km/día (7 d) ÷ km/día (semanas -8 a -3) | < 0.6 → alerta | ⭐⭐⭐ |
| `ratio_dias_trabajo` | Días trabajados recientes ÷ su normal | Dejó de salir | ⭐⭐⭐ |
| `ratio_horas_mov` | Horas recientes ÷ su normal | Trabaja menos horas | ⭐⭐ |
| `pendiente_km_4s` | Pendiente del km semanal (4 semanas) | Caída sostenida vs. bache | ⭐⭐ |
| `variabilidad_km_14d` | Desv. estándar ÷ media del km diario | Ingreso inestable | ⭐⭐ |
| `cambio_pct_nocturno` | % nocturno reciente − su normal | Cambió de rutina (la noche paga más) | ⭐ |
| `cambio_zona_alta_demanda` | % en zonas de alta demanda reciente − su normal | Dejó de ir donde hay pasajeros | ⭐ |

### F. GPS — señal y riesgo del activo

| Variable | Cálculo | Qué esperamos | Prioridad |
|---|---|---|---|
| `pct_horas_sin_senal_7d` | 1 − cobertura (7 días) | Posible desconexión | ⭐⭐⭐ |
| `max_dias_seguidos_sin_senal` | Racha más larga sin señal (14 días) | Desconexión o falla | ⭐⭐ |
| `cambio_cobertura` | Cobertura reciente − su normal | Pasó de reportar a no reportar | ⭐⭐ |
| `excesos_vel_por_100km` | Excesos por cada 100 km | Conducción riesgosa / estrés | ⭐ |

### G. Mezcla pagos + GPS

| Variable | Cálculo | Qué esperamos | Prioridad |
|---|---|---|---|
| `cuota_por_km` ❌ | Monto de cuota ÷ km de la última semana | Cuánto le "cuesta" la cuota según lo que trabaja | No hay monto de cuota |
| `caida_uso_con_atraso_previo` | 1 si `ratio_km` < 0.6 **y** `max_atraso_8s` > 0 | Grupo 🔴 "ya en espiral" | ⭐⭐ |
| `paga_tarde_pero_trabaja` | 1 si `n_cuotas_tarde` > 0 **y** `ratio_km` ≥ 0.9 | Grupo 🟢 "se pone al día solo" | ⭐⭐ |

### H. Contexto de flota

| Variable | Cálculo | Qué esperamos | Prioridad |
|---|---|---|---|
| `km_vs_flota_semana` | Km del carro ÷ mediana de la flota esa semana | Aísla la caída propia de la general | ⭐⭐ |
| `ratio_km_vs_flota` | Su `ratio_km` − el de la mediana de la flota | Lo mismo, sobre el cambio | ⭐⭐ |

🆕 = variables agregadas a partir de la revisión de literatura (doc 05).

## 4.4 Cómo quedarse con las variables que importan
De ~40 a ~20–30 variables:
1. **Fuga de futuro:** IV > 0.5 o AUC individual > 0.85 → revisar.
2. **Filtro individual:** descartar las que no muestran patrón por quintil.
3. **Redundantes:** si |correlación| > 0.9, quedarse con la más fácil de explicar / más predictiva.
4. **Importancia en el modelo:** *permutation importance* sobre la validación por tiempo.
5. **Estabilidad:** importante **en todos** los cortes, no en uno solo.
6. **Explicable:** si cobranzas no la entendería, pensarlo dos veces.

Los pasos 1, 2, 3 y 5 los hace `scripts/3_analizar_correlacion.py` (ver [06_analisis_correlacion.md](06_analisis_correlacion.md)).

> **A esperar:** en el modelo completo, las de pagos (`atraso_actual`, `max_atraso_8s`, `dias_a_vencimiento`) serán las más importantes. Es normal. El GPS brilla en **mejorar el top 20 %** y sobre todo en **contratos con historial limpio**.
