MISSES_CSV = "audits/misses_log.csv"
MISSES_COLS = [
    "run_id", "game_date", "game_id", "team_id", "player_id", "player_name",
    "market", "p10", "p50", "p90", "actual_val", "error_p50", "abs_error", "estado_m1ndy",
]

if {"projection_snapshots", "base_player_logs_multi"}.issubset(tables):
    misses_df = con.execute("""
        WITH joined AS (
            SELECT
                CAST(s.run_id AS VARCHAR) AS run_id,
                SUBSTR(CAST(s.game_date AS VARCHAR), 1, 10) AS game_date,
                CAST(s.game_id AS VARCHAR) AS game_id,
                CAST(s.team_id AS VARCHAR) AS team_id,
                CAST(s.player_id AS VARCHAR) AS player_id,
                COALESCE(d.player_name, s.player_name) AS player_name,
                CAST(s.market AS VARCHAR) AS market,
                TRY_CAST(s.p10 AS DOUBLE) AS p10,
                TRY_CAST(s.p50 AS DOUBLE) AS p50,
                TRY_CAST(s.p90 AS DOUBLE) AS p90,
                TRY_CAST(
                    CASE s.market
                        WHEN 'pts'  THEN l.pts
                        WHEN 'reb'  THEN l.reb
                        WHEN 'ast'  THEN l.ast
                        WHEN 'fg3m' THEN l.fg3m
                        WHEN 'fg3a' THEN l.fg3a
                        WHEN 'fga'  THEN l.fga
                        WHEN 'fta'  THEN l.fta
                        WHEN 'tov'  THEN l.tov
                        WHEN 'pf'   THEN l.pf
                    END AS DOUBLE
                ) AS actual_val
            FROM projection_snapshots s
            LEFT JOIN base_player_logs_multi l
              ON CAST(l.game_id AS VARCHAR) = CAST(s.game_id AS VARCHAR)
             AND CAST(l.player_id AS VARCHAR) = CAST(s.player_id AS VARCHAR)
            LEFT JOIN player_dim d
              ON CAST(d.player_id AS VARCHAR) = CAST(s.player_id AS VARCHAR)
        ),
        scored AS (
            SELECT
                run_id, game_date, game_id, team_id, player_id, player_name, market,
                p10, p50, p90, actual_val,
                (actual_val - p50) AS error_p50,
                ABS(actual_val - p50) AS abs_error,
                CASE
                    WHEN actual_val IS NULL THEN 'PENDIENTE'
                    WHEN market IN ('tov', 'pf') AND actual_val <= p50 THEN 'CUMPLIDO'
                    WHEN market NOT IN ('tov', 'pf') AND actual_val BETWEEN p10 AND p90 THEN 'CUMPLIDO'
                    ELSE 'NO_CUMPLIDO'
                END AS estado_m1ndy
            FROM joined
        )
        SELECT *
        FROM scored
        WHERE estado_m1ndy = 'NO_CUMPLIDO'
        ORDER BY game_date DESC, game_id, abs_error DESC NULLS LAST
    """).df()

    if os.path.exists(MISSES_CSV):
        try:
            prev_df = pd.read_csv(MISSES_CSV, dtype={"run_id": str, "game_id": str, "player_id": str})
            combined = pd.concat([prev_df, misses_df], ignore_index=True)
            combined = combined.drop_duplicates(subset=["game_date", "game_id", "player_id", "market"], keep="last")
        except Exception:
            combined = misses_df
    else:
        combined = misses_df

    for c in MISSES_COLS:
        if c not in combined.columns:
            combined[c] = None
    combined = combined[MISSES_COLS].sort_values(["game_date", "game_id", "player_id", "market"], ascending=[False, True, True, True])
    combined.to_csv(MISSES_CSV, index=False)
    print(f"misses_log.csv actualizado: {len(combined)} filas.")
