# 📚 Documentación del equipo — Reto "Del volante a la cuota"

Todo lo que investigamos y decidimos antes de programar. Léelos en orden.

| # | Documento | De qué trata |
|---|---|---|
| 1 | [01_negocio_y_reto.md](01_negocio_y_reto.md) | El negocio de Millennium, el dolor del chofer y de la empresa, y el plan general |
| 2 | [02_casos_similares.md](02_casos_similares.md) | Empresas parecidas (Perú, Latam, África, EE. UU.) y cómo presentar el producto |
| 3 | [03_modelo.md](03_modelo.md) | Qué modelo usar, su arquitectura y cómo mezclar pagos + GPS |
| 4 | [04_variables_y_tablas.md](04_variables_y_tablas.md) | Cómo comprobar la hipótesis, las tablas de trabajo y el catálogo de variables |
| 5 | [05_papers.md](05_papers.md) | Papers e investigaciones relacionadas, qué variables usaron y sus resultados |
| 6 | [06_analisis_correlacion.md](06_analisis_correlacion.md) | Cómo usar `scripts/3_analizar_correlacion.py` para filtrar variables |
| 7 | [07_contexto_negocio_y_cobranzas.md](07_contexto_negocio_y_cobranzas.md) | Millennium, Lizzo y Lizzo Yango: ideas para el pitch y acciones de cobranza |
| 8 | [08_variables_aprobadas.md](08_variables_aprobadas.md) | **Decisiones tomadas**: cómo armar los ejemplos de entrenamiento y las variables aprobadas |
| 📊 | [EDA_Insights_Benchmarks_Millennium.pdf](EDA_Insights_Benchmarks_Millennium.pdf) | **Análisis exploratorio (30 nov):** auditoría de pagos/plantilla, 5 preguntas de Millennium con GPS (32 u.) y benchmarks |

> El enunciado resumido del reto, **con las reglas vigentes (29 nov)**, está en [`../RETO_EXPLICADO.md`](../RETO_EXPLICADO.md). Si algo de estos docs lo contradice, manda ese archivo.
> - **Bonus ("hallazgo"):** va en la misma entrega (láminas, video o repositorio).
> - **Cambio de regla:** se anuncia el lunes 30 nov, 8:00 p. m.; hay que incorporarlo antes del cierre (miércoles 2 dic, 4:00 p. m.).

## ⚠️ Recordatorio de datos
- Los datos son confidenciales (Ley 29733). **Nunca** se suben al repo: `data/`, `*.csv` y `*.xlsx` están en `.gitignore`.
- El token de la API va en `.env` (también ignorado).
- Al terminar el evento, se borran las copias locales.
