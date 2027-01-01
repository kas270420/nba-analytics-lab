from datetime import datetime, timedelta
import html
import os
import shutil
import tempfile
import unicodedata
from pathlib import Path
from zoneinfo import ZoneInfo
import duckdb
import numpy as np
import pandas as pd
import requests
import streamlit as st

from nbalab.metrics import cumple
from nbalab.minutes import scale_minutes
from nbalab.simulation import MARKETS, simulate_game

st.set_page_config(
    page_title="NBA Lab · Proyecciones",
    page_icon="🏀",
    layout="wide",
    initial_sidebar_state="collapsed",
)

OWNER = "kas270420"
REPO = "nba-analytics-lab"
BRANCH = "main"
ROOT = Path(__file__).resolve().parent
DB_PATH = str(ROOT / "nba_lab.duckdb")
# La NBA organiza su calendario con la hora del este de EE. UU.
TODAY_DATE = datetime.now(ZoneInfo("America/New_York")).date()
TODAY_STR = TODAY_DATE.isoformat()
FUTURE_DAYS = 5
SLATE_LABEL = "Resumen de la jornada"

NBA_TEAM_NAMES = {
    "1610612737": ("ATL", "Atlanta Hawks"), "1610612738": ("BOS", "Boston Celtics"),
    "1610612751": ("BKN", "Brooklyn Nets"), "1610612766": ("CHA", "Charlotte Hornets"),
    "1610612741": ("CHI", "Chicago Bulls"), "1610612739": ("CLE", "Cleveland Cavaliers"),
    "1610612742": ("DAL", "Dallas Mavericks"), "1610612743": ("DEN", "Denver Nuggets"),
    "1610612765": ("DET", "Detroit Pistons"), "1610612744": ("GSW", "Golden State Warriors"),
    "1610612745": ("HOU", "Houston Rockets"), "1610612754": ("IND", "Indiana Pacers"),
    "1610612746": ("LAC", "LA Clippers"), "1610612747": ("LAL", "Los Angeles Lakers"),
    "1610612763": ("MEM", "Memphis Grizzlies"), "1610612748": ("MIA", "Miami Heat"),
    "1610612749": ("MIL", "Milwaukee Bucks"), "1610612750": ("MIN", "Minnesota Timberwolves"),
    "1610612740": ("NOP", "New Orleans Pelicans"), "1610612752": ("NYK", "New York Knicks"),
    "1610612760": ("OKC", "Oklahoma City Thunder"), "1610612753": ("ORL", "Orlando Magic"),
    "1610612755": ("PHI", "Philadelphia 76ers"), "1610612756": ("PHX", "Phoenix Suns"),
    "1610612757": ("POR", "Portland Trail Blazers"), "1610612758": ("SAC", "Sacramento Kings"),
    "1610612759": ("SAS", "San Antonio Spurs"), "1610612761": ("TOR", "Toronto Raptors"),
    "1610612762": ("UTA", "Utah Jazz"), "1610612764": ("WAS", "Washington Wizards"),
}

ABBR_TO_TEAM_ID = {v[0]: k for k, v in NBA_TEAM_NAMES.items()}

COUNCIL_FILES = [
    "council/COUNCIL_CHARTER.md",
    "council/COUNCIL_INSTRUCTIONS.md",
    "council/PRE_RUN_CHECKLIST.md",
    "council/NBA_X_REPORTERS.md",
]

st.markdown("""
<style>
  @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');

  :root {
    --bg: #F3F5F8;
    --surface: #FFFFFF;
    --primary: #374DF5;
    --primary-dark: #1E2F9C;
    --text: #1E2229;
    --muted: #5A6270;
    --line: #E2E6EE;
    --ok-bg: #DCFCE7;
    --ok-fg: #14532D;
    --ok-line: #16A34A;
    --bad-bg: #FEE2E2;
    --bad-fg: #7F1D1D;
    --bad-line: #DC2626;
    --radius: 16px;
  }

  html, body, [class*="css"] {
    font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif;
    color: var(--text);
  }
  .stApp { background: var(--bg); }
  .block-container { padding: 1rem 1.5rem 2.4rem 1.5rem; max-width: 100%; }

  .topbar {
    background: linear-gradient(135deg, var(--primary-dark) 0%, var(--primary) 100%);
    color: #FFFFFF;
    border-radius: var(--radius);
    padding: 16px 22px;
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 12px;
    margin-bottom: 12px;
    box-shadow: 0 8px 24px rgba(55, 77, 245, 0.16);
  }
  .brand-row { display: flex; align-items: center; gap: 12px; }
  .brand-badge {
    width: 38px; height: 38px; border-radius: 12px;
    background: rgba(255, 255, 255, 0.18);
    color: #FFFFFF;
    display: flex; align-items: center; justify-content: center;
    font-weight: 800; font-size: 0.85rem;
  }
  .topbar h1 { margin: 0; font-size: 1.2rem; font-weight: 800; letter-spacing: -0.02em; color: #FFFFFF; }

  .gate-chip { padding: 6px 13px; border-radius: 999px; font-size: 0.76rem; font-weight: 700; }
  .gate-ok { background: var(--ok-bg); color: var(--ok-fg); }
  .gate-hold { background: var(--bad-bg); color: var(--bad-fg); }

  .nav-shell {
    background: var(--surface);
    border: 1px solid var(--line);
    border-radius: var(--radius);
    padding: 14px 18px;
    margin-bottom: 12px;
    box-shadow: 0 2px 8px rgba(30, 34, 41, 0.04);
  }

  .strip-5 {
    display: grid;
    grid-template-columns: 1.35fr repeat(4, minmax(0, 1fr));
    gap: 12px;
    margin-bottom: 14px;
  }
  .stat-tile {
    background: var(--surface);
    border: 1px solid var(--line);
    border-radius: var(--radius);
    padding: 14px 18px;
    box-shadow: 0 2px 8px rgba(30, 34, 41, 0.04);
  }
  .stat-tile.match-tile {
    background: linear-gradient(135deg, var(--primary-dark) 0%, var(--primary) 100%);
    border-color: transparent;
    color: #FFFFFF;
  }
  .stat-k {
    font-size: 0.7rem; font-weight: 700; text-transform: uppercase;
    letter-spacing: 0.05em; color: var(--muted);
  }
  .match-tile .stat-k { color: rgba(255, 255, 255, 0.85); }
  .stat-v { font-size: 1.4rem; font-weight: 800; margin-top: 3px; font-variant-numeric: tabular-nums; }
  .stat-s { font-size: 0.76rem; color: rgba(255, 255, 255, 0.88); margin-top: 2px; }

  div[data-baseweb="tab-list"] {
    background: var(--surface) !important;
    border: 1px solid var(--line) !important;
    border-radius: var(--radius) !important;
    padding: 5px !important;
    gap: 6px !important;
    margin-bottom: 12px !important;
  }
  button[data-baseweb="tab"] {
    border: none !important;
    border-radius: 12px !important;
    padding: 8px 16px !important;
    color: var(--muted) !important;
    font-weight: 600 !important;
    font-size: 0.88rem !important;
    background: transparent !important;
  }
  button[data-baseweb="tab"][aria-selected="true"] {
    background: var(--primary) !important;
    color: #FFFFFF !important;
    font-weight: 700 !important;
  }
  div[data-baseweb="tab-highlight"] { display: none !important; }

  .pick-box {
    background: var(--surface);
    border: 1px solid var(--line);
    border-left: 4px solid #94A3B8;
    border-radius: var(--radius);
    padding: 13px 16px;
    margin-bottom: 10px;
    box-shadow: 0 2px 6px rgba(30, 34, 41, 0.03);
  }
  .pick-box.ok { background: #F0FDF4; border-color: #BBF7D0; border-left-color: var(--ok-line); }
  .pick-box.bad { background: #FEF2F2; border-color: #FECACA; border-left-color: var(--bad-line); }
  .pick-top { display: flex; justify-content: space-between; align-items: center; gap: 10px; font-weight: 700; font-size: 0.94rem; }
  .pick-tag {
    padding: 3px 10px; border-radius: 999px; font-size: 0.78rem; font-weight: 700;
    background: var(--bg); color: var(--text); font-variant-numeric: tabular-nums;
  }
  .ok .pick-tag { background: var(--ok-bg); color: var(--ok-fg); }
  .bad .pick-tag { background: var(--bad-bg); color: var(--bad-fg); }
  .pick-sub { font-size: 0.8rem; color: var(--muted); margin-top: 4px; }

  .ring-grid {
    display: grid; grid-template-columns: repeat(auto-fit, minmax(155px, 1fr));
    gap: 12px; margin-bottom: 14px;
  }
  .ring-box {
    background: var(--surface); border: 1px solid var(--line);
    border-radius: var(--radius); padding: 14px; text-align: center;
    box-shadow: 0 2px 8px rgba(30, 34, 41, 0.04);
  }
  .ring-lbl { font-size: 0.88rem; font-weight: 700; margin-top: 6px; }
  .ring-sub { font-size: 0.76rem; color: var(--muted); }

  .conc-box {
    background: var(--surface); border: 1px solid var(--line);
    border-radius: var(--radius); padding: 14px 18px; margin-bottom: 10px;
    box-shadow: 0 2px 8px rgba(30, 34, 41, 0.04);
  }
  div[data-testid="stDataFrame"] { font-variant-numeric: tabular-nums; }

  @media (max-width: 1100px) {
    .strip-5 { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    .stat-tile.match-tile { grid-column: 1 / -1; }
  }
</style>
""", unsafe_allow_html=True)


def team_abbr(tid):
    s = str(tid).strip()
    return NBA_TEAM_NAMES[s][0] if s in NBA_TEAM_NAMES else s.upper()


def team_full(tid):
    s = str(tid).strip()
    return NBA_TEAM_NAMES[s][1] if s in NBA_TEAM_NAMES else s


# Marcador y box scores públicos de ESPN (no oficial, sin clave).
# No añadir "User-Agent" de navegador: ESPN puede rechazarlo con error 403.
ESPN_URL = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba"
ESPN_ABBR = {"GS": "GSW", "NO": "NOP", "NY": "NYK", "SA": "SAS", "UTAH": "UTA", "WSH": "WAS"}


@st.cache_data(ttl=60)
def espn_marcador(fecha: str):
    r = requests.get(f"{ESPN_URL}/scoreboard", params={"dates": fecha.replace("-", "")}, timeout=12)
    r.raise_for_status()
    games = []
    for ev in r.json().get("events", []):
        sides = {c["homeAway"]: c for c in ev["competitions"][0]["competitors"]}
        away, home = (
            ESPN_ABBR.get(sides[k]["team"]["abbreviation"], sides[k]["team"]["abbreviation"])
            for k in ("away", "home")
        )
        status = ev["status"]["type"]
        score = "" if status["state"] == "pre" else f"{sides['away'].get('score', '')}–{sides['home'].get('score', '')}"
        games.append({
            "game_id": str(ev["id"]), "event_id": str(ev["id"]), "game_date": fecha,
            "away": away, "home": home, "label": f"{away} @ {home}",
            "state": status["state"], "status": status.get("shortDetail", ""), "marcador": score,
        })
    return games


@st.cache_data(ttl=300)
def espn_box(event_id: str):
    r = requests.get(f"{ESPN_URL}/summary", params={"event": event_id}, timeout=12)
    r.raise_for_status()

    def num(text, part=0):
        try:
            return float(str(text).split("-")[part])
        except (ValueError, IndexError):
            return np.nan

    rows = []
    for block in r.json().get("boxscore", {}).get("players", []):
        abbr = block["team"]["abbreviation"]
        group = block["statistics"][0]
        labels = [x.upper() for x in (group.get("names") or group.get("labels") or [])]
        for item in group.get("athletes", []):
            values = dict(zip(labels, item.get("stats", [])))
            if not values or item.get("didNotPlay"):
                continue
            rows.append({
                "team": ESPN_ABBR.get(abbr, abbr),
                "espn_id": str(item["athlete"].get("id", "")),
                "nombre": item["athlete"]["displayName"],
                "pts": num(values.get("PTS")), "reb": num(values.get("REB")), "ast": num(values.get("AST")),
                "fg3m": num(values.get("3PT")), "fg3a": num(values.get("3PT"), 1),
                "fga": num(values.get("FG"), 1), "fta": num(values.get("FT"), 1),
                "tov": num(values.get("TO")), "pf": num(values.get("PF")),
            })
    return pd.DataFrame(rows)


def clave_nombre(name) -> str:
    """'Nikola Jokić' y 'Nikola Jokic' deben coincidir."""
    text = unicodedata.normalize("NFKD", str(name)).encode("ascii", "ignore").decode().lower()
    words = "".join(c for c in text if c.isalnum() or c == " ").split()
    return " ".join(w for w in words if w not in {"jr", "sr", "ii", "iii", "iv"})


def get_slate_for_date(target_date: str):
    try:
        return espn_marcador(target_date)
    except Exception as e:
        st.warning(f"No se pudo leer el marcador en línea ({type(e).__name__}: {e}).")
        return []


def load_name_catalog(con, tables_now):
    frames = []
    path = ROOT / "audits" / "player_names.csv"
    if path.exists():
        frames.append(pd.read_csv(path, dtype={"player_id": str}))
    if "player_dim" in tables_now:
        frames.append(con.execute("SELECT CAST(player_id AS VARCHAR) AS player_id, player_name FROM player_dim").df())
    if not frames:
        return {}
    names = pd.concat(frames, ignore_index=True).dropna(subset=["player_id", "player_name"])
    return dict(zip(names["player_id"].astype(str), names["player_name"].astype(str)))


def resolve_name(pid, raw_name, cat):
    spid = str(pid).strip()
    if spid in cat and cat[spid]:
        return cat[spid]
    sraw = str(raw_name).strip() if pd.notna(raw_name) else ""
    if sraw and not sraw.startswith("Jugador ") and not sraw.startswith("ID "):
        return sraw
    return f"ID {spid}"


def r_int(val):
    if pd.isna(val):
        return None
    return int(round(float(val)))


def abrir_base():
    """Abre una COPIA de la base.

    La app y GitHub comparten nba_lab.duckdb: cuando el pipeline lo actualiza, el servidor
    lo cambia mientras la app sigue encendida. Cada versión se copia con un nombre propio.
    """
    info = os.stat(DB_PATH)
    copia = Path(tempfile.gettempdir()) / f"nba_lab_{info.st_mtime_ns}_{info.st_size}.duckdb"
    try:
        if not copia.exists():
            fd, parcial = tempfile.mkstemp(suffix=".parcial")
            os.close(fd)
            shutil.copyfile(DB_PATH, parcial)
            os.replace(parcial, copia)
        return duckdb.connect(str(copia), read_only=True)
    except Exception as e:
        copia.unlink(missing_ok=True)
        st.error(f"No se pudo abrir la base de datos ({info.st_size:,} bytes). Detalle: {e}")
        st.stop()


@st.cache_data(ttl=300)
def check_council_gate():
    missing = [p for p in COUNCIL_FILES
               if not (ROOT / p).is_file() or (ROOT / p).stat().st_size == 0]
    return ("HOLD" if missing else "OK"), missing


def top5_team_picks(df_g, store, target_abbr, is_proxy=False):
    picks = []
    for idx, row in df_g.iterrows():
        if team_abbr(row["team_id"]) != target_abbr or float(row["min_prev10"]) < 18:
            continue
        player = row["display_name"]
        for m, lbl in [("pts", "Puntos"), ("reb", "Rebotes"), ("ast", "Asistencias")]:
            if m not in store:
                continue
            med = float(np.median(store[m][idx]))
            if med < 2.0:
                continue
            line = max(1, int(np.floor(med * 0.70)))
            prob = int(round(float(np.mean(store[m][idx] >= line)) * 100))
            real_val = None if is_proxy else (r_int(row[m]) if m in df_g.columns else None)
            if real_val is None:
                outcome, status_txt = "neutral", f"{prob}%"
            elif real_val >= line:
                outcome, status_txt = "ok", f"Cumplió · {real_val}"
            else:
                outcome, status_txt = "bad", f"No cumplió · {real_val}"
            picks.append({
                "jugador": player, "linea": f"{line}+ {lbl}", "esperado": int(round(med)),
                "prob": prob, "outcome": outcome, "status_txt": status_txt,
            })
    return sorted(picks, key=lambda x: x["prob"], reverse=True)[:5]


def green_css(flag):
    return "background-color: #DCFCE7; color: #14532D; font-weight: 700;" if flag else ""


# Cuánto se puede fallar y seguir contando como "cerca". Ajusta aquí cada estadística.
MARGEN = {"pts": 1, "reb": 1, "ast": 1, "fg3m": 1, "fg3a": 1, "fga": 1, "fta": 1, "tov": 1, "pf": 1}
COLORES = {"cerca": ("#DCFCE7", "#14532D"), "rango": ("#FEF9C3", "#713F12"), "fuera": ("#FEE2E2", "#7F1D1D")}
TEXTO_NIVEL = {"cerca": "Cerca", "rango": "En rango", "fuera": "Fuera", None: "Sin dato"}


def nivel(real, esp, lo, hi, market):
    if real is None or pd.isna(real):
        return None
    if abs(real - esp) <= MARGEN[market]:
        return "cerca"
    return "rango" if lo <= real <= hi else "fuera"


def css_nivel(n):
    if n not in COLORES:
        return ""
    fondo, letra = COLORES[n]
    return f"background-color:{fondo};color:{letra};font-weight:700;"


# Encabezado agrupado del box score: (grupo, estadística, subcolumnas)
GRUPOS = [
    ("Puntos", [("pts", "", ["esperado", "min", "max", "real"])]),
    ("Rebotes", [("reb", "", ["esperado", "min", "max", "real"])]),
    ("Asistencias", [("ast", "", ["esperado", "min", "max", "real"])]),
    ("Triples", [("fg3m", "", ["esperado", "real"])]),
    ("Intentos", [("fg3a", "3P", ["esperado", "real"]), ("fga", "Campo", ["esperado", "real"]),
                  ("fta", "Libres", ["esperado", "real"])]),
    ("Faltas", [("pf", "Cometidas", ["esperado", "real"])]),
    ("Pérdidas", [("tov", "", ["esperado", "real"])]),
]
CORTO = {"esperado": "Esp.", "min": "Min", "max": "Max", "real": "Real"}


def tabla_box_score(filas, datos):
    """filas: [(idx, equipo, jugador, minutos)]; datos[idx][mercado] = (esp, min, max, real)."""
    top = ['<th rowspan="2" class="fija c1">Equipo</th><th rowspan="2" class="fija c2">Jugador</th><th rowspan="2">Min.</th>']
    low = []
    for grupo, partes in GRUPOS:
        top.append(f'<th colspan="{sum(len(c) for _, _, c in partes)}" class="g">{grupo}</th>')
        for _, titulo, cols in partes:
            for i, col in enumerate(cols):
                etiqueta = f"{titulo} {CORTO[col]}" if titulo else CORTO[col]
                low.append(f'<th class="{"g" if i == 0 else ""}">{etiqueta}</th>')
    body = []
    for idx, equipo, jugador, minutos in filas:
        tds = [f'<td class="fija c1">{html.escape(str(equipo))}</td><td class="fija c2">{html.escape(str(jugador))}</td><td>{minutos}</td>']
        for _, partes in GRUPOS:
            for market, _, cols in partes:
                esp, lo, hi, real = datos[idx][market]
                for i, col in enumerate(cols):
                    cls = ' class="g"' if i == 0 else ""
                    if col != "real":
                        tds.append(f'<td{cls}>{ {"esperado": esp, "min": lo, "max": hi}[col]}</td>')
                    elif real is None:
                        tds.append(f'<td{cls}>—</td>')
                    else:
                        n = nivel(real, esp, lo, hi, market)
                        tds.append(f'<td style="{css_nivel(n)}" title="Rango {lo}–{hi}">{real} <small>({real - esp:+d})</small></td>')
        body.append("<tr>" + "".join(tds) + "</tr>")
    css = (
        "<style>.bx{overflow:auto;max-height:560px;border:1px solid #E5E7EB;border-radius:10px;background:#fff}"
        ".bx table{border-collapse:separate;border-spacing:0;font-size:.82rem;white-space:nowrap;width:100%;color:#111827}"
        ".bx th,.bx td{padding:5px 8px;border-bottom:1px solid #E5E7EB;text-align:right;margin:0}"
        ".bx th{position:sticky;top:0;background:#F3F4F6;z-index:2;text-align:center;height:30px}"
        ".bx tr:nth-child(2) th{top:30px}.bx .g{border-left:2px solid #CBD5E1}"
        ".bx .fija{position:sticky;background:#fff;text-align:left;z-index:1}"
        ".bx th.fija{background:#F3F4F6;z-index:3}.bx .c1{left:0;width:52px;min-width:52px}.bx .c2{left:68px}</style>"
    )
    return (f'{css}<div class="bx"><table><thead><tr>{"".join(top)}</tr><tr>{"".join(low)}</tr></thead>'
            f'<tbody>{"".join(body)}</tbody></table></div>')


def barra_semaforo(etiqueta, niveles):
    evaluados = [n for n in niveles if n]
    total, sin_dato = len(evaluados), len(niveles) - len(evaluados)
    if not total:
        return f"**{etiqueta}:** sin resultados todavía."
    partes, texto = [], []
    for clave in ("cerca", "rango", "fuera"):
        c = evaluados.count(clave)
        pct = 100 * c / total
        partes.append(f'<div style="width:{pct:.2f}%;background:{COLORES[clave][0]}"></div>')
        texto.append(f"{TEXTO_NIVEL[clave]} <b>{pct:.0f}%</b> ({c})")
    return (f'<div style="margin-bottom:12px"><b>{etiqueta}</b> · {total} evaluados · {sin_dato} sin dato'
            f'<div style="display:flex;height:16px;border-radius:8px;overflow:hidden;border:1px solid #CBD5E1">{"".join(partes)}</div>'
            f'<small>{" · ".join(texto)}</small></div>')


def ring_svg(pct, label, detail):
    pct = max(0, min(100, int(round(pct))))
    r = 30
    circ = 2 * np.pi * r
    dash = circ * (pct / 100.0)
    color = "#16A34A" if pct >= 65 else ("#374DF5" if pct >= 45 else "#64748B")
    return (
        f'<div class="ring-box">'
        f'<svg width="76" height="76" viewBox="0 0 76 76">'
        f'<circle cx="38" cy="38" r="{r}" fill="none" stroke="#E2E6EE" stroke-width="7"/>'
        f'<circle cx="38" cy="38" r="{r}" fill="none" stroke="{color}" stroke-width="7" '
        f'stroke-dasharray="{dash:.1f} {circ:.1f}" stroke-linecap="round" transform="rotate(-90 38 38)"/>'
        f'<text x="38" y="43" text-anchor="middle" font-size="14" font-weight="800" fill="#1E2229">{pct}%</text>'
        f'</svg>'
        f'<div class="ring-lbl">{label}</div>'
        f'<div class="ring-sub">{detail}</div>'
        f'</div>'
    )


def _on_date_change():
    st.session_state["game_choice_idx"] = 0


gate_status, gate_missing = check_council_gate()
with st.sidebar:
    injury_ok = st.checkbox("Cruce oficial + reportes confirmado", value=False)
if not injury_ok:
    gate_status = "HOLD"

chip_cls = "gate-ok" if gate_status == "OK" else "gate-hold"
st.markdown(
    f'<header class="topbar"><div class="brand-row"><div class="brand-badge">NBA</div>'
    f'<div><h1>NBA Lab</h1></div></div>'
    f'<span class="gate-chip {chip_cls}">GATE: {gate_status}</span></header>',
    unsafe_allow_html=True,
)
if gate_missing:
    st.error(f"Faltan archivos del council: {', '.join(gate_missing)}")
    st.stop()
if not injury_ok:
    st.warning("Lesiones sin confirmar (GATE: HOLD). Proyecciones provisionales.")
if not os.path.exists(DB_PATH):
    st.error("No se encontró nba_lab.duckdb")
    st.stop()

con = abrir_base()
tables_now = set(con.execute("SHOW TABLES").df()["name"].tolist())
if "player_priors_multi" not in tables_now:
    st.error(f"Falta `player_priors_multi`. Tablas: {sorted(tables_now)}")
    con.close()
    st.stop()

cat = load_name_catalog(con, tables_now)

db_dates = con.execute(
    "SELECT DISTINCT SUBSTR(CAST(game_date AS VARCHAR), 1, 10) AS d FROM player_priors_multi ORDER BY d DESC"
).df()["d"].tolist()

log_dates = []
if "base_player_logs_multi" in tables_now:
    log_dates = con.execute(
        "SELECT DISTINCT SUBSTR(CAST(game_date AS VARCHAR), 1, 10) AS d FROM base_player_logs_multi "
        "WHERE game_date IS NOT NULL"
    ).df()["d"].tolist()

future_dates = [(TODAY_DATE + timedelta(days=d)).isoformat() for d in range(1, FUTURE_DAYS + 1)]
date_options = sorted(set(db_dates + log_dates + [TODAY_STR] + future_dates), reverse=True)
logs_until = None
if "base_player_logs_multi" in tables_now:
    logs_until = con.execute("SELECT MAX(SUBSTR(CAST(game_date AS VARCHAR), 1, 10)) FROM base_player_logs_multi").fetchone()[0]
st.caption(
    f"Base de proyección hasta: {db_dates[0] if db_dates else 'sin datos'} · "
    f"Box scores hasta: {logs_until or 'sin datos'} · Hoy (hora del este): {TODAY_STR}"
)
default_date_idx = date_options.index(TODAY_STR) if TODAY_STR in date_options else 0

games_all = con.execute("""
    SELECT
        CAST(game_id AS VARCHAR) AS game_id,
        SUBSTR(CAST(game_date AS VARCHAR), 1, 10) AS game_date,
        MAX(CAST(team_id AS VARCHAR)) FILTER (WHERE TRY_CAST(home AS BOOLEAN) = FALSE) AS away_id,
        MAX(CAST(team_id AS VARCHAR)) FILTER (WHERE TRY_CAST(home AS BOOLEAN) = TRUE) AS home_id
    FROM player_priors_multi
    GROUP BY 1, 2
    HAVING COUNT(*) >= 4
    ORDER BY 2 DESC, 1 DESC
""").df().dropna(subset=["away_id", "home_id"])

c_date, c_sim, c_pick = st.columns([1.35, 1.25, 4.9], gap="medium")

selected_date = c_date.selectbox(
    "Fecha",
    date_options,
    index=default_date_idx,
    key="sel_date",
    on_change=_on_date_change,
)
n_sim = c_sim.select_slider(
    "Simulaciones",
    options=[1000, 3000, 5000],
    value=5000,
    key="sel_sim",
)

day_games = games_all[games_all["game_date"] == selected_date].reset_index(drop=True)

# Fechas sin priors: los partidos salen del marcador en línea y de los box scores
slate_games = []
if day_games.empty:
    slate_games = list(get_slate_for_date(selected_date))
    if selected_date in log_dates:
        vistos = {(g["away"], g["home"]) for g in slate_games}
        log_games = con.execute(
            """
            SELECT CAST(game_id AS VARCHAR) AS game_id,
                   MAX(CAST(team_id AS VARCHAR)) FILTER (WHERE TRY_CAST(home AS BOOLEAN) = FALSE) AS away_id,
                   MAX(CAST(team_id AS VARCHAR)) FILTER (WHERE TRY_CAST(home AS BOOLEAN) = TRUE) AS home_id
            FROM base_player_logs_multi
            WHERE SUBSTR(CAST(game_date AS VARCHAR), 1, 10) = ?
            GROUP BY 1
            ORDER BY 1
            """,
            [selected_date],
        ).df().dropna(subset=["away_id", "home_id"])
        for gm in log_games.itertuples():
            away, home = team_abbr(gm.away_id), team_abbr(gm.home_id)
            if (away, home) not in vistos:
                slate_games.append({"game_id": gm.game_id, "game_date": selected_date, "away": away,
                                    "home": home, "label": f"{away} @ {home}", "status": "Final"})

use_live_slate = False
if not day_games.empty:
    game_ids = day_games["game_id"].tolist()
    game_pairs = [(team_abbr(a), team_abbr(h)) for a, h in zip(day_games["away_id"], day_games["home_id"])]
    game_labels = [f"{a} @ {h}" for a, h in game_pairs]
elif slate_games:
    use_live_slate = True
    game_ids = [g["game_id"] for g in slate_games]
    game_labels = [g["label"] for g in slate_games]
    game_pairs = [(g["away"], g["home"]) for g in slate_games]
else:
    game_ids, game_labels, game_pairs = [], [], []

menu_options = game_labels + [SLATE_LABEL] if game_labels else [SLATE_LABEL]
if "game_choice_idx" not in st.session_state or st.session_state["game_choice_idx"] >= len(menu_options):
    st.session_state["game_choice_idx"] = 0

selected_menu = c_pick.radio(
    "Partido o vista del día",
    options=menu_options,
    index=st.session_state["game_choice_idx"],
    horizontal=True,
    key=f"radio_games_{selected_date}",
)
st.session_state["game_choice_idx"] = menu_options.index(selected_menu)
st.markdown('</div>', unsafe_allow_html=True)

if not game_labels:
    latest_db_date = db_dates[0] if db_dates else None
    msg = f"No hay partidos disponibles para {selected_date}."
    if latest_db_date:
        msg += f" Última fecha en DuckDB: {latest_db_date}."
    st.warning(msg)
    con.close()
    st.stop()

if selected_menu == SLATE_LABEL:
    if use_live_slate:
        st.info(f"Cartelera ({selected_date}): {len(slate_games)} partidos. Elige uno arriba para ver su proyección.")
        st.dataframe(
            pd.DataFrame(slate_games).reindex(columns=["label", "status", "marcador"]).rename(
                columns={"label": "Partido", "status": "Estado", "marcador": "Marcador (visitante–local)"}),
            use_container_width=True, hide_index=True,
        )
        con.close()
        st.stop()

    day_sql = """
        SELECT *
        FROM player_priors_multi
        WHERE SUBSTR(CAST(game_date AS VARCHAR), 1, 10) = ?
          AND min_prev10 IS NOT NULL
    """
    day_df = con.execute(day_sql, [selected_date]).df()
    st.markdown(
        f'<div class="strip-5">'
        f'<div class="stat-tile match-tile"><div class="stat-k">Jornada</div><div class="stat-v">{selected_date}</div><div class="stat-s">{len(game_labels)} partidos</div></div>'
        f'<div class="stat-tile"><div class="stat-k">Jugadores</div><div class="stat-v">{day_df["player_id"].nunique() if not day_df.empty else 0}</div></div>'
        f'<div class="stat-tile"><div class="stat-k">Puntos</div><div class="stat-v">{int(round(day_df["pts"].fillna(0).sum())) if not day_df.empty and "pts" in day_df.columns else 0}</div></div>'
        f'<div class="stat-tile"><div class="stat-k">Rebotes</div><div class="stat-v">{int(round(day_df["reb"].fillna(0).sum())) if not day_df.empty and "reb" in day_df.columns else 0}</div></div>'
        f'<div class="stat-tile"><div class="stat-k">Asistencias</div><div class="stat-v">{int(round(day_df["ast"].fillna(0).sum())) if not day_df.empty and "ast" in day_df.columns else 0}</div></div>'
        f'</div>',
        unsafe_allow_html=True,
    )
    if not day_df.empty:
        day_df["eq"] = day_df["team_id"].map(team_abbr)
        team_sum = day_df.groupby("eq", as_index=False).agg(
            Jugadores=("player_id", "nunique"),
            Minutos=("min_prev10", lambda s: int(round(s.sum()))),
            Puntos=("pts", lambda s: int(round(s.fillna(0).sum()))),
            Rebotes=("reb", lambda s: int(round(s.fillna(0).sum()))),
            Asistencias=("ast", lambda s: int(round(s.fillna(0).sum()))),
        ).sort_values("Puntos", ascending=False)
        st.dataframe(team_sum, use_container_width=True, hide_index=True)
    con.close()
    st.stop()

sel_idx = game_labels.index(selected_menu)
match_label = game_labels[sel_idx]
away_abbr, home_abbr = game_pairs[sel_idx]
gid = game_ids[sel_idx]
is_proxy = False
cierre = pd.DataFrame()  # resultados reales de una fecha sin priors

if not use_live_slate:
    df_g = con.execute(
        """
        SELECT *
        FROM player_priors_multi
        WHERE CAST(game_id AS VARCHAR) = ?
          AND min_prev10 IS NOT NULL
        """,
        [gid],
    ).df()
else:
    is_proxy = True
    tids = [ABBR_TO_TEAM_ID.get(a, a) for a in (away_abbr, home_abbr)]
    df_g = con.execute(
        """
        SELECT * FROM (
            SELECT * FROM player_priors_multi
            WHERE CAST(game_date AS DATE) < CAST(? AS DATE)
              AND CAST(game_date AS DATE) >= CAST(? AS DATE) - INTERVAL 30 DAY
              AND min_prev10 IS NOT NULL
            QUALIFY ROW_NUMBER() OVER (PARTITION BY player_id ORDER BY game_date DESC) = 1
        ) WHERE CAST(team_id AS VARCHAR) IN (?, ?)
        """,
        [selected_date, selected_date, *tids],
    ).df()
    for col in df_g.columns:
        if col.startswith("opp_mult_"):
            df_g[col] = 1.0
    if "base_player_logs_multi" in tables_now:
        cierre = con.execute(
            """
            SELECT CAST(player_id AS VARCHAR) AS pid, CAST(team_id AS VARCHAR) AS tid,
                   pts, reb, ast, fg3m, fg3a, fga, fta, tov, pf
            FROM base_player_logs_multi
            WHERE SUBSTR(CAST(game_date AS VARCHAR), 1, 10) = ?
              AND CAST(team_id AS VARCHAR) IN (?, ?)
            """,
            [selected_date, *tids],
        ).df()
    game = slate_games[sel_idx]
    if game.get("marcador"):
        st.caption(f"{game['status']} · {match_label}: {game['marcador']}")
    if cierre.empty and game.get("state") == "post":
        try:
            box = espn_box(game["event_id"])
            nombres = {}
            for pid, raw in zip(df_g["player_id"], df_g.get("player_name", df_g["player_id"])):
                nombres[clave_nombre(resolve_name(pid, raw, cat))] = str(pid)
            if not box.empty:
                box["pid"] = [nombres.get(clave_nombre(n), f"espn-{i}") for n, i in zip(box["nombre"], box["espn_id"])]
                box["tid"] = [str(ABBR_TO_TEAM_ID.get(t, t)) for t in box["team"]]
                cierre = box
                st.caption("Resultados reales tomados de ESPN.")
        except Exception as e:
            st.warning(f"No se pudo leer el box score ({type(e).__name__}: {e}).")
    reales_jugador = cierre.drop_duplicates("pid").set_index("pid") if not cierre.empty else None
    for col in ["pts", "reb", "ast", "fg3m", "fg3a", "fga", "fta", "tov", "pf"]:
        df_g[col] = df_g["player_id"].astype(str).map(reales_jugador[col]) if reales_jugador is not None else np.nan

sin_real = is_proxy and cierre.empty

if df_g.empty:
    st.warning("No hay jugadores para este partido.")
    con.close()
    st.stop()

df_g["team_abbr_tmp"] = df_g["team_id"].map(team_abbr)
orden = ["team_abbr_tmp", "min_prev10"] if is_proxy else ["team_abbr_tmp", "game_date", "min_prev10"]
df_g = df_g[df_g["team_abbr_tmp"].isin({away_abbr, home_abbr})].sort_values(
    orden, ascending=[True] + [False] * (len(orden) - 1)
)
df_g = df_g.drop_duplicates(subset=["team_abbr_tmp", "player_id"], keep="first")
# Limita a rotación activa por equipo para evitar duplicados o inflado de totales
df_g = (
    df_g.groupby("team_abbr_tmp", group_keys=False)
    .head(12)
    .reset_index(drop=True)
)

df_g["min_prev10"] = df_g.groupby("team_abbr_tmp")["min_prev10"].transform(scale_minutes)

raw_col = "player_name_resolved" if "player_name_resolved" in df_g.columns else ("player_name" if "player_name" in df_g.columns else None)
raw_vals = df_g[raw_col].tolist() if raw_col else [""] * len(df_g)
df_g["display_name"] = [resolve_name(p, n, cat) for p, n in zip(df_g["player_id"], raw_vals)]

if not is_proxy:
    st.info("Vista retrospectiva: la plantilla es la de quienes jugaron, así que no cuenta como verificación. La oficial está en audits/misses_log.csv.")

if is_proxy:
    st.warning(
        f"Proyección **PROXY** para {match_label} ({selected_date}) calculada con el último corte por equipo "
        f"en `player_priors_multi`, anterior a esta fecha. La rotación es estimada."
    )

equipos = sorted(df_g["team_id"].unique().tolist(), key=team_abbr)
store = simulate_game(df_g, n_sim=n_sim)

tot_pts_sim = store["pts"].sum(axis=0)
tot_min, tot_exp, tot_max = np.percentile(tot_pts_sim, [10, 50, 90])

if tot_exp > 310:
    st.error(
        f"Alerta de escala: el total simulado ({int(round(tot_exp))} pts) supera el rango NBA esperado. "
        f"Revisa si `rpm_prev10_pts` en `player_priors_multi` contiene puntos por partido en lugar de puntos por minuto."
    )

st.markdown(
    f'<div class="strip-5">'
    f'<div class="stat-tile match-tile"><div class="stat-k">Partido</div><div class="stat-v">{match_label}</div><div class="stat-s">{selected_date}{" · PROXY" if is_proxy else ""}</div></div>'
    f'<div class="stat-tile"><div class="stat-k">Puntos Esperados</div><div class="stat-v">{int(round(tot_exp))}</div></div>'
    f'<div class="stat-tile"><div class="stat-k">Rango p10–p90</div><div class="stat-v">{int(round(tot_min))}–{int(round(tot_max))}</div></div>'
    f'<div class="stat-tile"><div class="stat-k">Local</div><div class="stat-v">{home_abbr}</div></div>'
    f'<div class="stat-tile"><div class="stat-k">Visitante</div><div class="stat-v">{away_abbr}</div></div>'
    f'</div>',
    unsafe_allow_html=True,
)

matrix_rows, datos_box = [], {}
for idx, row in df_g.iterrows():
    p_min, p_exp, p_max = np.percentile(store["pts"][idx], [10, 50, 90])
    r_min, r_exp, r_max = np.percentile(store["reb"][idx], [10, 50, 90])
    a_min, a_exp, a_max = np.percentile(store["ast"][idx], [10, 50, 90])
    fg3_exp = int(round(np.median(store["fg3m"][idx]))) if "fg3m" in store else 0
    fg3a_exp = int(round(np.median(store["fg3a"][idx]))) if "fg3a" in store else 0
    fga_exp = int(round(np.median(store["fga"][idx]))) if "fga" in store else 0
    fta_exp = int(round(np.median(store["fta"][idx]))) if "fta" in store else 0
    tov_exp = int(round(np.median(store["tov"][idx]))) if "tov" in store else 0
    pf_exp = int(round(np.median(store["pf"][idx]))) if "pf" in store else 0

    pts_real = None if sin_real else (r_int(row["pts"]) if "pts" in df_g.columns else None)
    reb_real = None if sin_real else (r_int(row["reb"]) if "reb" in df_g.columns else None)
    ast_real = None if sin_real else (r_int(row["ast"]) if "ast" in df_g.columns else None)
    fg3_real = None if sin_real else (r_int(row["fg3m"]) if "fg3m" in df_g.columns else None)
    fg3a_real = None if sin_real else (r_int(row["fg3a"]) if "fg3a" in df_g.columns else None)
    fga_real = None if sin_real else (r_int(row["fga"]) if "fga" in df_g.columns else None)
    fta_real = None if sin_real else (r_int(row["fta"]) if "fta" in df_g.columns else None)
    tov_real = None if sin_real else (r_int(row["tov"]) if "tov" in df_g.columns else None)
    pf_real = None if sin_real else (r_int(row["pf"]) if "pf" in df_g.columns else None)

    reales = {"pts": pts_real, "reb": reb_real, "ast": ast_real, "fg3m": fg3_real, "fg3a": fg3a_real,
              "fga": fga_real, "fta": fta_real, "tov": tov_real, "pf": pf_real}
    datos_box[idx] = {}
    for m, real in reales.items():
        lo, esp, hi = (int(round(float(q))) for q in np.percentile(store[m][idx], [10, 50, 90]))
        datos_box[idx][m] = (esp, lo, hi, None if real is None or pd.isna(real) else int(real))
    matrix_rows.append({
        "Equipo": row["team_abbr_tmp"], "Jugador": row["display_name"],
        "Minutos": int(round(float(row["min_prev10"]))),
        "Pts · Esperado": int(round(p_exp)), "Pts · Min": int(round(p_min)), "Pts · Max": int(round(p_max)), "Pts · Real": pts_real,
        "Reb · Esperado": int(round(r_exp)), "Reb · Min": int(round(r_min)), "Reb · Max": int(round(r_max)), "Reb · Real": reb_real,
        "Ast · Esperado": int(round(a_exp)), "Ast · Min": int(round(a_min)), "Ast · Max": int(round(a_max)), "Ast · Real": ast_real,
        "Triples": fg3_exp, "Intentos 3P": fg3a_exp, "Intentos Campo": fga_exp, "Intentos Libres": fta_exp, "Pérdidas": tov_exp, "Faltas": pf_exp,
    })

df_matrix = pd.DataFrame(matrix_rows)

tab_future, tab_top5, tab_teams, tab_sem, tab_conc = st.tabs([
    "Future Box Score", "Top 5", "Equipos & Rival", "Semáforo", "Conclusiones",
])

with tab_future:
    eq_vis = [team_abbr(e) for e in equipos]
    eq_filter = st.pills("Equipos", options=eq_vis, default=eq_vis, selection_mode="multi", key=f"flt_{selected_date}_{sel_idx}")
    view_m = df_matrix[df_matrix["Equipo"].isin(eq_filter)] if eq_filter else df_matrix
    filas = [(i, r["Equipo"], r["Jugador"], r["Minutos"]) for i, r in view_m.iterrows()]
    st.markdown(tabla_box_score(filas, datos_box), unsafe_allow_html=True)
    st.caption("Color de la columna Real: verde = a 1 o menos de lo esperado · amarillo = dentro del rango "
               "min–max · rojo = fuera del rango. Entre paréntesis, la diferencia. "
               "Faltas recibidas y robos no aparecen porque el modelo no los proyecta.")

with tab_top5:
    c_home, c_away = st.columns(2, gap="medium")
    for col_ui, title, abbr in [(c_home, f"Local · {home_abbr}", home_abbr), (c_away, f"Visitante · {away_abbr}", away_abbr)]:
        with col_ui:
            st.markdown(f"#### {title}")
            for p in top5_team_picks(df_g, store, abbr, is_proxy=sin_real):
                cls = "" if p["outcome"] == "neutral" else p["outcome"]
                st.markdown(
                    f'<div class="pick-box {cls}"><div class="pick-top"><span>{p["jugador"]} · {p["linea"]}</span>'
                    f'<span class="pick-tag">{p["status_txt"]}</span></div>'
                    f'<div class="pick-sub">Esperado: {p["esperado"]} · Probabilidad: {p["prob"]}%</div></div>',
                    unsafe_allow_html=True,
                )

with tab_teams:
    rows_t, team_met = [], {}
    for eq in equipos:
        mask = (df_g["team_id"] == eq).to_numpy()
        abbr = team_abbr(eq)
        idxs = df_g.index[mask].tolist()
        r = {"Equipo": f"{team_full(eq)} ({abbr})"}
        flags_t = {}
        for m, lbl in [("pts", "Puntos"), ("reb", "Rebotes"), ("ast", "Asistencias"), ("fg3m", "Triples"), ("fga", "Intentos Campo"), ("fta", "Intentos Libres"), ("tov", "Pérdidas"), ("pf", "Faltas")]:
            if m in store:
                tot = store[m][mask].sum(axis=0)
                exp_t, min_t, max_t = int(round(float(np.median(tot)))), int(round(float(np.percentile(tot, 10)))), int(round(float(np.percentile(tot, 90))))
                r[lbl] = f"{exp_t} ({min_t}–{max_t})"
                real_sum = np.nan if is_proxy else (df_g.loc[idxs, m].dropna().sum() if m in df_g.columns else np.nan)
                if is_proxy and not cierre.empty:  # total real de todo el equipo
                    real_sum = cierre.loc[cierre["tid"] == str(eq), m].sum(min_count=1)
                flags_t[lbl] = cumple(real_sum, min_t, exp_t, max_t, m)
        team_met[r["Equipo"]] = flags_t
        rows_t.append(r)
    df_teams = pd.DataFrame(rows_t)
    st.dataframe(
        df_teams.style.apply(lambda row: [green_css(team_met.get(row["Equipo"], {}).get(c, False)) for c in row.index], axis=1),
        use_container_width=True, hide_index=True,
    )

with tab_sem:
    st.caption("Solo cuenta a jugadores proyectados que tienen resultado real. Verde = a 1 o menos; "
               "amarillo = dentro del rango; rojo = fuera. El rango debería contener cerca del 80% de los casos, "
               "así que mira sobre todo el porcentaje verde.")
    sem_rows = []
    for mk, lbl in [("pts", "Puntos"), ("reb", "Rebotes"), ("ast", "Asistencias")]:
        niveles = []
        for idx in df_g.index:
            esp, lo, hi, real = datos_box[idx][mk]
            n = nivel(real, esp, lo, hi, mk)
            niveles.append(n)
            sem_rows.append({"Equipo": df_matrix.loc[idx, "Equipo"], "Jugador": df_matrix.loc[idx, "Jugador"],
                             "Criterio": lbl, "Esperado": esp, "Min": lo, "Max": hi, "Real": real,
                             "Diferencia": None if real is None else real - esp, "Resultado": TEXTO_NIVEL[n]})
        st.markdown(barra_semaforo(lbl, niveles), unsafe_allow_html=True)
    df_sem = pd.DataFrame(sem_rows)
    por_texto = {v: k for k, v in TEXTO_NIVEL.items()}
    st.dataframe(
        df_sem.style.map(lambda v: css_nivel(por_texto.get(v)), subset=["Resultado"]).format(
            {c: "{:.0f}" for c in ["Esperado", "Min", "Max", "Real", "Diferencia"]}, na_rep="—"),
        use_container_width=True, hide_index=True,
    )

with tab_conc:
    for eq in equipos:
        abbr = team_abbr(eq)
        sub_m = df_matrix[df_matrix["Equipo"] == abbr]
        if sub_m.empty:
            continue
        leader = sub_m.sort_values("Pts · Esperado", ascending=False).iloc[0]
        pts_exp_sum = int(sub_m["Pts · Esperado"].sum())
        pts_real_valid = sub_m["Pts · Real"].dropna()
        if is_proxy and not cierre.empty:  # incluye a quienes no estaban proyectados
            pts_real_valid = cierre.loc[cierre["tid"] == str(eq), "pts"].dropna()
        resumen_real = f"Real: <b>{int(pts_real_valid.sum())}</b> ({int(pts_real_valid.sum()) - pts_exp_sum:+d} vs esperado)." if not pts_real_valid.empty else "Sin cierre real registrado."
        st.markdown(
            f'<div class="conc-box"><b>{team_full(eq)} ({abbr})</b> · Esperado: <b>{pts_exp_sum} pts</b> · {resumen_real}<br>'
            f'<span style="color:#5A6270;">Referente: <b>{leader["Jugador"]}</b> ({int(leader["Pts · Esperado"])} pts esperados).</span></div>',
            unsafe_allow_html=True,
        )

con.close()
