import os
import duckdb
import pandas as pd

DB_PATH = "nba_lab.duckdb"
REMOTE_DB = "https://basketball-data.billmill.org/nba/nba.duckdb"
MARKETS = ["pts", "reb", "ast", "pf", "tov", "fg3m", "fta", "fga", "fg3a"]

if not os.path.exists(DB_PATH):
    raise SystemExit("Falta nba_lab.duckdb en el repositorio.")

con = duckdb.connect(DB_PATH)

try:
    con.execute(f"ATTACH '{REMOTE_DB}' AS nba_rem (READ_ONLY);")
    cols_remote = set(
        con.execute("DESCRIBE nba_rem.player_game_logs").df()["column_name"].str.lower().tolist()
    )
    active_m = [m for m in MARKETS if m in cols_remote]
    df_logs = con.execute(f"""
        SELECT
            season,
            CAST(game_id AS VARCHAR) AS game_id,
            CAST(game_date AS DATE) AS game_date,
            CAST(player_id AS VARCHAR) AS player_id,
            CAST(team_id AS VARCHAR) AS team_id,
            CAST(opp_team_id AS VARCHAR) AS opp_team_id,
            home, win,
            COALESCE(min, 0.0) AS min,
            COALESCE(usg_pct, 0.20) AS usg_pct,
            COALESCE(pace, 100.0) AS pace,
            COALESCE(poss, 0) AS poss,
            {", ".join([f"COALESCE({m}, 0.0) AS {m}" for m in active_m])}
        FROM nba_rem.player_game_logs
        WHERE season IN (2026, 2027)
          AND game_id LIKE '002%'
          AND min IS NOT NULL
    """).df()
    con.execute("DETACH nba_rem;")
    if not df_logs.empty:
        con.register("df_logs", df_logs)
        con.execute("CREATE OR REPLACE TABLE base_player_logs_multi AS SELECT * FROM df_logs")
        print(f"Logs actualizados: {len(df_logs)} filas.")
    else:
        print("Aviso: fuente remota devolvió 0 filas; se conservan logs locales.")
except Exception as exc:
    try:
        con.execute("DETACH nba_rem;")
    except Exception:
        pass
    print(f"Aviso: no se pudo refrescar fuente remota ({exc}). Se audita con los logs locales.")

tables = set(con.execute("SHOW TABLES").df()["name"].tolist())

if "top5_snapshots" in tables and "base_player_logs_multi" in tables:
    t5 = con.execute("SELECT * FROM top5_snapshots").df()
    logs = con.execute("SELECT * FROM base_player_logs_multi").df()
    if not t5.empty and not logs.empty:
        logs["game_id"] = logs["game_id"].astype(str)
        hits = []
        for _, r in t5.iterrows():
            sub = logs[logs["game_id"] == str(r["game_id"])]
            m = str(r["market"]).lower()
            if sub.empty or m not in sub.columns or "player_name" not in sub.columns:
                hits.append(None)
                continue
            p_sub = sub[sub["player_name"].astype(str).str.lower() == str(r["player_name"]).lower()]
            if p_sub.empty:
                hits.append(None)
                continue
            val = float(p_sub[m].iloc[0])
            cmp_op, thr = r["comparator"], float(r["threshold"])
            if cmp_op == ">=":
                hits.append(1 if val >= thr else 0)
            elif cmp_op == "<=":
                hits.append(1 if val <= thr else 0)
            else:
                hits.append(None)
        t5["actual_hit"] = hits
        con.register("t5_upd", t5)
        con.execute("CREATE OR REPLACE TABLE top5_snapshots AS SELECT * FROM t5_upd")

os.makedirs("audits", exist_ok=True)
if {"projection_snapshots", "base_player_logs_multi"}.issubset(tables):
    scorecard = con.execute("""
        WITH joined AS (
            SELECT
                s.run_id, s.game_date, s.game_id, s.team_id, s.player_name, s.market,
                s.p10, s.p50, s.p90,
                CASE s.market
                    WHEN 'pts' THEN l.pts WHEN 'reb' THEN l.reb WHEN 'ast' THEN l.ast
                    WHEN 'fg3m' THEN l.fg3m WHEN 'tov' THEN l.tov WHEN 'pf' THEN l.pf
                END AS actual_val
            FROM projection_snapshots s
            LEFT JOIN base_player_logs_multi l
              ON CAST(l.game_id AS VARCHAR) = CAST(s.game_id AS VARCHAR)
             AND CAST(l.player_id AS VARCHAR) = CAST(s.player_id AS VARCHAR)
        )
        SELECT *,
            (actual_val - p50) AS error_p50,
            ABS(actual_val - p50) AS abs_error,
            CASE
                WHEN actual_val IS NULL THEN 'PENDIENTE'
                WHEN actual_val BETWEEN p10 AND p90 THEN 'VERDE'
                WHEN LEAST(ABS(actual_val - p10), ABS(actual_val - p90)) <= 2.0 THEN 'NARANJA'
                ELSE 'ROJO'
            END AS semaforo
        FROM joined
    """).df()

    eval_df = scorecard[scorecard["semaforo"] != "PENDIENTE"]
    if not eval_df.empty:
        summary = eval_df.groupby("market", as_index=False).agg(
            evaluados=("actual_val", "count"),
            pct_verde=("semaforo", lambda s: round((s == "VERDE").mean() * 100, 1)),
            pct_naranja=("semaforo", lambda s: round((s == "NARANJA").mean() * 100, 1)),
            pct_rojo=("semaforo", lambda s: round((s == "ROJO").mean() * 100, 1)),
            sesgo_p50=("error_p50", "mean"),
            mae=("abs_error", "mean"),
        )
        summary.to_csv("audits/scorecard_summary.csv", index=False)
    misses = scorecard[scorecard["semaforo"] == "ROJO"].sort_values("abs_error", ascending=False).head(50)
    misses.to_csv("audits/misses_log.csv", index=False)

con.close()
print("Sincronización y auditoría completadas.")
