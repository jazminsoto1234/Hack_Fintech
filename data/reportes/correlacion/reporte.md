# Reporte de correlación con el target

- Filas: 2,980 · Tasa de atraso: 27.8%
- Umbrales: fuga segura AUC ≥ 0.95 · sospecha AUC ≥ 0.85 o IV ≥ 0.5 · sin poder IV < 0.02 y AUC < 0.53 · redundancia |r| ≥ 0.9 · vacíos > 95%

## ⚠ Posible fuga de futuro (revisar SIEMPRE a mano)

| variable | iv | auc_fuerza | direccion | pct_vacios | motivo |
|---|---|---|---|---|---|
| prom_dias_primer_pago_14d | 1.893 | 0.787 | + | 0.114 | ⚠ posible FUGA DE FUTURO (AUC=0.79, IV=1.89): revisar que solo use datos anteriores al corte; los vacíos tienen otra tasa de atraso: el 'vacío' informa (no imputar con 0) |
| max_atraso_14d | 1.714 | 0.828 | + | 0.000 | ⚠ posible FUGA DE FUTURO (AUC=0.83, IV=1.71): revisar que solo use datos anteriores al corte |
| prom_dias_tarde_hist | 1.682 | 0.830 | + | 0.000 | ⚠ posible FUGA DE FUTURO (AUC=0.83, IV=1.68): revisar que solo use datos anteriores al corte |
| n_cuotas_impagas | 1.593 | 0.799 | + | 0.000 | ⚠ posible FUGA DE FUTURO (AUC=0.80, IV=1.59): revisar que solo use datos anteriores al corte |
| ratio_cuotas_tarde_hist | 1.359 | 0.792 | + | 0.000 | ⚠ posible FUGA DE FUTURO (AUC=0.79, IV=1.36): revisar que solo use datos anteriores al corte |
| tendencia_atraso_7d | 1.203 | 0.762 | - | 0.176 | ⚠ posible FUGA DE FUTURO (AUC=0.76, IV=1.20): revisar que solo use datos anteriores al corte |
| racha_tarde | 1.168 | 0.778 | + | 0.000 | ⚠ posible FUGA DE FUTURO (AUC=0.78, IV=1.17): revisar que solo use datos anteriores al corte |
| racha_al_dia | 0.986 | 0.731 | - | 0.000 | ⚠ posible FUGA DE FUTURO (AUC=0.73, IV=0.99): revisar que solo use datos anteriores al corte |

## ✅ Se mantienen

| variable | iv | auc_fuerza | direccion | pct_vacios | motivo |
|---|---|---|---|---|---|
| dias_desde_ultimo_pago | 0.291 | 0.567 | + | 0.064 | los vacíos tienen otra tasa de atraso: el 'vacío' informa (no imputar con 0) |
| nro_cuota | 0.162 | 0.606 | + | 0.000 | ok |
| pago_parcial_vencida | 0.045 | 0.535 | + | 0.000 | ok |
| cuotas_adelantadas_completas | 0.040 | 0.512 | - | 0.000 | ok |
| tuvo_refinanciada | 0.037 | 0.515 | + | 0.000 | ok |
| dias_a_prox_cuota | 0.034 | 0.522 | + | 0.000 | ok |

## 🔎 Revisar

| variable | iv | auc_fuerza | direccion | pct_vacios | motivo |
|---|---|---|---|---|---|
| prom_dias_primer_pago_14d | 1.893 | 0.787 | + | 0.114 | ⚠ posible FUGA DE FUTURO (AUC=0.79, IV=1.89): revisar que solo use datos anteriores al corte; los vacíos tienen otra tasa de atraso: el 'vacío' informa (no imputar con 0) |
| max_atraso_14d | 1.714 | 0.828 | + | 0.000 | ⚠ posible FUGA DE FUTURO (AUC=0.83, IV=1.71): revisar que solo use datos anteriores al corte |
| prom_dias_tarde_hist | 1.682 | 0.830 | + | 0.000 | ⚠ posible FUGA DE FUTURO (AUC=0.83, IV=1.68): revisar que solo use datos anteriores al corte |
| n_cuotas_impagas | 1.593 | 0.799 | + | 0.000 | ⚠ posible FUGA DE FUTURO (AUC=0.80, IV=1.59): revisar que solo use datos anteriores al corte |
| ratio_cuotas_tarde_hist | 1.359 | 0.792 | + | 0.000 | ⚠ posible FUGA DE FUTURO (AUC=0.79, IV=1.36): revisar que solo use datos anteriores al corte |
| tendencia_atraso_7d | 1.203 | 0.762 | - | 0.176 | ⚠ posible FUGA DE FUTURO (AUC=0.76, IV=1.20): revisar que solo use datos anteriores al corte |
| racha_tarde | 1.168 | 0.778 | + | 0.000 | ⚠ posible FUGA DE FUTURO (AUC=0.78, IV=1.17): revisar que solo use datos anteriores al corte |
| racha_al_dia | 0.986 | 0.731 | - | 0.000 | ⚠ posible FUGA DE FUTURO (AUC=0.73, IV=0.99): revisar que solo use datos anteriores al corte |

## ❌ Se eliminan

| variable | iv | auc_fuerza | direccion | pct_vacios | motivo |
|---|---|---|---|---|---|
| prom_dias_tarde_14d | 1.891 | 0.779 | + | 0.142 | redundante con 'prom_dias_primer_pago_14d' (|r|=0.98, IV menor) |
| atraso_actual | 1.314 | 0.790 | + | 0.000 | redundante con 'n_cuotas_impagas' (|r|=0.97, IV menor) |
| n_cuotas_tarde_14d | 1.128 | 0.765 | + | 0.000 | redundante con 'racha_tarde' (|r|=0.93, IV menor) |
| tiene_pago_parcial | 0.044 | 0.535 | + | 0.000 | redundante con 'pago_parcial_vencida' (|r|=0.99, IV menor) |
| pago_parcial_adelantada | 0.000 | 0.500 | - | 0.000 | sin poder predictivo (IV=0.000, AUC=0.50) |


> Guía IV: < 0.02 no sirve · 0.02–0.1 débil · 0.1–0.3 media · 0.3–0.5 fuerte · > 0.5 sospechosa.
> AUC individual: 0.5 = no separa · 0.55–0.65 útil · > 0.85 sospechosa de fuga.
