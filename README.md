# 🚗💸 Del volante a la cuota — equipo Queen Bee (track Fintech)

Predecir qué contratos de leasing de Millennium van a **atrasarse** en sus 2 cuotas del **2 al 15 de noviembre de 2026**, y decirle a cobranzas **qué hacer** con cada caso.

- Reglas del reto (vigentes al 29 nov): [RETO_EXPLICADO.md](RETO_EXPLICADO.md)
- Documentación y decisiones del equipo: [docs/](docs/README.md). Lo decidido y construido está en [docs/08_variables_aprobadas.md](docs/08_variables_aprobadas.md).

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
│   ├── 1_excel_a_csv.py           Excel → CSV (data/csv/)
│   ├── 2_armar_tabla.py           tabla contrato × corte: 7 variables + y
│   ├── 3_analizar_correlacion.py  correlación de cada variable con y
│   ├── 4_entrenar_modelos.py      entrena y evalúa los modelos de solo pagos
│   ├── 5_generar_predicciones.py  CSV de entrega (492 contratos)
│   └── nucleo/                    lógica compartida
│       ├── rutas.py                   rutas del proyecto y lectura de reglas.json
│       ├── excel.py                   conversión del Excel
│       ├── cuotas.py                  lectura de la hoja "Cuotas y pagos"
│       ├── tabla.py                   variables y respuesta y por corte
│       ├── correlacion.py             AUC, IV, quintiles, estabilidad, fuga, redundancia
│       └── modelos.py                 modelos, validación por tiempo y métricas
├── predicciones/
│   └── predicciones_solo_pagos.csv   ← CSV de respaldo para la entrega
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
.\.venv\Scripts\python.exe scripts/2_armar_tabla.py
.\.venv\Scripts\python.exe scripts/3_analizar_correlacion.py
.\.venv\Scripts\python.exe scripts/4_entrenar_modelos.py
.\.venv\Scripts\python.exe scripts/5_generar_predicciones.py
```

> En Windows, antes de correr: `$env:PYTHONIOENCODING='utf-8'` para que se vean los emojis de la consola.

**Si Millennium cambia una regla** (anuncio del lunes 30 nov, 8:00 p. m.): editar `reglas.json` y volver a correr los pasos 2 a 5.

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

### 5. Modelos de solo pagos (`scripts/4_entrenar_modelos.py`)
Validación por tiempo: entrena con 6 y 13 sep, deja de hueco el 20 sep y prueba con el 27 sep.

| Modelo | Captura top 20 % | Precisión top 20 % | AUC |
|---|---|---|---|
| Regla: ordenar por `atraso_actual` | 46 % | 66 % | 0.77 |
| Regresión logística | 53 % | 76 % | 0.82 |
| **LightGBM** | **57 %** (máximo posible ~70 %) | **81 %** | **0.84** |

### 6. CSV de respaldo (`scripts/5_generar_predicciones.py`)
- LightGBM entrenado con los 4 cortes → `predicciones/predicciones_solo_pagos.csv`.
- Formato: `codigo_cliente, fecha_corte (2026-11-01), probabilidad`, con 492 filas y controles automáticos.

---

## ⏭️ Pendiente

- [ ] Comparar el CSV con la **plantilla oficial** de 492 contratos.
- [ ] **GPS:** descargar la API una vez (31 ago – 1 nov) y **proponer** variables de uso del carro.
- [ ] Modelo **pagos + GPS** y comparar contra el de solo pagos (57 %).
- [ ] **Motivo + acción** de cobranza por contrato (partir de las acciones base publicadas; ideas en `docs/07`).
- [ ] Incorporar el **cambio de regla** (lunes 30 nov, 8:00 p. m.).
- [ ] Entrega: repositorio + video (máx. 1 min) + PDF (máx. 7 láminas), **miércoles 2 dic, 4:00 p. m.**
