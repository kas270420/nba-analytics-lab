import os
import tempfile
from pathlib import Path

import pandas as pd

COLS = ["run_id", "game_date", "game_id", "team_id", "player_id", "player_name",
        "market", "p10", "p50", "p90", "actual_val", "error_p50", "abs_error", "estado_m1ndy"]
KEY = ["game_id", "player_id", "market"]
TEXT = ["run_id", "game_date", "game_id", "team_id", "player_id", "player_name",
        "market", "estado_m1ndy"]


def read_log(path: Path) -> pd.DataFrame:
    """Lee el log. Si está corrupto lanza error: nunca lo reemplaza en silencio."""
    if not path.exists():
        return pd.DataFrame(columns=COLS)
    df = pd.read_csv(path, dtype={c: str for c in TEXT})
    missing = set(COLS) - set(df.columns)
    if missing:
        raise ValueError(f"{path.name}: faltan columnas {sorted(missing)}")
    if df[KEY].isna().any().any():
        raise ValueError(f"{path.name}: hay claves vacías")
    return df[COLS]


def merge_log(prev: pd.DataFrame, evaluated: pd.DataFrame) -> pd.DataFrame:
    """Idempotente. Lo reevaluado reemplaza a lo anterior; solo quedan fallos."""
    seen = pd.MultiIndex.from_frame(evaluated[KEY].astype(str))
    keep = prev[~pd.MultiIndex.from_frame(prev[KEY].astype(str)).isin(seen)]
    misses = evaluated.loc[evaluated["estado_m1ndy"] == "NO_CUMPLIDO", COLS]
    parts = [p for p in (keep, misses) if not p.empty]
    out = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(columns=COLS)
    return out.sort_values(["game_date"] + KEY, ascending=[False, True, True, True])


def write_atomic(df: pd.DataFrame, path: Path) -> None:
    fd, tmp = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    os.close(fd)
    try:
        df.to_csv(tmp, index=False)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
