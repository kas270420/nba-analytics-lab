import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import duckdb
import numpy as np
import requests

from nbalab.minutes import scale_minutes
from nbalab.simulation import MARKETS, simulate_game

DB_PATH = ROOT / "nba_lab.duckdb"
URL = "https://cdn.nba.com/static/json/liveData/scoreboard/todaysScoreboard_00.json"
N_SIM = 5000
PRIORS = """
SELECT * FROM (
    SELECT * FROM player_priors_multi
    WHERE CAST(game_date AS DATE) < CAST(? AS DATE)
      AND CAST(game_date AS DATE) >= CAST(? AS DATE) - INTERVAL 30 DAY
      AND min_prev10 IS NOT NULL
    QUALIFY ROW_NUMBER() OVER (PARTITION BY player_id ORDER BY game_date DESC) = 1
) WHERE CAST(team_id AS VARCHAR) IN (?, ?)
"""


def guardar(con, day, gid, teams) -> int:
    """Simula un partido y guarda su foto previa. Devuelve las filas guardadas."""
    df = con.execute(PRIORS, [day, day, *teams]).df()
    if df.empty:
        print(f"HOLD {gid}: no hay datos de los últimos 30 días")
        return 0
    df = (df.sort_values(["min_prev10", "player_id"], ascending=[False, True])
            .groupby("team_id").head(12).reset_index(drop=True))
    df["min_prev10"] = df.groupby("team_id")["min_prev10"].transform(scale_minutes)
    for c in df.columns:
        if c.startswith("opp_mult_"):
            df[c] = 1.0
    seed = int(gid)
    store = simulate_game(df, n_sim=N_SIM, seed=seed)
    run_id = f"{gid}-pre"
    rows = []
    for i, p in df.iterrows():
        for m in MARKETS:
            if m in store:
                q = np.percentile(store[m][i], [10, 50, 90]).tolist()
                rows.append([run_id, day, gid, str(p["team_id"]), str(p["player_id"]),
                             p["player_name"], m, *q])
    con.execute("BEGIN")
    con.execute("DELETE FROM projection_snapshots WHERE run_id = ?", [run_id])
    con.execute("DELETE FROM projection_runs WHERE run_id = ?", [run_id])
    con.execute(
        "INSERT INTO projection_runs (run_id, game_date, game_id, n_sim, seed, gate_status, notes) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        [run_id, day, gid, N_SIM, seed, "HOLD", "automático, sin cruce de lesiones"])
    con.executemany(
        "INSERT INTO projection_snapshots (run_id, game_date, game_id, team_id, player_id, "
        "player_name, market, p10, p50, p90) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", rows)
    con.execute("COMMIT")
    print(f"{gid}: {len(rows)} filas guardadas")
    return len(rows)


def main():
    resp = requests.get(URL, timeout=15, headers={"User-Agent": "Mozilla/5.0"})
    resp.raise_for_status()
    board = resp.json()["scoreboard"]
    with duckdb.connect(str(DB_PATH)) as con:
        total = 0
        for g in board["games"]:
            if g["gameStatus"] == 1:  # 1 = todavía no empieza
                teams = [str(g[side]["teamId"]) for side in ("awayTeam", "homeTeam")]
                total += guardar(con, board["gameDate"], g["gameId"], teams)
    print(f"Snapshot terminado: {total} filas")


if __name__ == "__main__":
    main()
