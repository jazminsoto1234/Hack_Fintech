# Reporte de correlación con el target

- Filas: 1,986 · Tasa de atraso: 27.1%
- Umbrales: fuga segura AUC ≥ 0.95 · sospecha AUC ≥ 0.85 o IV ≥ 0.5 · sin poder IV < 0.02 y AUC < 0.53 · redundancia |r| ≥ 0.9 · vacíos > 95%

## ⚠ Posible fuga de futuro (revisar SIEMPRE a mano)

| variable | iv | auc_fuerza | direccion | pct_vacios | motivo |
|---|---|---|---|---|---|
| prom_dias_tarde_14d | 1.780 | 0.776 | + | 0.158 | ⚠ posible FUGA DE FUTURO (AUC=0.78, IV=1.78): revisar que solo use datos anteriores al corte; los vacíos tienen otra tasa de atraso: el 'vacío' informa (no imputar con 0) |
| n_cuotas_tarde_14d | 1.103 | 0.763 | + | 0.000 | ⚠ posible FUGA DE FUTURO (AUC=0.76, IV=1.10): revisar que solo use datos anteriores al corte |
| atraso_actual | 1.004 | 0.792 | + | 0.000 | ⚠ posible FUGA DE FUTURO (AUC=0.79, IV=1.00): revisar que solo use datos anteriores al corte |

## ✅ Se mantienen

| variable | iv | auc_fuerza | direccion | pct_vacios | motivo |
|---|---|---|---|---|---|
| dias_desde_ultimo_pago | 0.354 | 0.544 | + | 0.096 | los vacíos tienen otra tasa de atraso: el 'vacío' informa (no imputar con 0) |
| nro_cuota | 0.185 | 0.610 | + | 0.000 | ok |
| tiene_pago_parcial | 0.044 | 0.532 | + | 0.000 | ok |

## 🔎 Revisar

| variable | iv | auc_fuerza | direccion | pct_vacios | motivo |
|---|---|---|---|---|---|
| prom_dias_tarde_14d | 1.780 | 0.776 | + | 0.158 | ⚠ posible FUGA DE FUTURO (AUC=0.78, IV=1.78): revisar que solo use datos anteriores al corte; los vacíos tienen otra tasa de atraso: el 'vacío' informa (no imputar con 0) |
| n_cuotas_tarde_14d | 1.103 | 0.763 | + | 0.000 | ⚠ posible FUGA DE FUTURO (AUC=0.76, IV=1.10): revisar que solo use datos anteriores al corte |
| atraso_actual | 1.004 | 0.792 | + | 0.000 | ⚠ posible FUGA DE FUTURO (AUC=0.79, IV=1.00): revisar que solo use datos anteriores al corte |

## ❌ Se eliminan

| variable | iv | auc_fuerza | direccion | pct_vacios | motivo |
|---|---|---|---|---|---|
| tuvo_refinanciada | 0.010 | 0.506 | + | 0.000 | sin poder predictivo (IV=0.010, AUC=0.51) |


> Guía IV: < 0.02 no sirve · 0.02–0.1 débil · 0.1–0.3 media · 0.3–0.5 fuerte · > 0.5 sospechosa.
> AUC individual: 0.5 = no separa · 0.55–0.65 útil · > 0.85 sospechosa de fuga.
