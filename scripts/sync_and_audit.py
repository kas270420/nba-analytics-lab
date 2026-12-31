import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import duckdb

from nbalab.audit_log import COLS, merge_log, read_log, write_atomic

DB_PATH = ROOT / "nba_lab.duckdb"
MISSES_CSV = ROOT / "audits" / "misses_log.csv"
REQUIRED = {"projection_runs", "projection_snapshots", "base_player_logs_multi", "player_dim"}
MARKETS = ["pts", "reb", "ast", "fg3m", "fg3a", "fga", "fta", "tov", "pf"]

CASES = " ".join(f"WHEN '{m}' THEN l.{m}" for m in MARKETS)
SQL = f"""
WITH run AS (          -- una sola corrida por partido: la más reciente
    SELECT run_id, game_id FROM projection_runs
    QUALIFY ROW_NUMBER() OVER (PARTITION BY game_id ORDER BY created_at DESC, run_id DESC) = 1
),
logs AS (              -- una sola fila por jugador y partido
    SELECT * FROM base_player_logs_multi
    QUALIFY ROW_NUMBER() OVER (PARTITION BY game_id, player_id ORDER BY game_date DESC) = 1
),
j AS (
    SELECT s.run_id, SUBSTR(CAST(s.game_date AS VARCHAR), 1, 10) AS game_date,
           CAST(s.game_id AS VARCHAR) AS game_id, CAST(s.team_id AS VARCHAR) AS team_id,
           CAST(s.player_id AS VARCHAR) AS player_id,
           COALESCE(d.player_name, s.player_name) AS player_name,
           s.market, s.p10, s.p50, s.p90,
           CAST(CASE s.market {CASES} END AS DOUBLE) AS actual_val
    FROM projection_snapshots s
    JOIN run r ON r.run_id = s.run_id AND CAST(r.game_id AS VARCHAR) = CAST(s.game_id AS VARCHAR)
    JOIN logs l ON CAST(l.game_id AS VARCHAR) = CAST(s.game_id AS VARCHAR)
               AND CAST(l.player_id AS VARCHAR) = CAST(s.player_id AS VARCHAR)
    LEFT JOIN (SELECT player_id, ANY_VALUE(player_name) AS player_name
               FROM player_dim GROUP BY player_id) d
           ON CAST(d.player_id AS VARCHAR) = CAST(s.player_id AS VARCHAR)
)
SELECT *, actual_val - p50 AS error_p50, ABS(actual_val - p50) AS abs_error,
       CASE WHEN market IN ('tov','pf') AND actual_val <= p50 THEN 'CUMPLIDO'
            WHEN market NOT IN ('tov','pf') AND actual_val BETWEEN p10 AND p90 THEN 'CUMPLIDO'
            ELSE 'NO_CUMPLIDO' END AS estado_m1ndy
FROM j WHERE actual_val IS NOT NULL
ORDER BY game_date, game_id, player_id, market
"""


def main() -> None:
    with duckdb.connect(str(DB_PATH), read_only=True) as con:
        tables = {r[0] for r in con.execute("SHOW TABLES").fetchall()}
        missing = REQUIRED - tables
        if missing:
            raise SystemExit(f"Faltan tablas: {sorted(missing)}")
        evaluated = con.execute(SQL).df()
    log = merge_log(read_log(MISSES_CSV), evaluated)
    write_atomic(log[COLS], MISSES_CSV)
    if not evaluated.empty:   # denominador para calibración
        write_atomic(evaluated[COLS], MISSES_CSV.with_name("evaluations.csv"))
    print(f"Evaluadas: {len(evaluated)} | fallos en log: {len(log)}")


if __name__ == "__main__":
    main()
