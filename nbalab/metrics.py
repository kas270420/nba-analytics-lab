import pandas as pd

MENOS_ES_MEJOR = {"tov", "pf"}


def cumple(real, p10, p50, p90, market) -> bool:
    """Única regla de cumplimiento (la misma que usa la auditoría)."""
    if real is None or pd.isna(real):
        return False
    if market in MENOS_ES_MEJOR:
        return bool(float(real) <= float(p50))
    return bool(float(p10) <= float(real) <= float(p90))
