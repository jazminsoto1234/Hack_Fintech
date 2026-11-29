# 3. El modelo

## 3.1 Lo que hay que definir antes de entrenar

### Unidad de análisis: la "foto"
Cada fila es **(contrato, fecha de corte)**, igual que `evaluacion`. Para entrenar se generan muchas fotos del pasado (una por contrato por semana), y en cada una **solo** se usa lo que se sabía ese día.

### Etiqueta
`y = 1` si en `estados_semanales` el contrato llega a **7+ días de atraso** en los **14 días después del corte**; si no, `y = 0`. Revisar:
- Cómo calzan las fechas de corte con los días de medición semanal.
- Qué hacer con los contratos que **ya** están en mora al corte (preguntar).
- **Qué % de fotos son 1** (seguramente pocas → datos desbalanceados).

### Regla anti-futuro
Toda variable se calcula con datos **anteriores a min(corte, vencimiento)**. Incluye pagos registrados después del corte y estados semanales posteriores.

### Validación
- **Nada de partir al azar.** Walk-forward: entrenar con cortes antiguos, probar con recientes.
- **Hueco de 2 semanas** entre entrenamiento y prueba (la etiqueta mira 14 días adelante).
- Métrica principal: **% de atrasados reales que caen en el top 20 %**, por cada corte de prueba. Apoyo: PR-AUC.

### Cobertura del GPS
Las tablas empiezan el 2 de marzo; la API cubre del 31 de agosto al 1 de noviembre. Revisar qué contratos/semanas tienen GPS. Contratos nuevos tienen poca historia → el modelo debe aceptar valores **desconocidos**.

### Unión contrato ↔ carro
Por la columna "Código de unidad (API)". Revisar si un carro cambió de contrato o viceversa.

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
Puntos GPS / viajes (crudo)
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
- Antes de entrenar, pasar la tabla por `analizar_correlacion.py` (doc 06) para quitar variables con fuga, inútiles o redundantes.

## 3.5 Del modelo a la bandeja de cobranzas
1. El modelo ordena todos los contratos; el **top 20 %** es la bandeja de la semana.
2. SHAP indica qué variables pesan más en cada contrato.
3. Una tabla simple convierte la variable principal en **motivo** y **grupo** (ej.: caída de km → 🟡 "Bajó su capacidad").
4. Todo pasa por **revisión humana**; tratamientos de ayuda, no sanciones automáticas.
