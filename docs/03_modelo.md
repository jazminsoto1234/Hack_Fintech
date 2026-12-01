# 3. El modelo

> 🔄 **Actualizado el 29 nov 2026** con la respuesta de Millennium. Reglas vigentes en [`../RETO_EXPLICADO.md`](../RETO_EXPLICADO.md).
> Lo marcado con ⏸️ es una **decisión pendiente del equipo**: no se implementa hasta acordarla.

## 3.1 Lo que hay que definir antes de entrenar

### Qué se predice (regla oficial)
Una fila por **contrato** (Código de cliente), con **una sola fecha de corte: 1 nov 2026**.

`y = 1` si **al menos una** de sus **2 cuotas que vencen entre el 2 y el 15 de nov** se paga con **7+ días de atraso** o **sigue impaga al 30 de nov**; si no, `y = 0`.

- Las reglas (umbral de 7 días, fecha límite del 30 nov, trato de refinanciadas) deben quedar en **configuración**, no fijas en el código: el **lunes 30 nov, 8:00 p. m.** anuncian un cambio de regla.
- Respondido por Millennium (29 nov): los contratos ya atrasados **entran igual** (solo se evalúan las 2 cuotas siguientes), y una cuota que termine **refinanciada cuenta como atraso** en la evaluación.

### Ejemplos para entrenar ✅ (decidido el 29 nov: **regla exacta**, detalle en [08_variables_aprobadas.md](08_variables_aprobadas.md))
La respuesta de noviembre todavía no existe, así que el modelo aprende **repitiendo la misma pregunta en fechas pasadas**, con la **misma regla** que usará Millennium:

- **Corte C** (domingo). Solo se usa información **hasta C**.
- **Cuotas a mirar:** las que vencen entre **C + 1 y C + 14** días (sus 2 cuotas siguientes).
- **`y = 1`** si alguna se completó con **7+ días de atraso** o **no estaba completada a C + 29** días (en el 1 nov: 30 nov = corte + 29).
- **Cortes que cumplen la regla completa con datos hasta el 1 nov:** **6, 13, 20 y 27 de septiembre** (27 sep + 29 = 26 oct). Desde el 4 oct ya faltan días de datos.
- **Limitación aceptada:** pocos ejemplos (~2 000) y poca historia antes de cada corte (1 a 4 semanas). Por eso las variables deben usar **ventanas cortas** (últimos 7 o 14 días) y calcularse **igual** en los cortes de entrenamiento y en el del 1 nov.
- Las columnas del Excel medidas al 1 nov ("N° de pagos", "Días…", "Comentario") **no** se usan tal cual en cortes pasados: se recalculan con las fechas.

### Regla anti-futuro
Toda variable se calcula con datos **anteriores a min(corte, vencimiento)**. Ojo: en el Excel, "N° de pagos", "Días hasta el primer pago" y "Días de atraso" están medidos **al 1 nov**; para fechas de corte anteriores hay que recalcularlos con las fechas.

### Validación
- **Nada de partir al azar.** Validar por tiempo: entrenar con fechas antiguas, probar con recientes.
- **Hueco** entre entrenamiento y prueba igual a la ventana de la etiqueta.
- Métrica principal: **% de atrasados reales que caen en el top 20 %**. Apoyo: PR-AUC.

### Cobertura del GPS
La API cubre del **31 de agosto al 1 de noviembre** (unas 9 semanas). Revisar qué contratos/semanas tienen GPS. Contratos con poca historia → el modelo debe aceptar valores **desconocidos**.

### Unión contrato ↔ carro
Por la columna **"Código de unidad (API)"** del Excel. En los datos hay un código de unidad por cliente; revisar igual si algún carro cambió de contrato.

### Plantilla de entrega
Son **492 contratos**; el Excel tiene **498 clientes**. Revisar cuáles son los 6 de diferencia cuando tengamos la plantilla.

## 3.2 Tipo de modelo

**Recomendado: Gradient Boosting sobre una tabla de variables** (LightGBM, XGBoost o CatBoost).

| Razón | Detalle |
|---|---|
| Estándar en riesgo crediticio tabular | Suele ganar en este tipo de datos |
| **Maneja faltantes de forma nativa** | Encaja con "sin señal ≠ 0 km": el dato queda vacío y el modelo aprende qué significa |
| Encuentra interacciones solo | Ej.: "ya pagó tarde **y** cayó el uso" |
| **Explicable por contrato** (SHAP) | De ahí sale el **motivo** para cobranzas |

- **Además:** regresión logística como base transparente (sirve para el modelo obligatorio de solo pagos).
- **No recomendado:** redes neuronales sobre la secuencia GPS cruda (LSTM/transformers). Con pocos contratos y semanas se sobreajustan y no se explican fácil.

## 3.3 Arquitectura: cómo entra el GPS y cómo se mezcla con pagos

```
Recorridos GPS de la API (crudo)
   ↓ limpiar: duplicados, km (io16/1000), sin totaldistance ni ignition
Tabla DIARIA por carro
   km, horas en movimiento, horas CON señal, nº viajes,
   % nocturno, zonas visitadas, excesos de velocidad
   ↓ día con poca señal → "desconocido" (vacío, no 0)
Ventanas por cada FOTO (contrato, fecha de corte)
   últimos 7 días · últimos 14 días · "su normal" (semanas 3 a 8 atrás)
   ↓
Variables de NIVEL + variables de CAMBIO vs su propio normal
   ↓
   ⊕ se unen con las variables de PAGOS de la misma foto
   ↓
Una sola tabla → un solo Gradient Boosting → probabilidad
   ↓
SHAP → motivo → grupo / tratamiento
```

Esto es **fusión temprana**: pagos y GPS entran juntos a un solo modelo. Es lo más simple y lo que mejor funciona con pocos datos.

**Falta de señal:** los km se calculan **solo sobre horas/días con señal** (ej.: km por hora con señal × 24, o promedio de días con buena cobertura). El % sin señal va como variable aparte.

El catálogo completo de variables está en [04_variables_y_tablas.md](04_variables_y_tablas.md).

## 3.4 Orden de experimentos (también es la historia para el jurado)

| Paso | Modelo | Para qué |
|---|---|---|
| 0 | Regla: ordenar por atraso actual | Piso mínimo |
| 1 | Regresión logística, solo pagos | Base transparente |
| 2 | Gradient Boosting, solo pagos | **El modelo de solo pagos contra el que nos comparan** |
| 3 | Gradient Boosting, pagos + GPS | **Modelo final** |
| 4 | Quitar grupos de variables uno a uno | Demostrar **qué aporta el GPS** |

### Detalles técnicos
- Árboles poco profundos, regularización y **early stopping** con validación por tiempo.
- El desbalance preocupa poco: nos califican por **ordenar**, no por acertar 0/1.
- **Calibrar** al final (ej. isotónica sobre la validación) para que "82 %" signifique ~82 %.
- Antes de entrenar, pasar la tabla por `scripts/3_analizar_correlacion.py` (doc 06) para quitar variables con fuga, inútiles o redundantes.

## 3.5 Del modelo a la bandeja de cobranzas
1. El modelo ordena los 492 contratos; el **top 20 %** es la bandeja de cobranzas.
2. SHAP indica qué variables pesan más en cada contrato.
3. Una tabla simple (configurable) convierte la variable principal en **motivo** y **acción**. Partir de las **acciones base publicadas** por Millennium; ideas en [07_contexto_negocio_y_cobranzas.md](07_contexto_negocio_y_cobranzas.md).
4. Todo pasa por **revisión humana**; tratamientos de ayuda, no sanciones automáticas.

## 3.6 Salida
CSV en el repositorio: `codigo_cliente, fecha_corte, probabilidad`, una fila por cada uno de los **492 contratos**, `fecha_corte = 2026-11-01`, probabilidad de 0 a 1. Una fila sin predicción cuenta como error.
