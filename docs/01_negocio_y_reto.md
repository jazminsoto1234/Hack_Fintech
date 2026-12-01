# 1. El negocio y el reto

> 🔄 **Actualizado el 29 nov 2026** con la respuesta de Millennium en el canal de dudas. Las reglas vigentes están en [`../RETO_EXPLICADO.md`](../RETO_EXPLICADO.md).

## 1.1 Qué hace Millennium
Millennium entrega carros en **leasing** a choferes de Uber, InDrive, Cabify y Yango (marcas **Lizzo** y **Lizzo Yango**). El chofer trabaja con el carro y, con lo que gana, paga una **cuota semanal**. Más detalle en [07_contexto_negocio_y_cobranzas.md](07_contexto_negocio_y_cobranzas.md).

> **El carro es a la vez la garantía y la fuente de ingresos del chofer.** Ese es el punto clave de todo el reto.

## 1.2 El dolor del chofer
- **Ingresos variables y cuota fija.** Hay semanas flojas, se enferma, el carro entra al taller, la app lo bloquea, sube la gasolina.
- **La espiral del atraso.** Mora → más deuda → riesgo de perder el carro, que es justo lo que le da de comer.
- **No avisa a tiempo.** Cuando cobranzas llama, ya está hundido y quedan pocas opciones.

## 1.3 El dolor de Millennium
- Le presta a gente **sin historial crediticio formal**: no puede medir el riesgo como un banco.
- **Cobranza reactiva:** se entera cuando la cuota ya venció. Negociar es más difícil y recuperar el carro sale caro (logística, legal, carro parado que se deprecia).
- **Equipo de cobranzas limitado:** no puede llamar a todos. Necesita saber **a quién llamar primero y qué decirle**.
- **Una mina de oro sin usar:** el GPS de cada carro dice en tiempo real si el chofer está trabajando.

## 1.4 Donde coinciden los dos
Si Millennium detecta la caída **antes** del atraso, puede ofrecer reprogramar, dar un recordatorio o revisar la unidad. Para el chofer es mucho mejor que perder el carro; para Millennium es mucho más barato que recuperarlo.

> **Nuestro producto vende eso: pasar de cobrar tarde a prevenir a tiempo.**

## 1.5 Cómo nos califican (y qué implica)
| Criterio | Qué implica para nosotros |
|---|---|
| Del **20 %** más riesgoso que marquemos, ¿cuántos de los **nuevos** atrasos reales atrapamos? | Lo que importa es **ordenar bien** los 492 contratos, más que la probabilidad exacta |
| Mejora vs. **modelo de solo pagos** | Tenemos que construir ese modelo base y mostrar cuánto suma el GPS |
| **Utilidad para cobranzas** | Cada alerta necesita un motivo y una acción entendibles sin explicación |
| **Adaptación al cambio de regla** (lunes 30 nov, 8:00 p. m.) | Las reglas (7 días, definición de atraso, refinanciadas, acciones) deben ser **configurables**, no fijas en el código |

## 1.6 Preguntas para los organizadores

**Ya respondidas (29 nov):**
- ~~¿El top 20 % se mide por cada fecha de corte?~~ → Hay **una sola fecha de corte**: 1 nov 2026.
- ~~¿Los contratos ya en mora entran en la evaluación?~~ → Van **todos** en el CSV (492); una fila sin predicción cuenta como error.
- ~~¿Qué datos hay?~~ → **Solo** el Excel "Cuotas y pagos" (con Diccionario y Definiciones) y la API de recorridos.

- ~~¿Un contrato ya atrasado al 1 nov cuenta como "nuevo atraso"?~~ → **Sí**, si alguna de sus 2 cuotas del 2–15 nov se atrasa 7+ días o sigue impaga al 30 nov. Lo anterior al corte es historia.
- ~~¿Una cuota refinanciada cuenta como atraso?~~ → **En la evaluación, sí.** En la historia no es impaga "sin gestión", pero es señal de dificultad. Se aprueba 5–7 días después del vencimiento.

**Criterio propio:**
- "Antes del vencimiento **y** de la fecha de corte": por seguridad usamos **la fecha más temprana de las dos**.

## 1.7 Cambios en el repo (plan)
- **`.gitignore`:** hoy ignora `*.csv`. Las predicciones **deben ir en el repositorio**, así que hay que agregar una excepción **solo para el archivo de predicciones**, nunca para datos.
- **`scripts/1_excel_a_csv.py`:** sirve tal cual. El Excel trae la columna **"Código de unidad (API)"**, que es la llave para el GPS.
- **Etapas:**
  1. **Descarga del GPS:** una sola vez (31 ago – 1 nov), guardada en local, respetando el límite de 240 peticiones/min compartido. La API key va en `.env`.
  2. **Limpieza:** quitar duplicados; `io16` en metros → km; `distance` ya está en km; **no** usar `totaldistance` ni `ignition`; marcar huecos sin señal.
  3. **Señales** por contrato, cortadas en la fecha correcta (nada posterior al 1 nov).
  4. **Etiqueta** con las fechas de pago de la hoja "Cuotas y pagos". ⏸️ *Cómo armar ejemplos de entrenamiento con fechas pasadas: por decidir con el equipo.*
  5. **Modelo base de solo pagos**, luego **pagos + GPS**, y comparar.
  6. **Predicciones** para los 492 contratos de la plantilla → `codigo_cliente, fecha_corte (2026-11-01), probabilidad`.
  7. **Reglas de motivo → acción** para cobranzas (partir de las **acciones base publicadas**).
  8. **Entrega:** repositorio + video de 1 min + PDF de máx. 7 láminas, antes del **miércoles 2 dic, 4:00 p. m.**

## 1.8 Trampas que más equipos van a pisar
1. **Fuga de futuro:** cualquier dato posterior al corte descalifica la solución.
2. **Validar al azar:** hay que validar **por tiempo** (entrenar con fechas viejas, probar con recientes), aunque la entrega tenga un solo corte.
3. **Sin señal ≠ 0 km:** el hueco es "desconocido", no cero.
4. **Comparar al carro consigo mismo:** "hace 50 cuando antes hacía 180" vale más que "hace 50".
5. **Lo que importa es el orden**, no que la probabilidad sea exacta.
6. **Tener la comparación con el modelo de solo pagos** a mano para el pitch.

## 1.9 Orden de trabajo sugerido
1. Entender y limpiar datos (hoja "Cuotas y pagos" primero).
2. Etiqueta + modelo base solo pagos → **ya hay un CSV válido de respaldo**.
3. Sumar GPS y medir cuánto mejora el top 20 %.
4. Reglas de motivo y acción (configurables, por el cambio de regla).
5. Video de 1 min + PDF de 7 láminas con tarjetas de ejemplo.
