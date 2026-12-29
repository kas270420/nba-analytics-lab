# Pre-Run Checklist (Copiar al inicio de cada sesión)

- [ ] Cuaderno y fecha/hora (CST) registrados.
- [ ] Fuente DuckDB verificada (`metadata.updated` y filtro `season` / `game_id`).
- [ ] Filtro anti-data leakage activo en `player_priors`.
- [ ] Cruce de lesiones revisado (reporte oficial + X reporters verificados).
- [ ] Títulos de tablas definidos con juego, filtro, `N` simulaciones y unidades.
- [ ] Destino de salida definido: `audit_runs` (MAE, cobertura `P10-P90`, estado `OK` / `NO_BET`).
- [ ] Revisión de sesgo/ruido (`Kahneman` / `Deming`) anotada si hubo cambios manuales.
