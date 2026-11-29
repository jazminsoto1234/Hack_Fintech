# 1. El negocio y el reto

## 1.1 Qué hace Millennium
Millennium entrega carros en **leasing** a choferes de Uber, InDrive y Cabify. El chofer trabaja con el carro, y con lo que gana paga la cuota.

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
| Del **20 %** más riesgoso que marquemos, ¿cuántos atrasados reales atrapamos? | Lo que importa es **ordenar bien**, más que la probabilidad exacta |
| Mejora vs. **modelo de solo pagos** | Tenemos que construir ese modelo base y mostrar cuánto suma el GPS |
| **Utilidad para cobranzas** | Cada alerta necesita un motivo y una acción entendibles sin explicación |

## 1.6 Preguntas para los organizadores
1. El top 20 %, ¿se mide **por cada fecha de corte** o sobre todo junto?
2. ¿Los contratos que **ya** están en mora en la fecha de corte entran en la evaluación?
3. "Antes del vencimiento **y** de la fecha de corte": ¿qué vencimiento exactamente? Por seguridad usamos **la fecha más temprana de las dos**.

## 1.7 Cambios en el repo (plan)
- **`.gitignore`:** hoy ignora `*.csv`, así que el CSV final también quedaría fuera. Si se quiere versionar, agregar una excepción **solo para el archivo de predicciones**, nunca para datos.
- **`excel_a_csv.py`:** sirve tal cual. El Excel trae la columna **"Código de unidad (API)"**, que es la llave para el GPS.
- **Etapas nuevas:**
  1. **Descarga del GPS:** una sola vez, guardada en local, respetando el límite de 240 peticiones/min compartido. La API key va en `.env`.
  2. **Limpieza:** quitar duplicados; `io16` en metros → km; `distance` ya está en km; **no** usar `totaldistance` ni `ignition`; marcar huecos sin señal.
  3. **Señales** por contrato y semana, cortadas en la fecha correcta.
  4. **Etiqueta** con `estados_semanales` (no `se_cobro_mora`).
  5. **Modelo base de solo pagos**, luego **pagos + GPS**, y comparar.
  6. **Predicciones** para `evaluacion` → `id_contrato, fecha_corte, probabilidad`.
  7. **Reglas de motivo → acción** para cobranzas.

## 1.8 Trampas que más equipos van a pisar
1. **Fuga de futuro:** cualquier dato posterior al corte descalifica la solución.
2. **Validar al azar:** hay que validar **por tiempo** (entrenar en cortes viejos, probar en recientes).
3. **Sin señal ≠ 0 km:** el hueco es "desconocido", no cero.
4. **Comparar al carro consigo mismo:** "hace 50 cuando antes hacía 180" vale más que "hace 50".
5. **Lo que importa es el orden**, no que la probabilidad sea exacta.
6. **Tener la comparación con el modelo de solo pagos** a mano para el pitch.

## 1.9 Orden de trabajo sugerido
1. Entender y limpiar datos (pagos y estados primero).
2. Etiqueta + modelo base solo pagos → **ya hay un CSV válido de respaldo**.
3. Sumar GPS y medir cuánto mejora el top 20 %.
4. Reglas de motivo y acción.
5. Pitch con tarjetas de ejemplo.
