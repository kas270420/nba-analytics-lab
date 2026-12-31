from pathlib import Path

import duckdb

DB_PATH = Path(__file__).resolve().parents[1] / "nba_lab.duckdb"
SRC = "https://basketball-data.billmill.org/nba/nba.duckdb"


def main(db_path=DB_PATH):
    with duckdb.connect(str(db_path)) as con:
        con.execute(f"ATTACH '{SRC}' AS src (READ_ONLY)")
        cols = [r[0] for r in con.execute("DESCRIBE base_player_logs_multi").fetchall()]
        have = {r[0] for r in con.execute("DESCRIBE src.player_game_logs").fetchall()}
        missing = set(cols) - have - {"player_name"}
        if missing:
            raise SystemExit(f"La fuente no tiene estas columnas: {sorted(missing)}")
        select = ", ".join(f"g.{c}" if c in have else "d.player_name" for c in cols)
        count = "SELECT COUNT(*) FROM base_player_logs_multi"
        before = con.execute(count).fetchone()[0]
        con.execute(f"""
            INSERT INTO base_player_logs_multi ({", ".join(cols)})
            SELECT {select}
            FROM src.player_game_logs g
            LEFT JOIN (SELECT player_id, ANY_VALUE(player_name) AS player_name
                       FROM player_dim GROUP BY player_id) d
              ON CAST(d.player_id AS VARCHAR) = CAST(g.player_id AS VARCHAR)
            WHERE g.season IN (2026, 2027) AND g.game_id LIKE '002%' AND g.min IS NOT NULL
              AND NOT EXISTS (SELECT 1 FROM base_player_logs_multi b
                              WHERE CAST(b.game_id AS VARCHAR) = CAST(g.game_id AS VARCHAR)
                                AND CAST(b.player_id AS VARCHAR) = CAST(g.player_id AS VARCHAR))
        """)
        print(f"Ingesta terminada: {con.execute(count).fetchone()[0] - before} filas nuevas")


if __name__ == "__main__":
    main()
