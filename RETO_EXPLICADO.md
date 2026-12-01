# 🚗💸 Reto "Del volante a la cuota" — explicado fácil

> **Premio (Track dorado):** S/ 1 000 al equipo ganador + carta oferta de trabajo para cada integrante.

> 🔄 **Actualizado el 29 nov 2026** con la respuesta de Millennium en el canal de dudas.
> Esa respuesta **reemplaza** varias partes de la página original del reto (cortes semanales, las 6 tablas, `estados_semanales`, `evaluacion`).
> Si algo de este archivo contradice a `docs/01`, `docs/03` o `docs/04`, **manda este archivo**: esos docs se escribieron con la versión anterior.

---

## 1. La historia en 30 segundos

**Millennium** es una empresa que **alquila carros a largo plazo (leasing)** a choferes de taxi por aplicativo (Uber, InDrive, Cabify, Yango, etc.). Más contexto del negocio en [docs/07_contexto_negocio_y_cobranzas.md](docs/07_contexto_negocio_y_cobranzas.md).

- El chofer **trabaja con el carro** → gana plata → **paga su cuota semanal** a Millennium.
- Cada carro tiene un **GPS** que manda datos: dónde está, qué tan rápido va, cuántos km recorre…

**La idea que hay que comprobar (o desmentir):**
> *"Antes de que un chofer deje de pagar, su forma de usar el carro cambia."*

**Tu misión (regla vigente):**
> Para **cada contrato**, dar la **probabilidad** de que **al menos una de sus 2 cuotas** que vencen **entre el 2 y el 15 de noviembre** se pague con **7 o más días de atraso**, **o siga impaga al 30 de noviembre**.

Y decirle al equipo de cobranzas **qué hacer con cada caso**.

En simple:

| Situación de las 2 cuotas del 2–15 nov | Respuesta |
|---|---|
| Alguna se paga con 7+ días de atraso | **1** (atraso) |
| Alguna sigue sin pagar al 30 nov | **1** (atraso) |
| Alguna termina **refinanciada** | **1** (atraso) |
| Las dos se pagan a tiempo o con menos de 7 días de atraso | **0** |

---

## 2. Diccionario de palabras raras 📖

| Palabra | Qué significa en cristiano |
|---|---|
| **Telemetría** | Datos que el carro envía solo por el GPS: ubicación, velocidad, km, etc. |
| **Rastreador** | El dispositivo GPS instalado en el carro. |
| **Leasing** | Alquiler a largo plazo; al final el carro es del chofer. Se paga en cuotas. |
| **Cuota** | El pago **semanal** que el chofer debe hacer. |
| **Fecha esperada de pago** | La fecha límite para pagar una cuota (vencimiento). |
| **Atraso / mora** | Pagar después de la fecha límite. **"7 días de atraso"** = pagó (o aún no paga) 7+ días tarde. |
| **Cobranzas** | El equipo que se encarga de que la gente pague: llama, manda mensajes, negocia. |
| **Contrato** | El acuerdo de leasing de **un carro** con **un chofer**. Se identifica con el **Código de cliente** (ej. `CLI10027`). |
| **Fecha de corte** | El "día de la foto": **domingo 1 de noviembre de 2026**. Es **la única**. Solo se usa información **anterior** a esa fecha. |
| **Cuota fraccionada** | Pagada en partes con un acuerdo de pago. El atraso se mide hasta el último pago. |
| **Cuota refinanciada** | No tiene pagos, pero el cliente sí pagó la siguiente. Se reprogramó con Millennium; se aprueba **5 a 7 días después del vencimiento**. **En la historia** (hasta el 1 nov) no es una impaga "sin gestión", pero **sí es señal de dificultad**. **En la evaluación** (cuotas del 2–15 nov) **cuenta como atraso**. |
| **Odómetro (`io16`)** | Contador de distancia total del carro, **en metros**. |
| **`distance`** | Distancia entre reportes, **en kilómetros**. |
| **`totaldistance`** | **❌ No lo uses.** |
| **Ignition** | Si el motor está encendido. **⚠️ No es confiable**, no lo uses. |

---

## 3. Los datos que tenemos 🗂️

**Solo hay dos fuentes** (confirmado por Millennium):

| Fuente | Qué tiene |
|---|---|
| **Excel `millennium-cuotas-y-pagos-1nov.xlsx`** | 3 hojas: **Cuotas y pagos** (una fila por cuota), **Diccionario** (qué es cada columna) y **Definiciones** (reglas del negocio). Convertido a CSV en `data/csv/` con `scripts/1_excel_a_csv.py`. |
| **API de recorridos GPS** | `GET /api/integrations/v1/code/{code}` con header `X-API-Key`. `{code}` = columna **"Código de unidad (API)"**. Rango: **31 ago – 1 nov 2026**. |

- Ambas fuentes llegan **hasta antes del 1 de noviembre**.
- La API tiene un límite de **240 peticiones por minuto compartido con todos los equipos** → descargar **una vez** y guardar en local.
- La hoja **Cuotas y pagos** tiene cuotas que vencen del **31 ago al 15 nov**:
  - **31 ago – 1 nov:** historia (ya sabemos qué pasó).
  - **2 – 15 nov:** las cuotas a predecir (si muestran un pago, es un pago adelantado hecho antes del 1 nov).

> ❌ **Ya no aplican** (eran de la página original): las tablas `viajes`, `puntos_gps`, `contratos`, `pagos`, `estados_semanales` y `evaluacion`, ni el campo `se_cobro_mora`.

---

## 4. ⚠️ Trampas en los datos (léelas sí o sí)

1. **Silencio ≠ carro apagado.** Si el GPS no manda nada por horas, puede ser falta de señal o desconexión.
2. **No confíes en `ignition`.** Para saber si el carro se usó, mira **velocidad y movimiento**.
3. **Unidades:** `distance` = km, `io16` = metros. **No uses `totaldistance`.**
4. **Ubicación** llega como **zona**, no como coordenadas exactas.
5. **Reportes duplicados** en el GPS: hay que limpiarlos. Hay **2 modelos de rastreador**.
6. **Columnas del Excel medidas al 1 nov:** "N° de pagos", "Días hasta el primer pago" y "Días de atraso" reflejan cómo estaba todo **el 1 de noviembre**. Ojo al usarlas para simular fechas anteriores.
7. **Textos en columnas de números/fechas:** «Sin pagos al 1 nov», «No completada al 1 nov», «No aplica».

---

## 5. Reglas del reto 📏

1. **No ver el futuro (corte temporal).** Solo se usa información anterior al vencimiento de la cuota **y** a la fecha de corte. Si se usan datos posteriores → **se anula la solución analítica**.
2. **Sin señal no es inactividad.** Un hueco sin datos **no** se cuenta como "0 km" ni como vacío sin más: es "dato desconocido".
3. **El perfil es del carro/contrato**, no de la persona. No "Juan es irresponsable", sino "este vehículo redujo su uso 60 %".
4. **Cambio sorpresa de regla:** se anuncia el **lunes 30 de noviembre a las 8:00 p. m.** por el canal. Todos deben incorporarlo antes del cierre.
   - Evalúan **qué tan fácil** resulta adaptar la solución, no solo si se logra.
   - 👉 Las reglas (umbral de 7 días, definición de atraso, trato de refinanciadas, acciones) deben ser **fáciles de cambiar**, **no fijas en el código** (por ejemplo, en un archivo de configuración).

---

## 6. Qué tenemos que entregar 📦

### 📅 Plazo
**Miércoles 2 de diciembre, 4:00 p. m. (hora de Lima)**, en la página **«Mi equipo»** de la plataforma. **Los commits posteriores no cuentan.**

### Entregables

| Prioridad | Entregable | Detalle |
|---|---|---|
| ✅ **Obligatorio** | **Repositorio** | Con el código y **las predicciones** dentro. |
| ✅ **Obligatorio** | **CSV de predicciones** | Va en el repositorio. Formato abajo. |
| ✅ **Obligatorio** | **Video demo** | Máximo **1 minuto**. |
| ✅ **Obligatorio** | **Láminas en PDF** | Máximo **7 láminas**. |
| ⭐ Recomendado | **Motivo + acción de cobranza** por cada contrato en alerta | Pueden usar las **acciones base publicadas** o proponer otras que respeten las reglas. |
| ⭐ Recomendado | **Explicación en lenguaje de negocio** de las señales o perfiles usados | |
| 🏆 Bonus | **Un hallazgo** en los datos que cambiaría la forma de operar el leasing | Va **en la misma entrega** (láminas, video o repositorio; formato libre). Sin puntaje fijo: el jurado lo valora de forma cualitativa. Debe tener **evidencia** y decir **qué cambiaría en la operación**. |

### Formato del CSV de predicciones

- **Una fila por contrato.** Usar la **plantilla con los 492 contratos**.
- **Una fila sin predicción cuenta como error.**
- Columnas:

```csv
codigo_cliente,fecha_corte,probabilidad
CLI10027,2026-11-01,0.82
CLI10243,2026-11-01,0.07
```

| Columna | Valor |
|---|---|
| `codigo_cliente` | El Código de cliente del Excel |
| `fecha_corte` | Siempre `2026-11-01` |
| `probabilidad` | Número de 0 a 1 |

> ⚠️ El `.gitignore` ignora todos los `*.csv`. Para que las predicciones queden en el repositorio hay que agregar una **excepción solo para ese archivo**, nunca para los datos.

### Ejemplo de alerta útil para cobranzas

> **Contrato CLI10027 — Riesgo alto (82 %)**
> **Motivo:** los km diarios cayeron de 180 a 40 en las últimas 2 semanas y ya pagó tarde la cuota anterior.
> **Acción:** llamar esta semana para ofrecer apoyo antes del vencimiento.

### 🏁 Después de la entrega
- Millennium elige **5 finalistas** del track Fintech.
- Se anuncian el **sábado 5 de diciembre** en la **Gran Final (FIIS – UNI)**.
- **4 minutos de pitch + 2 minutos de preguntas.**

---

## 7. Cómo nos califican 🎯

1. **Anticipación:** del **20 % de contratos marcados como más riesgosos**, ¿cuántos de los **nuevos** atrasos reales quedaron dentro?
2. **Mejora vs. modelo de solo pagos:** el modelo con GPS debe ganarle a uno que solo mira el historial de pagos.
3. **Utilidad para cobranzas:** cada alerta, motivo y acción se entienden **sin ayuda**.
4. **Adaptación al cambio de regla:** qué tan fácil se incorpora la regla nueva.

> 💡 No basta con un modelo preciso: tiene que ser **accionable**. Un tablero que solo describe el pasado o un agrupamiento que no sirve a cobranzas **no resuelve el reto**.

---

## 8. Ideas de señales 💡

- **Km por día** (y su cambio vs. semanas anteriores).
- **Horas activas** por día y **días trabajados** por semana.
- **Horarios** (¿trabaja de noche? ¿cambió su horario?).
- **Zonas** (¿dejó de ir a zonas de alta demanda?).
- **Excesos de velocidad** y **conducción nocturna**.
- **Horas/días sin señal** (posible desconexión del GPS = alerta en sí misma).
- **Historial de pagos**: atrasos previos, cuántos días tarde paga, pagos parciales, tendencia.

La clave está en **los cambios** (tendencias), no solo en los valores absolutos.

---

## 9. Uso responsable de los datos 🔒

- Son **datos de personas reales** (Ley 29733), aunque estén anonimizados.
- Úsalos **solo para este reto y durante el evento**.
- **No** los subas a servicios no autorizados **ni a GitHub** (la carpeta `data/` y los `.xlsx`/`.csv` están en `.gitignore`).
- **No** intentes identificar clientes ni reconstruir domicilios o rutinas.
- Al terminar, **borra tus copias**.
- Las acciones propuestas son **gestiones de cobranza**; ninguna sanción se aplica sin revisión de una persona.

---

## 10. Dudas pendientes ❓

| Duda | Estado |
|---|---|
| ~~¿Los contratos que ya tienen 7+ días de atraso al 1 nov cuentan como "nuevo atraso"?~~ | ✅ **Respondida (29 nov):** solo se evalúan las 2 cuotas del 2–15 nov. Cualquier atraso de 7+ días en ellas (o impaga al 30 nov) es "nuevo atraso", **aunque el contrato ya estuviera atrasado**. Lo anterior al corte es historia para predecir. Entran **todos** los contratos. |
| ~~Si una de las 2 cuotas del 2–15 nov queda refinanciada, ¿cuenta como atraso?~~ | ✅ **Respondida (29 nov):** **sí cuenta como atraso**. Lo que se quiere anticipar es que el cliente no pueda pagar a tiempo. |
| La plantilla tiene **492 contratos** y el Excel **498 clientes**. ¿Cuáles son los 6 de diferencia? | Revisar cuando tengamos la plantilla. |
| ¿Cuáles son las **acciones base de cobranza** publicadas? | Revisar en la plataforma. |
| ¿Cuál es el **cambio de regla**? | Se anuncia el lunes 30 nov, 8:00 p. m. |
