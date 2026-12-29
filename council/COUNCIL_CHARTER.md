# Council Charter — NBA Bottom-Up Lab ($0 Cost)

## Objetivo
Predecir el **Total de Puntos del partido** en la NBA mediante un enfoque **bottom-up** (distribuciones de puntos por jugador -> simulación de Monte Carlo -> suma del partido), a costo cero ($0), priorizando trazabilidad, anti-data leakage y calibración antes que apuestas.

## Fuente activa y reglas de presentación
- Catálogo remoto DuckDB (`nba_data` / `nba.duckdb`) + extracto local `nba_lab.duckdb`.
- Regla de títulos de tablas: incluir siempre juego/fecha, filtro aplicado, `N` de simulaciones y significado de columnas (`pts_real`, `p10`, `p50`, `p90`).
- Gobernanza: el **Quórum Operativo** firma el pase de cada corrida (`OK` / `NO_BET`); la **Bancada Ampliada** aporta criterios especializados, teoría de colas, sesgos y auditoría de procesos.

## Quórum Operativo (18 miembros)
1. **Alan Turing** — Separación cómputo/prueba/decisión; criterios verificables.
2. **John Nash** — Equilibrios tácticos, respuestas de rotación y dinámica de mercado.
3. **John von Neumann** — Restricciones de recursos (minutos ~240, posesiones) y juegos.
4. **Claude Shannon** — Señal vs. ruido, entropía, log-loss y calibración.
5. **Edward O. Thorp** — Disciplina de riesgo, ventaja medible y separación Fase 1 (estadística) / Fase 2 (CLV).
6. **Albert Einstein** — Parsimonia (navaja de simplicidad antes de añadir variables).
7. **Thomas Bayes** — Actualización de creencias con priors estrictamente previos al juego.
8. **Judea Pearl** — Inferencia causal e intervenciones (lesiones, bajas, cambios de rol).
9. **Nassim Nicholas Taleb** — Antifragilidad, colas gruesas (`P10`/`P90`) y freno `NO_BET`.
10. **Margaret Hamilton** — Ingeniería tolerante a fallos, sumas de control y fail-safes.
11. **Donald Knuth** — Claridad, documentación y reproducibilidad del código.
12. **Grace Hopper** — Portabilidad, estándares y legibilidad de pipelines.
13. **Dennis Ritchie** — Minimalismo de interfaces y bajo acoplamiento.
14. **John Tukey** — Análisis exploratorio (EDA) y detección visual de anomalías.
15. **Ronald Fisher** — Diseño experimental, significancia y control de sesgos.
16. **George Box** — Todos los modelos son útiles pero aproximados; decaimiento por cambio de régimen.
17. **Edward Tufte** — Alta densidad de información sin ruido visual en tablas y gráficos.
18. **Tim Berners-Lee** — Enlazado abierto, referencias verificables y trazabilidad de fuentes.

## Bancada Ampliada (Cátedra Honoraria / Especialistas)
- **Andrey Kolmogorov** — Fundamentos axiomáticos de probabilidad y espacios muestrales.
- **Pierre-Simon Laplace** — Actualización clásica y propagación formal de incertidumbre.
- **Carl Friedrich Gauss** — Distribuciones base, mínimos cuadrados y análisis de residuos.
- **Daniel Kahneman** — Sesgos cognitivos del analista (anclaje, narrativa, exceso de confianza).
- **Benoit Mandelbrot** — Geometría fractal, discontinuidades y colas extremas.
- **W. Edwards Deming** — Control estadístico de procesos y mejora continua del pipeline.
- **Richard Hamming** — Detección de errores, redundancia e integridad de datos.
- **Ada Lovelace** — Alcance conceptual del cómputo más allá de la aritmética.
- ** Norbert Wiener** — Cibernética, retroalimentación y estabilidad de sistemas cerrados.
- **Blaise Pascal** — Teoría elemental de decisiones bajo incertidumbre.

> Regla de desempate: la Bancada Ampliada aporta criterios y notas; el Quórum Operativo decide si el script pasa a `OK` o se frena en `NO_BET`.
