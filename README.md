# 🚗💸 Del volante a la cuota — equipo Queen Bee (track Fintech)

Predecir qué contratos de leasing de Millennium van a **atrasarse** en sus 2 cuotas del **2 al 15 de noviembre de 2026**, y decirle a cobranzas **qué hacer** con cada caso.

- Reglas del reto (vigentes al 29 nov): [RETO_EXPLICADO.md](RETO_EXPLICADO.md)
- Documentación y decisiones del equipo: [docs/](docs/README.md). Lo decidido y construido está en [docs/08_variables_aprobadas.md](docs/08_variables_aprobadas.md).
- Reporte EDA pre-desarrollo (pagos + GPS y benchmarks): [docs/EDA_Insights_Benchmarks_Millennium.pdf](docs/EDA_Insights_Benchmarks_Millennium.pdf)

> 🔒 Los datos son confidenciales (Ley 29733): `data/`, `*.xlsx`, `*.csv`, `.env` y `api.txt` **no** se suben. La única excepción es la carpeta `predicciones/`, que la entrega exige en el repositorio.

---

## 📁 Estructura

```
hack_fintech/
├── README.md                  ← este archivo
├── RETO_EXPLICADO.md          ← reglas vigentes del reto y entregables
├── reglas.json                ← reglas del negocio (7 días, 29 días, refinanciadas, cortes…). Cambiar AQUÍ si cambia una regla
├── requirements.txt           ← librerías de Python
├── scripts/                   ← flujo de trabajo, en orden (cada script es corto)
│   ├── 1_excel_a_csv.py               Excel → CSV (data/csv/)
│   ├── 2_armar_tabla.py               tabla contrato × corte: 7 variables aprobadas + 12 extra + y
│   ├── 3_analizar_correlacion.py      correlación de cada variable con y
│   ├── 4_descargar_gps.py             (opcional) descarga GPS de la API → data/gps_daily/ y gps_events/
│   ├── 5_procesar_gps.py              variables GPS al corte (sin fuga) → data/tabla_pagos_gps.csv
│   ├── 6_entrenar_modelos.py          validación por tiempo (bloque A flota + bloque B GPS)
│   ├── 7_generar_predicciones.py      CSV de entrega: final y respaldo (492 contratos)
│   ├── 8_generar_bandeja_cobranza.py  bandeja diaria para el ERP (40 clientes/ejecutivo)
│   ├── 9_predicciones_cuota.py        Entregable 2: probabilidad por cuota (702 cuotas, Recall@20 %)
│   ├── ejecutar_todo.py               ★ corre 2, 5, 6, 7, 8 y 9 de punta a punta
│   └── nucleo/                    lógica compartida
│       ├── rutas.py                   rutas del proyecto y lectura de reglas.json
│       ├── excel.py                   conversión del Excel
│       ├── cuotas.py                  lectura de la hoja "Cuotas y pagos"
│       ├── tabla.py                   variables y respuesta y por corte
│       ├── tabla_cuota.py             Entregable 2: una fila por cuota, sin contratos en mora
│       ├── modelo_cuota.py            Entregable 2: modelos y validación con Recall@20 %
│       ├── correlacion.py             AUC, IV, quintiles, estabilidad, fuga, redundancia
│       ├── gps_api.py                 descarga GPS con límite de peticiones y resumen diario
│       ├── gps.py                     variables GPS al corte
│       ├── modelos.py                 modelos, ensambles, validación por tiempo y métricas
│       ├── predicciones.py            CSV final y de respaldo
│       └── cobranza.py                nivel de riesgo, canal, motivo y acción por contrato
├── predicciones/
│   ├── predicciones_contrato.csv     ← Entregable 1: por contrato, solo datos hasta el 1 nov (492)
│   ├── predicciones_cuota.csv        ← Entregable 2: por cuota (702 cuotas de la plantilla nueva)
│   ├── predicciones_solo_pagos.csv   ← Respaldo baseline solo pagos (492 contratos)
│   └── bandeja_cobranzas_erp.csv     ← Motivo, perfil, canal, prioridad diaria y acción ERP
├── docs/                      ← investigación y decisiones (01 a 08)
├── archivo/                   ← scripts viejos (reglas anteriores del reto); no se usan
└── data/                      ← (no se sube) Excel convertido, tablas y reportes
```

## ▶️ Cómo correrlo

Requisitos: Python 3 y el Excel `millennium-cuotas-y-pagos-1nov.xlsx` en la raíz del proyecto.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

```powershell
.\.venv\Scripts\python.exe scripts/1_excel_a_csv.py
.\.venv\Scripts\python.exe scripts/3_analizar_correlacion.py                    # opcional: revisar variables
.\.venv\Scripts\python.exe scripts/4_descargar_gps.py --todos --max-minutos 25   # opcional: completar GPS (MILLENNIUM_API_KEY en .env)
.\.venv\Scripts\python.exe scripts/4_descargar_gps.py --semana-nueva            # opcional: GPS 2-8 nov (MILLENNIUM_API_KEY_NOV en .env)
.\.venv\Scripts\python.exe scripts/ejecutar_todo.py
```

> En Windows, antes de correr: `$env:PYTHONIOENCODING='utf-8'` para que se vean los emojis de la consola.

**Si Millennium cambia una regla** (anuncio del lunes 30 nov, 8:00 p. m.): editar `reglas.json` y volver a correr `.\.venv\Scripts\python.exe scripts/ejecutar_todo.py`.

---

## ✅ Lo que se hizo (29 nov 2026)

### 1. Entender el reto y los datos
- Se confirmó con Millennium (canal de dudas) que los datos son **solo** el Excel "Cuotas y pagos" y la API de GPS, y que hay **una sola fecha de corte: 1 nov**.
- Qué se predice: para cada contrato, si **alguna de sus 2 cuotas del 2–15 nov** se paga con **7+ días de atraso**, **sigue impaga al 30 nov** o **termina refinanciada**.
- Se actualizaron `RETO_EXPLICADO.md` y `docs/01` a `docs/05`. Se agregó `docs/07` con el contexto del negocio (Lizzo, Lizzo Yango) para el pitch y las acciones de cobranza.

### 2. Decisiones del equipo ([docs/08](docs/08_variables_aprobadas.md))

| # | Decisión |
|---|---|
| 1 | **Regla exacta:** repetir la misma pregunta de Millennium en domingos pasados con respuesta conocida: **6, 13, 20 y 27 sep** |
| 2 | **7 variables de pagos**, calculadas solo con fechas ≤ corte |
| 3 | Refinanciadas en la historia: no cuentan como "días sin pagar", pero sí como **señal de dificultad** |
| 4 | `tuvo_refinanciada` **se mantiene** (respaldo del negocio), aunque es poco frecuente |

### 3. Tabla de trabajo (`scripts/2_armar_tabla.py`)
- **2 478 filas:** 1 986 para entrenar (4 cortes de septiembre) + **492 para predecir** (1 nov), justo los 492 contratos de la plantilla.
- Verificada a mano con un cliente en los 5 cortes.

### 4. Correlación (`scripts/3_analizar_correlacion.py`)

| Variable | AUC | Lectura |
|---|---|---|
| `atraso_actual` | 0.79 | Al día: 9 % se atrasa · ya atrasado: 56 % |
| `prom_dias_tarde_14d` | 0.78 | Fuerte |
| `n_cuotas_tarde_14d` | 0.76 | 0 tarde: 7 % · 2 tarde: 53 % |
| `nro_cuota` | 0.61 | **Sorpresa:** los clientes antiguos se atrasan más (36 % vs 18 %) |
| `dias_desde_ultimo_pago`, `tiene_pago_parcial`, `tuvo_refinanciada` | 0.51–0.54 | Débiles para ordenar; útiles como motivo |

### 5. Modelos de solo pagos (`scripts/6_entrenar_modelos.py`)
Validación por tiempo: entrena con 6 y 13 sep, deja de hueco el 20 sep y prueba con el 27 sep.

| Modelo | Captura top 20 % | Precisión top 20 % | AUC |
|---|---|---|---|
| Regla: ordenar por `atraso_actual` | 46 % | 66 % | 0.77 |
| Regresión logística | 53 % | 76 % | 0.82 |
| **LightGBM** | **57 %** (máximo posible ~70 %) | **81 %** | **0.84** |

### 6. CSV de respaldo (`scripts/7_generar_predicciones.py`)
- LightGBM entrenado con los 4 cortes → `predicciones/predicciones_solo_pagos.csv`.
- Formato: `codigo_cliente, fecha_corte (2026-11-01), probabilidad`, con 492 filas y controles automáticos.

---

## ✅ Avances al 30 nov 2026 (tarde)

- **Reglas blindadas y cortes de octubre incorporados (+50 % datos):** se corrigió el filtro de cuotas refinanciadas en `nucleo/tabla.py`, se parametrizaron cortes, folds y umbrales de cobranza en `reglas.json`, y se validó empíricamente que **4 oct y 11 oct** tienen `0` casos ambiguos al 1 nov (2,980 filas etiquetadas + 492 de predicción).
- **Plantilla oficial verificada:** coincidencia 100 % con los 492 contratos (`6` clientes del Excel no tienen cuotas del 2–15 nov).
- **Mejora del modelo de flota completa (POOLED OOT en 3 cortes, 1,491 filas):** el `Ensamble Pagos Mejorado` (19 variables de pagos sin fuga + pesos temporales) supera al baseline de 7 variables en todas las métricas: **59.3 %** vs 58.1 % captura Top 20 %, **85.6 %** vs 84.0 % precisión, **0.866** vs 0.859 AUC, **0.785** vs 0.760 PR-AUC y **35.4 %** vs 32.9 % captura en contratos al día.
- **Telemetría GPS validada (41 unidades, 14.9M+ puntos explorados):**
  - El modelo `Ensamble Pagos + GPS (Top 7)` eleva el desempeño en el subconjunto GPS a **0.889 AUC / 0.843 PR-AUC** (vs 0.887 / 0.829 solo pagos).
  - Hallazgo clave: los futuros morosos conducen más de noche (`17.1 %` vs `14.2 %`) y salen más días (`6.48` vs `5.63 d/sem`), pero con menor eficiencia de jornada (`59.1 %` vs `67.3 %` tiempo en movimiento en clientes al día) y caída de `-19 %` km/día antes de atrasarse.
- **Bandeja accionable para ERP (`predicciones/bandeja_cobranzas_erp.csv`):** 492 contratos priorizados con motivo (TreeSHAP), perfil del vehículo, canal (`Visita + Llamada`, `Llamada urgente`, `Llamada preventiva`, `WhatsApp personalizado / D-1`) y cupo diario de 40 clientes/ejecutivo.

---

## ⏭️ Pendiente

- [x] Comparar el CSV con la **plantilla oficial** de 492 contratos (100 % coincidencia).
- [x] Pipeline **GPS** incremental (`4_descargar_gps.py` + `5_procesar_gps.py`) y prueba en 41 unidades.
- [x] **Motivo + acción** de cobranza por contrato listo para ERP (`bandeja_cobranzas_erp.csv`).
- [ ] Completar descarga GPS del resto de la flota (`4_descargar_gps.py --todos`) si el tiempo/cuota de API lo permite (actualmente `predicciones_contrato.csv` usa el modelo uniforme de flota completa al no cubrir aún ≥90 % de GPS).
- [x] **Cambio de regla (30 nov):** Entregable 2 por cuota (`9_predicciones_cuota.py`, sección `cuota` de `reglas.json`). Pagos: Recall@20 % = 0.68 en validación por tiempo.
- [ ] Confirmar con Millennium si una cuota **refinanciada** del 2–15 nov cuenta como atraso en el Entregable 2 (hoy: sí, `reglas.json` → `cuota.refinanciada_cuenta_como_atraso`).
- [ ] Sumar GPS al Entregable 2 (semana 2–8 nov con el token nuevo) cuando termine la descarga.
- [ ] Entrega: repositorio + video (máx. 1 min) + PDF (máx. 7 láminas), **miércoles 2 dic, 4:00 p. m.**
