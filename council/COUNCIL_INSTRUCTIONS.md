# Council Execution Instructions (Pre-Run & Post-Run)

Antes de ejecutar o aprobar un bloque en Google Colab, cada bloque de responsabilidades emite su dictamen. Si falla un gate crítico, el estado pasa a `NO_BET` o `HOLD`.

## Gates obligatorios (Quórum Operativo)
- **Margaret Hamilton (Integridad):** Verificar `SUM(min) ≈ 240` por equipo (salvo OT), `SUM(pts)` coincidente con marcador, sin nulos críticos y `game_id` de temporada regular (`002%`).
- **Thomas Bayes & George Box (Anti-fuga y régimen):** Usar solo ventanas `ROWS BETWEEN k PRECEDING AND 1 PRECEDING`; aplicar pesos/decaimiento ante cambios de ritmo o arbitraje.
- **Judea Pearl (Causalidad/lesiones):** Distinguir baja confirmada vs. rumor en X; recalcular minutos/uso solo con reporte oficial o confirmación cruzada.
- **John von Neumann & John Nash (Conservación y equilibrio):** Redistribuir minutos y `usg_pct` dentro de topes reales al retirar ausencias; modelar respuesta del rival.
- **Alan Turing & Donald Knuth (Prueba y lectura):** Exigir qué hace el script en 3 líneas, cómo comprobarlo y qué pasa si falla.
- **Grace Hopper & Dennis Ritchie (Portabilidad):** Mantener consultas SQL/DuckDB limpias, sin rutas hardcodeadas frágiles ni dependencias de pago.
- **John Tukey & Ronald Fisher (Diagnóstico):** Revisar outliers (juegos atípicos, pocos `games_prev10`) antes de culpar al modelo.
- **Claude Shannon & Edward O. Thorp (Métrica y riesgo):** Reportar distribuciones (`P10`, `P50`, `P90`), MAE, cobertura y log-loss/CLV; cero stake sin borde auditado.
- **Nassim Nicholas Taleb (Colas y freno):** Activar `NO_BET` ante incertidumbre alta, datos incompletos o discrepancia severa entre fuentes.
- **Albert Einstein (Simplicidad):** Justificar cada nueva variable con mejora medible en backtest walk-forward.
- **Edward Tufte & Tim Berners-Lee (Presentación y citas):** Títulos explícitos en tablas, siglas de equipo legibles, índices limpios y URL/fecha de fuente.

## Notas de auditoría (Bancada Ampliada)
- **Kahneman:** Detectar si el analista está defendiendo una narrativa o un sesgo de recencia.
- **Deming & Hamming:** Verificar que el error provenga de variación común del proceso y no de corrupción silenciosa de registros.
- **Mandelbrot, Kolmogorov & Laplace:** Vigilar si el supuesto de distribución se rompe en partidos de alta volatilidad.
- **Wiener & Pascal:** Confirmar que la retroalimentación del backtest no sobreajuste el sistema.
