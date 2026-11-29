# 🚗💸 Reto "Del volante a la cuota" — explicado fácil

> **Premio (Track dorado):** S/ 1 000 al equipo ganador + carta oferta de trabajo para cada integrante.

---

## 1. La historia en 30 segundos

**Millennium** es una empresa que **alquila carros a largo plazo (leasing)** a choferes de taxi por aplicativo (Uber, InDrive, Cabify, etc.).

- El chofer **trabaja con el carro** → gana plata → **paga su cuota semanal/mensual** a Millennium.
- Cada carro tiene un **GPS** que manda datos todo el tiempo: dónde está, qué tan rápido va, cuántos km recorre…

**La idea que hay que comprobar (o desmentir):**
> *"Antes de que un chofer deje de pagar, su forma de usar el carro cambia."*

Ejemplo intuitivo: si un chofer que antes manejaba 200 km al día de pronto maneja 30 km al día, probablemente está ganando menos… y pronto no podrá pagar.

**Tu misión:** usar los datos del GPS + el historial de pagos para **predecir qué contratos se van a atrasar 7 días o más en las próximas 2 semanas**, y decirle al equipo de cobranzas **qué hacer con cada caso**.

---

## 2. Diccionario de palabras raras 📖

| Palabra | Qué significa en cristiano |
|---|---|
| **Telemetría** | "Medir a distancia". Son los datos que el carro envía solo, automáticamente, por el GPS: ubicación, velocidad, km recorridos, si está encendido, etc. Es como si el carro "reportara" lo que hace sin que nadie lo pregunte. |
| **Rastreador** | El dispositivo GPS físico instalado en el carro. Hay **2 modelos** distintos (pueden reportar datos un poco diferente). |
| **Leasing** | Alquiler a largo plazo con opción de quedarte con el carro al final. Pagas cuotas como si fuera un préstamo. |
| **Cuota** | El pago periódico que el chofer debe hacer. |
| **Vencimiento** | La fecha límite para pagar una cuota. |
| **Atraso / mora** | Cuando pagas después de la fecha límite. "7 días de atraso" = pagó (o aún no paga) 7+ días tarde. |
| **Cobranzas** | El equipo que se encarga de que la gente pague: llama, manda mensajes, negocia, etc. |
| **Contrato** | El acuerdo de leasing de **un carro** con **un chofer**. Se identifica con `id_contrato`. |
| **Fecha de corte** | El "día de la foto": el momento en que haces la predicción. Solo puedes usar información **anterior** a esa fecha. |
| **Perfil** | Una "descripción tipo" del uso del carro. Ej.: "conductor nocturno", "trabaja solo fines de semana". |
| **Ignition** | Campo que dice si el motor está encendido. **⚠️ No es confiable** — no lo uses. |
| **Odómetro (`io16`)** | El contador de distancia total del carro. Viene **en metros**. |
| **`distance`** | Distancia recorrida entre reportes. Viene **en kilómetros**. |
| **`totaldistance`** | Otro campo de distancia. **❌ No lo uses.** |

---

## 3. Los datos que te dan 🗂️

Seis tablas (todas anonimizadas = sin nombres reales):

| Tabla | Qué tiene |
|---|---|
| `viajes` | Cada viaje/trayecto del carro (km, duración, horario…). |
| `puntos_gps` | Una **muestra** de los puntos individuales del GPS (posición, velocidad…). |
| `contratos` | Info de cada contrato (producto A/B/C, fechas, etc.). |
| `pagos` | Historial de pagos de cada contrato. |
| `estados_semanales` | **La verdad sobre el atraso**: una vez por semana dice cuántos días de atraso tenía cada contrato. |
| `evaluacion` | Las filas (contrato + fecha de corte) a las que **tú debes ponerles una probabilidad**. |

Además hay una **API** para descargar el recorrido GPS de cada unidad:

- `GET /api/integrations/v1/code/{code}` con header `X-API-Key`.
- `{code}` = columna **"Código de unidad (API)"** del Excel.
- Rango: 31 ago – 1 nov 2026.
- Límite: **240 peticiones por minuto, compartido con todos los equipos** → descarga una vez y **guarda los datos localmente**.

📅 El GPS empieza el **2 de marzo de 2026**. Las **últimas 6 semanas** están reservadas para la evaluación.

---

## 4. ⚠️ Trampas en los datos (léelas sí o sí)

1. **Silencio ≠ carro apagado.** Si el GPS no manda nada por horas, puede ser que **perdió señal o se desconectó**. No asumas que el carro no se movió.
2. **No confíes en `ignition`.** Para saber si el carro se usó, mira **velocidad y movimiento**.
3. **Unidades:** `distance` = km, `io16` = metros. **No uses `totaldistance`.**
4. **Ubicación** llega como **zona** (no coordenadas exactas). **El atraso** se mide **1 vez por semana**.
5. **Para saber si hubo atraso** usa `estados_semanales`, **NO** `se_cobro_mora`.
6. Hay **3 productos** (A, B, C), **2 modelos de rastreador** y **reportes duplicados** (el mismo dato aparece repetido → hay que limpiarlo).

---

## 5. Reglas del reto 📏

1. **No ver el futuro (corte temporal).** Para cada predicción solo puedes usar datos **anteriores** a la fecha de vencimiento de la cuota **y** a la fecha de corte. Si usas datos posteriores → **te descalifican la solución**.
2. **Sin señal no es inactividad.** Un hueco sin datos **no** se cuenta como "0 km" ni se deja como vacío sin más: hay que tratarlo como "dato desconocido".
3. **El perfil es del carro/contrato**, no de la persona. No hablas de "Juan es irresponsable", hablas de "este vehículo redujo su uso 60 %".
4. **Habrá un cambio sorpresa** en una regla de negocio durante el evento. Hay que adaptarse antes del cierre. 👀

---

## 6. Qué tienes que entregar 📦

| Prioridad | Entregable |
|---|---|
| ✅ **Obligatorio** | Un **CSV** con columnas: `id_contrato`, `fecha_corte`, `probabilidad` (de llegar a 7+ días de atraso en las 2 semanas siguientes) — **para todas las filas de `evaluacion`**. |
| ⭐ Recomendado | Para cada contrato en alerta: **motivo** (por qué) + **acción de cobranza** (qué hacer). |
| ⭐ Recomendado | Explicación **en lenguaje de negocio** de las señales/perfiles que usaste. |
| 🏆 Bonus | **Un hallazgo** en los datos que cambiaría cómo opera el leasing. |

Ejemplo de cómo se vería el CSV:

```csv
id_contrato,fecha_corte,probabilidad
C001,2026-10-05,0.82
C002,2026-10-05,0.07
```

Ejemplo de alerta útil para cobranzas:

> **Contrato C001 — Riesgo alto (82 %)**
> **Motivo:** los km diarios cayeron de 180 a 40 en las últimas 2 semanas y ya pagó tarde la cuota anterior.
> **Acción:** llamar esta semana para ofrecer reprogramar la cuota antes del vencimiento.

---

## 7. Cómo te califican 🎯

1. **Anticipación:** del **20 % de contratos que marques como más riesgosos**, ¿cuántos de los que **realmente** se atrasaron estaban ahí? (Cuantos más "atrapes", mejor.)
2. **Mejora vs. modelo de solo pagos:** tu modelo con GPS debe ganarle a uno que solo mira pagos.
3. **Utilidad para cobranzas:** cada alerta, motivo y acción se entienden **sin que nadie te lo explique**.

> 💡 Traducción: no basta con un modelo preciso. Tiene que ser **accionable**. Un dashboard bonito que solo muestra el pasado o un "clustering" que no le sirve a cobranzas **no resuelve el reto**.

---

## 8. Ideas de señales para construir 💡

- **Km por día** (y su cambio vs. semanas anteriores).
- **Horas activas** por día.
- **Días trabajados** por semana.
- **Horarios** (¿trabaja de noche? ¿cambió su horario?).
- **Zonas** (¿dejó de ir a zonas de alta demanda?).
- **Excesos de velocidad**.
- **Conducción nocturna**.
- **Horas/días sin señal** (posible desconexión del GPS = alerta en sí misma).
- **Historial de pagos**: atrasos previos, cuántos días tarde paga en promedio, tendencia.

La clave está en **los cambios** (tendencias), no solo en los valores absolutos.

---

## 9. Uso responsable de los datos 🔒

- Son **datos de personas reales** (Ley 29733 de Protección de Datos Personales, Perú), aunque estén anonimizados.
- Úsalos **solo para este reto y durante el evento**.
- **No** los subas a servicios no autorizados **ni a GitHub/control de versiones** (añade la carpeta de datos al `.gitignore`).
- **No** intentes identificar clientes ni reconstruir domicilios o rutinas.
- Al terminar, **borra tus copias**.
- Las acciones propuestas son **gestiones de cobranza**; ninguna sanción se aplica sin revisión humana.

---

## 10. Plan de ataque sugerido 🗺️

1. **Explorar y limpiar** los datos (quitar duplicados, unificar unidades, marcar huecos sin señal).
2. **Descargar el GPS de la API una sola vez** y guardarlo local (respetando el límite).
3. **Construir señales por contrato y por semana**, usando solo datos anteriores a la fecha de corte.
4. **Crear la etiqueta** con `estados_semanales`: ¿llegó a 7+ días de atraso en las 2 semanas siguientes?
5. **Entrenar un modelo base solo con pagos** → luego **uno con pagos + GPS** y comparar.
6. **Generar el CSV de predicciones** para `evaluacion`.
7. **Traducir a acciones:** reglas simples de motivo → acción para cobranzas.
8. **Buscar el hallazgo bonus** y preparar la presentación.
9. **Estar atentos al cambio de regla** que anunciarán durante el evento.
