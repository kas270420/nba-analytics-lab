import pandas as pd


def scale_minutes(minutes: pd.Series, total: float = 240.0, cap: float = 42.0) -> pd.Series:
    """Reparte exactamente `total` minutos de un equipo, sin pasar de `cap` por jugador."""
    m = minutes.fillna(0).astype(float).clip(0, cap)
    if (m > 0).sum() * cap < total:
        return m  # plantilla incompleta: no inventar minutos
    out = m.copy()
    fixed = pd.Series(False, index=m.index)
    while True:
        rest = total - cap * fixed.sum()
        out[~fixed] = m[~fixed] * rest / m[~fixed].sum()
        over = ~fixed & (out > cap)
        if not over.any():
            return out
        out[over] = cap
        fixed |= over
