import os
import duckdb
import pandas as pd

DB_PATH = "nba_lab.duckdb"
REMOTE_DB = "https://basketball-data.billmill.org/nba/nba.duckdb"
MARKETS = ["pts", "reb", "ast", "pf", "tov", "fg3m", "fta", "fga", "fg3a"]

if not os.path.exists(DB_PATH):
    raise SystemExit("Falta nba_lab.duckdb en el repositorio.")

con = duckdb.connect(DB_PATH)
os.makedirs("audits", exist_ok=True)

# Bloque para poblar nombres reales desde la fuente remota (si expone catálogo de jugadores)
names_df = pd.DataFrame(columns=["player_id", "player_name"])
try:
    con.execute(f"ATTACH '{REMOTE_DB}' AS nba_rem (READ_ONLY);")
    rem_tables = set(
        con.execute("SELECT table_name FROM information_schema.tables WHERE table_catalog = 'nba_rem'")
        .df()["table_name"]
        .str.lower()
        .tolist()
    )
    if "players" in rem_tables:
        p_cols = set(con.execute("DESCRIBE nba_rem.players").df()["column_name"].str.lower().tolist())
        id_col = "player_id" if "player_id" in p_cols else ("id" if "id" in p_cols else None)
        name_col = (
            "full_name" if "full_name" in p_cols
            else ("player_name" if "player_name" in p_cols else ("name" if "name" in p_cols else None))
        )
        if id_col and name_col:
            names_df = con.execute(
                f"SELECT DISTINCT CAST({id_col} AS VARCHAR) AS player_id, CAST({name_col} AS VARCHAR) AS player_name "
                f"FROM nba_rem.players WHERE {name_col} IS NOT NULL"
            ).df()

    cols_remote = set(
        con.execute("DESCRIBE nba_rem.player_game_logs").df()["column_name"].str.lower().tolist()
    )
    active_m = [m for m in MARKETS if m in cols_remote]
    name_select = "CAST(player_name AS VARCHAR) AS player_name," if "player_name" in cols_remote else ""
    df_logs = con.execute(f"""
        SELECT
            season,
            CAST(game_id AS VARCHAR) AS game_id,
            CAST(game_date AS DATE) AS game_date,
            CAST(player_id AS VARCHAR) AS player_id,
            {name_select}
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

    if not names_df.empty:
        names_df.to_csv("audits/player_names.csv", index=False)
        con.register("df_names", names_df)
        con.execute("CREATE OR REPLACE TABLE player_dim AS SELECT * FROM df_names")

    if not df_logs.empty:
        if not names_df.empty and "player_name" not in df_logs.columns:
            df_logs = df_logs.merge(names_df, on="player_id", how="left")
        con.register("df_logs", df_logs)
        con.execute("CREATE OR REPLACE TABLE base_player_logs_multi AS SELECT * FROM df_logs")
        print(f"Logs actualizados: {len(df_logs)} filas.")
except Exception as exc:
    try:
        con.execute("DETACH nba_rem;")
    except Exception:
        pass
    print(f"Aviso fuente remota: {exc}")

tables = set(con.execute("SHOW TABLES").df()["name"].tolist())

# Sincronizar player_name en tablas existentes si hay catálogo disponible
if "player_dim" in tables:
    pdim = con.execute("SELECT DISTINCT CAST(player_id AS VARCHAR) AS player_id, player_name FROM player_dim").df()
    pdim.to_csv("audits/player_names.csv", index=False)
    if "player_priors_multi" in tables:
        con.execute("""
            CREATE OR REPLACE TABLE player_priors_multi AS
            SELECT p.*, COALESCE(d.player_name, p.player_name) AS player_name_resolved
            FROM player_priors_multi p
            LEFT JOIN player_dim d ON CAST(p.player_id AS VARCHAR) = CAST(d.player_id AS VARCHAR)
        """)

if {"projection_snapshots", "base_player_logs_multi"}.issubset(tables):
    scorecard = con.execute("""
        WITH joined AS (
            SELECT
                s.run_id, s.game_date, s.game_id, s.team_id, s.player_id, s.player_name, s.market,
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
                WHEN actual_val BETWEEN p10 AND p90 THEN 'CUMPLIDO'
                ELSE 'NO_CUMPLIDO'
            END AS estado_m1ndy
        FROM joined
    """).df()

    eval_df = scorecard[scorecard["estado_m1ndy"] != "PENDIENTE"]
    if not eval_df.empty:
        summary = eval_df.groupby("market", as_index=False).agg(
            evaluados=("actual_val", "count"),
            cumplidos=("estado_m1ndy", lambda s: int((s == "CUMPLIDO").sum())),
            pct_cumplido=("estado_m1ndy", lambda s: int(round((s == "CUMPLIDO").mean() * 100))),
            sesgo=("error_p50", lambda s: int(round(s.mean()))),
            mae=("abs_error", lambda s: int(round(s.mean()))),
        )
        summary.to_csv("audits/scorecard_summary.csv", index=False)

con.close()
print("Sincronización y auditoría m1ndy completadas.")
