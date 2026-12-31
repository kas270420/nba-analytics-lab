import pandas as pd
import pytest

from nbalab.audit_log import COLS, merge_log, read_log, write_atomic
from nbalab.minutes import scale_minutes


def row(estado, player="7"):
    r = dict.fromkeys(COLS, 1.0)
    r.update(run_id="a", game_date="2026-12-30", game_id="0022600461", team_id="1",
             player_id=player, player_name="X", market="pts", estado_m1ndy=estado)
    return r


def test_merge_idempotent_and_corrects(tmp_path):
    path = tmp_path / "log.csv"
    bad = pd.DataFrame([row("NO_CUMPLIDO")])
    write_atomic(merge_log(read_log(path), bad), path)
    write_atomic(merge_log(read_log(path), bad), path)
    assert len(read_log(path)) == 1
    assert read_log(path)["game_id"].iloc[0] == "0022600461"
    assert merge_log(read_log(path), pd.DataFrame([row("CUMPLIDO")])).empty


def test_corrupt_log_raises(tmp_path):
    path = tmp_path / "log.csv"
    path.write_text("a,b\n1,2\n")
    with pytest.raises(ValueError):
        read_log(path)


@pytest.mark.parametrize("mins", [[24] * 12, [40, 38, 36, 20, 10, 8, 5], [30] * 6])
def test_scale_minutes(mins):
    out = scale_minutes(pd.Series(mins))
    assert out.sum() == pytest.approx(240)
    assert out.max() <= 42 + 1e-9


def test_cumple():
    from nbalab.metrics import cumple
    assert cumple(5, 3, 4, 6, "pts")
    assert not cumple(7, 3, 4, 6, "pts")
    assert cumple(1, 0, 2, 4, "tov")
    assert not cumple(3, 0, 2, 4, "tov")
    assert not cumple(None, 0, 1, 2, "pts")


def test_merge_empty():
    empty = pd.DataFrame(columns=COLS)
    assert merge_log(empty, empty).empty
    assert len(merge_log(pd.DataFrame([row("NO_CUMPLIDO")]), empty)) == 1
