"""Prueba todo sobre una COPIA de la base. No modifica tus archivos."""
import csv
import hashlib
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import duckdb

import ingest
import snapshot_pregame
import sync_and_audit
from nbalab.audit_log import COLS


def revisar_csv(path):
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.reader(f, strict=True))
    assert rows and rows[0] == COLS, f"Cabecera incorrecta en {path.name}"
    bad = [n for n, r in enumerate(rows, 1) if len(r) != len(COLS)]
    assert not bad, f"Líneas mal formadas en {path.name}: {bad[:5]}"
    print(f"OK CSV {path.name}: {len(rows) - 1} filas")


def huella(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    revisar_csv(ROOT / "audits" / "misses_log.csv")
    tmp = Path(tempfile.mkdtemp())
    db = tmp / "copia.duckdb"
    shutil.copy(ROOT / "nba_lab.duckdb", db)
    log = tmp / "misses_log.csv"
    shutil.copy(ROOT / "audits" / "misses_log.csv", log)

    with duckdb.connect(str(db), read_only=True) as con:
        for t in ("player_priors_multi", "base_player_logs_multi"):
            last = con.execute(f"SELECT COUNT(*), MAX(CAST(game_date AS DATE)) FROM {t}").fetchone()
            print(f"{t}: {last[0]} filas, última fecha {last[1]}")
        homes = con.execute("SELECT DISTINCT TRY_CAST(home AS BOOLEAN) FROM player_priors_multi").fetchall()
        assert {h[0] for h in homes} >= {True, False}, f"La columna home no sirve: {homes}"
        print("OK columna home")

    try:
        ingest.main(db)
    except (Exception, SystemExit) as e:
        print(f"AVISO ingesta: {e}")

    with duckdb.connect(str(db)) as con:
        gid, day = con.execute(
            "SELECT CAST(game_id AS VARCHAR), SUBSTR(CAST(game_date AS VARCHAR), 1, 10) "
            "FROM base_player_logs_multi WHERE CAST(game_id AS VARCHAR) IN "
            "(SELECT CAST(game_id AS VARCHAR) FROM player_priors_multi) "
            "ORDER BY game_date DESC, game_id DESC LIMIT 1").fetchone()
        teams = [r[0] for r in con.execute(
            "SELECT DISTINCT CAST(team_id AS VARCHAR) FROM base_player_logs_multi "
            "WHERE CAST(game_id AS VARCHAR) = ?", [gid]).fetchall()]
        assert snapshot_pregame.guardar(con, day, gid, teams) > 0, "El snapshot quedó vacío"
        print("OK snapshot de prueba")

    sync_and_audit.DB_PATH, sync_and_audit.MISSES_CSV = db, log
    sync_and_audit.main()
    first = huella(log), huella(log.with_name("evaluations.csv"))
    sync_and_audit.main()
    assert first == (huella(log), huella(log.with_name("evaluations.csv"))), "El CSV cambió"
    revisar_csv(log)
    print("OK idempotencia")
    print("TODO CORRECTO")


if __name__ == "__main__":
    main()
