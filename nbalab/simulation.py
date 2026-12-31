import numpy as np
import pandas as pd

MARKETS = ["pts", "reb", "ast", "pf", "tov", "fg3m", "fta", "fga", "fg3a"]


def simulate_game(df_g: pd.DataFrame, n_sim: int = 3000, seed: int = 42):
    rng = np.random.default_rng(seed)
    teams = df_g["team_id"].unique()
    pace_mult = {t: np.clip(rng.normal(1.0, 0.045, size=n_sim), 0.85, 1.15) for t in teams}
    store = {}
    max_rpm = {"pts": 1.4, "reb": 0.7, "ast": 0.6, "pf": 0.25, "tov": 0.25, "fg3m": 0.35, "fta": 0.55, "fga": 1.1, "fg3a": 0.7}
    for m in MARKETS:
        rpm_c, mult_c = f"rpm_prev10_{m}", f"opp_mult_{m}"
        if rpm_c not in df_g.columns:
            continue
        mat = np.zeros((len(df_g), n_sim), dtype=np.float64)
        for i, (_, row) in enumerate(df_g.iterrows()):
            pf = pace_mult[row["team_id"]]
            min_s = np.clip(rng.normal(np.clip(float(row["min_prev10"]), 0.0, 42.0), 4.0, size=n_sim), 0, 48)
            opp_f = np.clip(float(row[mult_c]) if pd.notna(row[mult_c]) else 1.0, 0.80, 1.25)
            rpm_raw = max(float(row[rpm_c]) if pd.notna(row[rpm_c]) else 0.0, 0.0)
            rpm = min(rpm_raw, max_rpm.get(m, 1.5))
            draws = rng.poisson(np.clip(min_s * rpm * pf * opp_f, 0.02, 60.0)).astype(float)
            if m == "pf":
                draws = np.clip(draws, 0, 6)
            mat[i] = draws
        store[m] = mat
    if "fga" in store and "fg3a" in store:
        store["fg3a"] = np.minimum(store["fg3a"], store["fga"])
    if "fg3a" in store and "fg3m" in store:
        store["fg3m"] = np.minimum(store["fg3m"], store["fg3a"])
    return store
