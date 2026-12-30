from datetime import date, timedelta
from io import StringIO
import os
import duckdb
import numpy as np
import pandas as pd
import requests
import streamlit as st

st.set_page_config(
    page_title="NBA Lab · Broadcast",
    page_icon="🏀",
    layout="wide",
    initial_sidebar_state="collapsed",
)

OWNER = "kas270420"
REPO = "nba-analytics-lab"
BRANCH = "main"
DB_PATH = "nba_lab.duckdb"
TODAY_DATE = date(2026, 12, 30)
TODAY_STR = TODAY_DATE.isoformat()
FUTURE_DAYS = 5
MARKETS = ["pts", "reb", "ast", "pf", "tov", "fg3m", "fta", "fga", "fg3a"]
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

# Ventana de partidos visibles para los siguientes 5 días (solo agenda; sin simulación futura)
UPCOMING_SLATE = {
    "2026-12-30": [("OKC", "MIL"), ("SAS", "MEM"), ("DAL", "MIA"), ("IND", "LAC"), ("CHA", "ORL"), ("CHI", "ATL")],
    "2026-12-31": [("BOS", "LAL"), ("DEN", "PHX"), ("NYK", "GSW"), ("CLE", "NOP")],
    "2027-01-01": [("PHI", "HOU"), ("MIN", "TOR"), ("SAC", "POR")],
    "2027-01-02": [("MIL", "BOS"), ("OKC", "DAL"), ("MIA", "ATL"), ("DEN", "LAC")],
    "2027-01-03": [("LAL", "PHX"), ("GSW", "CHI"), ("NYK", "IND"), ("MEM", "SAS")],
    "2027-01-04": [("BOS", "CLE"), ("HOU", "OKC"), ("TOR", "MIA"), ("POR", "DEN")],
}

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
    --bg: #090d16;
    --panel: #111827;
    --panel-2: #162033;
    --line: rgba(148, 163, 184, 0.18);
    --text: #f1f5f9;
    --muted: #94a3b8;
    --accent: #38bdf8;
    --accent-grad: linear-gradient(135deg, #0ea5e9 0%, #2563eb 100%);
    --ok-bg: rgba(34, 197, 94, 0.16);
    --ok-fg: #4ade80;
    --ok-line: #22c55e;
    --bad-bg: rgba(239, 68, 68, 0.16);
    --bad-fg: #f87171;
    --bad-line: #ef4444;
    --radius: 16px;
  }

  html, body, [class*="css"] {
    font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif;
    color: var(--text);
  }
  .stApp {
    background:
      radial-gradient(circle at 12% 0%, rgba(56, 189, 248, 0.12), transparent 36%),
      radial-gradient(circle at 88% 8%, rgba(37, 99, 235, 0.14), transparent 38%),
      var(--bg);
  }
  .block-container { padding: 1rem 1.6rem 2.5rem 1.6rem; max-width: 100%; }

  .topbar {
    background: rgba(17, 24, 39, 0.88);
    backdrop-filter: blur(12px);
    border: 1px solid var(--line);
    border-radius: var(--radius);
    padding: 14px 20px;
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 12px;
    margin-bottom: 12px;
  }
  .brand-row { display: flex; align-items: center; gap: 12px; }
  .brand-badge {
    width: 38px; height: 38px; border-radius: 12px;
    background: var(--accent-grad); color: #06101d;
    display: flex; align-items: center; justify-content: center;
    font-weight: 800; font-size: 0.85rem;
  }
  .topbar h1 { margin: 0; font-size: 1.15rem; font-weight: 800; letter-spacing: -0.02em; }
  .topbar p { margin: 2px 0 0 0; font-size: 0.8rem; color: var(--muted); }

  .gate-chip {
    padding: 6px 13px; border-radius: 999px; font-size: 0.75rem; font-weight: 700;
    border: 1px solid var(--line);
  }
  .gate-ok { background: var(--ok-bg); color: var(--ok-fg); border-color: rgba(34,197,94,0.35); }
  .gate-hold { background: var(--bad-bg); color: var(--bad-fg); border-color: rgba(239,68,68,0.35); }

  .nav-shell {
    background: var(--panel);
    border: 1px solid var(--line);
    border-radius: var(--radius);
    padding: 12px 16px;
    margin-bottom: 12px;
  }

  .strip-5 {
    display: grid;
    grid-template-columns: 1.35fr repeat(4, minmax(0, 1fr));
    gap: 10px;
    margin-bottom: 14px;
  }
  .stat-tile {
    background: var(--panel);
    border: 1px solid var(--line);
    border-radius: var(--radius);
    padding: 13px 16px;
  }
  .stat-tile.match-tile {
    background: var(--accent-grad);
    border-color: transparent;
    color: #ffffff;
  }
  .stat-k {
    font-size: 0.68rem; font-weight: 700; text-transform: uppercase;
    letter-spacing: 0.06em; color: var(--muted);
  }
  .match-tile .stat-k { color: rgba(255,255,255,0.82); }
  .stat-v {
    font-size: 1.4rem; font-weight: 800; margin-top: 3px;
    font-variant-numeric: tabular-nums;
  }
  .stat-s { font-size: 0.75rem; color: rgba(255,255,255,0.86); margin-top: 2px; }

  /* Pestañas modernas tipo cápsula oscura */
  div[data-baseweb="tab-list"] {
    background: var(--panel) !important;
    border: 1px solid var(--line) !important;
    border-radius: 14px !important;
    padding: 5px !important;
    gap: 6px !important;
    margin-bottom: 12px !important;
  }
  button[data-baseweb="tab"] {
    border: none !important;
    border-radius: 10px !important;
    padding: 8px 16px !important;
    color: var(--muted) !important;
    font-weight: 600 !important;
    font-size: 0.88rem !important;
    background: transparent !important;
  }
  button[data-baseweb="tab"][aria-selected="true"] {
    background: var(--panel-2) !important;
    color: var(--accent) !important;
    box-shadow: inset 0 0 0 1px rgba(56, 189, 248, 0.35) !important;
  }
  div[data-baseweb="tab-highlight"] { display: none !important; }

  .pick-box {
    background: var(--panel);
    border: 1px solid var(--line);
    border-left: 3px solid #64748b;
    border-radius: 14px;
    padding: 12px 15px;
    margin-bottom: 9px;
  }
  .pick-box.ok { background: rgba(34,197,94,0.08); border-color: rgba(34,197,94,0.3); border-left-color: var(--ok-line); }
  .pick-box.bad { background: rgba(239,68,68,0.08); border-color: rgba(239,68,68,0.3); border-left-color: var(--bad-line); }
  .pick-top { display: flex; justify-content: space-between; align-items: center; gap: 10px; font-weight: 700; font-size: 0.94rem; }
  .pick-tag {
    padding: 3px 10px; border-radius: 999px; font-size: 0.76rem; font-weight: 700;
    background: var(--panel-2); color: var(--text); font-variant-numeric: tabular-nums;
  }
  .ok .pick-tag { background: var(--ok-bg); color: var(--ok-fg); }
  .bad .pick-tag { background: var(--bad-bg); color: var(--bad-fg); }
  .pick-sub { font-size: 0.8rem; color: var(--muted); margin-top: 4px; }

  .ring-grid {
    display: grid; grid-template-columns: repeat(auto-fit, minmax(155px, 1fr));
    gap: 10px; margin-bottom: 14px;
  }
  .ring-box {
    background: var(--panel); border: 1px solid var(--line);
    border-radius: var(--radius); padding: 14px; text-align: center;
  }
  .ring-lbl { font-size: 0.88rem; font-weight: 700; margin-top: 6px; }
  .ring-sub { font-size: 0.76rem; color: var(--muted); }

  .conc-box {
    background: var(--panel); border: 1px solid var(--line);
    border-radius: 14px; padding: 14px 16px; margin-bottom: 10px;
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


@st.cache_data(ttl=3600)
def fetch_remote_names():
    names = {}
    url = f"https://raw.githubusercontent.com/{OWNER}/{REPO}/{BRANCH}/audits/player_names.csv"
    try:
        r = requests.get(url, timeout=8)
        if r.status_code == 200 and r.text.strip():
            df_r = pd.read_csv(StringIO(r.text))
            for _, row in df_r.iterrows():
                pid = str(row.get("player_id", "")).strip()
                nm = str(row.get("player_name", "")).strip()
                if pid and nm and nm.lower() != "nan":
                    names[pid] = nm
    except Exception:
        pass
    return names


def load_name_catalog(con, tables_now):
    cat = dict(fetch_remote_names())
    if os.path.exists("audits/player_names.csv"):
        df_c = pd.read_csv("audits/player_names.csv")
        for _, r in df_c.iterrows():
            pid = str(r.get("player_id", "")).strip()
            nm = str(r.get("player_name", "")).strip()
            if pid and nm and nm.lower() != "nan":
                cat[pid] = nm
    if "player_dim" in tables_now:
        df_d = con.execute("SELECT CAST(player_id AS VARCHAR) AS player_id, player_name FROM player_dim").df()
        for _, r in df_d.iterrows():
            pid = str(r.get("player_id", "")).strip()
            nm = str(r.get("player_name", "")).strip()
            if pid and nm and nm.lower() != "nan":
                cat[pid] = nm
    return cat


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


@st.cache_data(ttl=300)
def check_council_gate():
    missing = []
    for p in COUNCIL_FILES:
        url = f"https://raw.githubusercontent.com/{OWNER}/{REPO}/{BRANCH}/{p}"
        try:
            r = requests.get(url, timeout=8)
            if r.status_code != 200 or not r.text.strip():
                missing.append(p)
        except Exception:
            missing.append(p)
    return ("OK" if not missing else "HOLD"), missing


def simulate_game(df_g: pd.DataFrame, n_sim: int = 3000, seed: int = 42):
    rng = np.random.default_rng(seed)
    teams = df_g["team_id"].unique()
    pace_mult = {t: np.clip(rng.normal(1.0, 0.045, size=n_sim), 0.85, 1.15) for t in teams}
    store = {}
    for m in MARKETS:
        rpm_c, mult_c = f"rpm_prev10_{m}", f"opp_mult_{m}"
        if rpm_c not in df_g.columns:
            continue
        mat = np.zeros((len(df_g), n_sim), dtype=np.float64)
        for i, (_, row) in enumerate(df_g.iterrows()):
            pf = pace_mult[row["team_id"]]
            min_s = np.clip(rng.normal(row["min_prev10"], 4.5, size=n_sim), 0, 48)
            opp_f = np.clip(float(row[mult_c]) if pd.notna(row[mult_c]) else 1.0, 0.75, 1.30)
            rpm = max(float(row[rpm_c]) if pd.notna(row[rpm_c]) else 0.0, 0.0)
            draws = rng.poisson(np.clip(min_s * rpm * pf * opp_f, 0.02, 80.0)).astype(float)
            if m == "pf":
                draws = np.clip(draws, 0, 6)
            mat[i] = draws
        store[m] = mat
    if "fga" in store and "fg3a" in store:
        store["fg3a"] = np.minimum(store["fg3a"], store["fga"])
    if "fg3a" in store and "fg3m" in store:
        store["fg3m"] = np.minimum(store["fg3m"], store["fg3a"])
    return store


def top5_team_picks(df_g, store, target_abbr):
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
            real_val = r_int(row[m]) if m in df_g.columns else None
            if real_val is None:
                outcome, status_txt = "neutral", f"{prob}%"
            elif real_val >= line:
                outcome, status_txt = "ok", f"Cumplió · {real_val}"
            else:
                outcome, status_txt = "bad", f"No cumplió · {real_val}"
            picks.append({"jugador": player, "linea": f"{line}+ {lbl}", "esperado": int(round(med)), "prob": prob, "outcome": outcome, "status_txt": status_txt})
    return sorted(picks, key=lambda x: x["prob"], reverse=True)[:5]


def strict_met(actual, mn, mx, exp_val, market_key):
    if actual is None or pd.isna(actual):
        return False
    a = float(actual)
    return (a <= float(exp_val)) if market_key in {"tov", "pf"} else (float(mn) <= a <= float(mx))


def green_css(flag):
    return "background-color: rgba(34,197,94,0.22); color: #4ade80; font-weight: 700;" if flag else ""


def ring_svg(pct, label, detail):
    pct = max(0, min(100, int(round(pct))))
    r = 30
    circ = 2 * np.pi * r
    dash = circ * (pct / 100.0)
    color = "#22c55e" if pct >= 65 else ("#38bdf8" if pct >= 45 else "#64748b")
    return (
        f'<div class="ring-box">'
        f'<svg width="76" height="76" viewBox="0 0 76 76">'
        f'<circle cx="38" cy="38" r="{r}" fill="none" stroke="rgba(148,163,184,0.2)" stroke-width="7"/>'
        f'<circle cx="38" cy="38" r="{r}" fill="none" stroke="{color}" stroke-width="7" '
        f'stroke-dasharray="{dash:.1f} {circ:.1f}" stroke-linecap="round" transform="rotate(-90 38 38)"/>'
        f'<text x="38" y="43" text-anchor="middle" font-size="14" font-weight="800" fill="#f1f5f9">{pct}%</text>'
        f'</svg>'
        f'<div class="ring-lbl">{label}</div>'
        f'<div class="ring-sub">{detail}</div>'
        f'</div>'
    )


gate_status, _ = check_council_gate()
with st.sidebar:
    injury_ok = st.checkbox("Cruce oficial + reportes confirmado", value=True)
if gate_status == "OK" and not injury_ok:
    gate_status = "HOLD"

chip_cls = "gate-ok" if gate_status == "OK" else "gate-hold"
st.markdown(
    f'<header class="topbar"><div class="brand-row"><div class="brand-badge">NBA</div>'
    f'<div><h1>NBA Lab · Broadcast</h1><p>Calendario +5 días · Proyecciones activas hasta {TODAY_STR}</p></div></div>'
    f'<span class="gate-chip {chip_cls}">GATE: {gate_status}</span></header>',
    unsafe_allow_html=True,
)
if gate_status != "OK" or not os.path.exists(DB_PATH):
    st.stop()

con = duckdb.connect(DB_PATH, read_only=True)
tables_now = set(con.execute("SHOW TABLES").df()["name"].tolist())
if "player_priors_multi" not in tables_now:
    st.error(f"Falta `player_priors_multi`. Tablas: {sorted(tables_now)}")
    st.stop()

cat = load_name_catalog(con, tables_now)

db_dates = con.execute(
    "SELECT DISTINCT SUBSTR(CAST(game_date AS VARCHAR), 1, 10) AS d FROM player_priors_multi ORDER BY d DESC"
).df()["d"].tolist()

future_dates = [(TODAY_DATE + timedelta(days=d)).isoformat() for d in range(1, FUTURE_DAYS + 1)]
date_options = sorted(set(db_dates + [TODAY_STR] + future_dates), reverse=True)
default_date_idx = date_options.index(TODAY_STR) if TODAY_STR in date_options else 0

games_all = con.execute("""
    SELECT game_id, SUBSTR(CAST(game_date AS VARCHAR), 1, 10) AS game_date, LIST(DISTINCT team_id) AS teams
    FROM player_priors_multi WHERE games_prev10 >= 3
    GROUP BY game_id, game_date ORDER BY game_date DESC, game_id DESC LIMIT 240
""").df()

st.markdown('<div class="nav-shell">', unsafe_allow_html=True)
c_date, c_sim, c_games = st.columns([1.25, 1.25, 5.0], gap="medium")
selected_date = c_date.selectbox("Fecha", date_options, index=default_date_idx, key="sel_date")
n_sim = c_sim.select_slider("Simulaciones", options=[1000, 3000, 5000], value=5000, key="sel_sim")

day_games = games_all[games_all["game_date"] == selected_date].reset_index(drop=True)
if not day_games.empty:
    game_labels = [f"{' @ '.join(team_abbr(t) for t in r['teams'])}" for _, r in day_games.iterrows()]
    game_pairs = [tuple(team_abbr(t) for t in r["teams"][:2]) for _, r in day_games.iterrows()]
else:
    upcoming = UPCOMING_SLATE.get(selected_date, [])
    game_labels = [f"{v} @ {l}" for v, l in upcoming]
    game_pairs = upcoming

menu_labels = game_labels + [SLATE_LABEL] if game_labels else [SLATE_LABEL]
state_key = f"active_game_{selected_date}"
if st.session_state.get(state_key) not in menu_labels:
    st.session_state[state_key] = menu_labels[0]

sel_val = c_games.pills("Partidos del día", menu_labels, key=state_key)
st.markdown('</div>', unsafe_allow_html=True)

is_future_date = selected_date > TODAY_STR
is_slate_view = (sel_val == SLATE_LABEL)

if is_future_date:
    st.markdown(
        f'<div class="strip-5">'
        f'<div class="stat-tile match-tile"><div class="stat-k">Calendario</div><div class="stat-v">{selected_date}</div><div class="stat-s">Agenda +5 días</div></div>'
        f'<div class="stat-tile"><div class="stat-k">Partidos</div><div class="stat-v">{len(game_labels)}</div></div>'
        f'<div class="stat-tile"><div class="stat-k">Proyecciones</div><div class="stat-v">Bloqueadas</div></div>'
        f'<div class="stat-tile"><div class="stat-k">Corte activo</div><div class="stat-v">{TODAY_STR}</div></div>'
        f'<div class="stat-tile"><div class="stat-k">Estado</div><div class="stat-v">Solo agenda</div></div>'
        f'</div>',
        unsafe_allow_html=True,
    )
    agenda_df = pd.DataFrame([{"Fecha": selected_date, "Partido": lbl, "Proyección": "Disponible el día del juego"} for lbl in game_labels])
    st.dataframe(agenda_df, use_container_width=True, hide_index=True)
    con.close()
    st.stop()

if is_slate_view:
    day_df = con.execute(
        "SELECT * FROM player_priors_multi WHERE SUBSTR(CAST(game_date AS VARCHAR), 1, 10) = ? AND games_prev10 >= 3 AND min_prev10 IS NOT NULL",
        [selected_date],
    ).df()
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
        rings_html = []
        for mk, lbl in [("pts", "Puntos"), ("reb", "Rebotes"), ("ast", "Asistencias"), ("fg3m", "Triples"), ("tov", "Pérdidas"), ("pf", "Faltas")]:
            rpm_c = f"rpm_prev10_{mk}"
            if mk in day_df.columns and rpm_c in day_df.columns:
                esp = day_df[rpm_c] * day_df["min_prev10"]
                valid = day_df[mk].notna() & esp.notna()
                if valid.any():
                    ok_s = (day_df.loc[valid, mk] <= esp.loc[valid]) if mk in {"tov", "pf"} else ((day_df.loc[valid, mk] - esp.loc[valid]).abs() <= np.maximum(2.0, esp.loc[valid] * 0.25))
                    rings_html.append(ring_svg(float(ok_s.mean() * 100), lbl, f"{int(ok_s.sum())}/{int(valid.sum())}"))
        st.markdown(f'<div class="ring-grid">{"".join(rings_html)}</div>', unsafe_allow_html=True)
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

sel_idx = game_labels.index(sel_val) if sel_val in game_labels else 0
match_label = game_labels[sel_idx]
away_abbr, home_abbr = (game_pairs[sel_idx][0], game_pairs[sel_idx][1]) if sel_idx < len(game_pairs) else ("", "")

if not day_games.empty:
    gid = str(day_games.loc[sel_idx, "game_id"])
    df_g = con.execute(
        "SELECT * FROM player_priors_multi WHERE CAST(game_id AS VARCHAR) = ? AND games_prev10 >= 3 AND min_prev10 IS NOT NULL",
        [gid],
    ).df()
else:
    abbr_to_id = {v[0]: k for k, v in NBA_TEAM_NAMES.items()}
    ids_pair = [abbr_to_id.get(a, a) for a in (away_abbr, home_abbr)]
    df_g = con.execute(
        "SELECT * FROM player_priors_multi WHERE CAST(team_id AS VARCHAR) IN (?, ?) AND games_prev10 >= 3 AND min_prev10 IS NOT NULL ORDER BY game_date DESC LIMIT 30",
        ids_pair,
    ).df()

if df_g.empty:
    st.warning("No hay jugadores para este partido.")
    con.close()
    st.stop()

df_g["team_abbr_tmp"] = df_g["team_id"].map(team_abbr)
df_g = df_g[df_g["team_abbr_tmp"].isin({away_abbr, home_abbr})].sort_values(
    ["team_abbr_tmp", "game_date", "min_prev10"], ascending=[True, False, False]
)
df_g = df_g.drop_duplicates(subset=["team_abbr_tmp", "player_id"], keep="first").reset_index(drop=True)
raw_col = "player_name_resolved" if "player_name_resolved" in df_g.columns else ("player_name" if "player_name" in df_g.columns else None)
raw_vals = df_g[raw_col].tolist() if raw_col else [""] * len(df_g)
df_g["display_name"] = [resolve_name(p, n, cat) for p, n in zip(df_g["player_id"], raw_vals)]

equipos = sorted(df_g["team_id"].unique().tolist(), key=team_abbr)
store = simulate_game(df_g, n_sim=n_sim)

tot_pts_sim = store["pts"].sum(axis=0)
tot_min, tot_exp, tot_max = np.percentile(tot_pts_sim, [10, 50, 90])

st.markdown(
    f'<div class="strip-5">'
    f'<div class="stat-tile match-tile"><div class="stat-k">Partido</div><div class="stat-v">{match_label}</div><div class="stat-s">{selected_date}</div></div>'
    f'<div class="stat-tile"><div class="stat-k">Puntos Esperados</div><div class="stat-v">{int(round(tot_exp))}</div></div>'
    f'<div class="stat-tile"><div class="stat-k">Rango Min–Max</div><div class="stat-v">{int(round(tot_min))}–{int(round(tot_max))}</div></div>'
    f'<div class="stat-tile"><div class="stat-k">Local</div><div class="stat-v">{home_abbr}</div></div>'
    f'<div class="stat-tile"><div class="stat-k">Visitante</div><div class="stat-v">{away_abbr}</div></div>'
    f'</div>',
    unsafe_allow_html=True,
)

matrix_rows, met_lookup = [], {}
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

    pts_real = r_int(row["pts"]) if "pts" in df_g.columns else None
    reb_real = r_int(row["reb"]) if "reb" in df_g.columns else None
    ast_real = r_int(row["ast"]) if "ast" in df_g.columns else None
    fg3_real = r_int(row["fg3m"]) if "fg3m" in df_g.columns else None
    fg3a_real = r_int(row["fg3a"]) if "fg3a" in df_g.columns else None
    fga_real = r_int(row["fga"]) if "fga" in df_g.columns else None
    fta_real = r_int(row["fta"]) if "fta" in df_g.columns else None
    tov_real = r_int(row["tov"]) if "tov" in df_g.columns else None
    pf_real = r_int(row["pf"]) if "pf" in df_g.columns else None

    met_lookup[idx] = {
        "pts": strict_met(pts_real, p_min, p_max, p_exp, "pts"),
        "reb": strict_met(reb_real, r_min, r_max, r_exp, "reb"),
        "ast": strict_met(ast_real, a_min, a_max, a_exp, "ast"),
        "fg3m": strict_met(fg3_real, fg3_exp, fg3_exp, fg3_exp, "fg3m"),
        "fg3a": strict_met(fg3a_real, fg3a_exp, fg3a_exp, fg3a_exp, "fg3a"),
        "fga": strict_met(fga_real, fga_exp, fga_exp, fga_exp, "fga"),
        "fta": strict_met(fta_real, fta_exp, fta_exp, fta_exp, "fta"),
        "tov": strict_met(tov_real, 0, tov_exp, tov_exp, "tov"),
        "pf": strict_met(pf_real, 0, pf_exp, pf_exp, "pf"),
    }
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
    col_map = {
        "Pts · Esperado": "pts", "Pts · Real": "pts", "Reb · Esperado": "reb", "Reb · Real": "reb",
        "Ast · Esperado": "ast", "Ast · Real": "ast", "Triples": "fg3m", "Intentos 3P": "fg3a",
        "Intentos Campo": "fga", "Intentos Libres": "fta", "Pérdidas": "tov", "Faltas": "pf",
    }

    def style_green_strict(row):
        styles = [""] * len(row)
        flags = met_lookup.get(row.name, {})
        for col_name, m_key in col_map.items():
            if col_name in row.index and flags.get(m_key, False):
                styles[row.index.get_loc(col_name)] = green_css(True)
        return styles

    styled_matrix = view_m.style.apply(style_green_strict, axis=1).format(
        {c: "{:.0f}" for c in view_m.columns if c not in {"Equipo", "Jugador"}}, na_rep="—"
    )
    st.dataframe(
        styled_matrix, use_container_width=True, hide_index=True, height=540,
        column_config={
            "Equipo": st.column_config.TextColumn("Equipo", pinned=True),
            "Jugador": st.column_config.TextColumn("Jugador", pinned=True, width="medium"),
        },
    )

with tab_top5:
    c_home, c_away = st.columns(2, gap="medium")
    for col_ui, title, abbr in [(c_home, f"Local · {home_abbr}", home_abbr), (c_away, f"Visitante · {away_abbr}", away_abbr)]:
        with col_ui:
            st.markdown(f"#### {title}")
            for p in top5_team_picks(df_g, store, abbr):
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
                real_sum = df_g.loc[idxs, m].dropna().sum() if m in df_g.columns else np.nan
                flags_t[lbl] = (not pd.isna(real_sum)) and (min_t <= real_sum <= max_t)
        team_met[r["Equipo"]] = flags_t
        rows_t.append(r)
    df_teams = pd.DataFrame(rows_t)
    st.dataframe(
        df_teams.style.apply(lambda row: [green_css(team_met.get(row["Equipo"], {}).get(c, False)) for c in row.index], axis=1),
        use_container_width=True, hide_index=True,
    )

with tab_sem:
    sem_rows, rings = [], []
    for mk, lbl, exp_c, min_c, max_c, real_c in [
        ("pts", "Puntos", "Pts · Esperado", "Pts · Min", "Pts · Max", "Pts · Real"),
        ("reb", "Rebotes", "Reb · Esperado", "Reb · Min", "Reb · Max", "Reb · Real"),
        ("ast", "Asistencias", "Ast · Esperado", "Ast · Min", "Ast · Max", "Ast · Real"),
    ]:
        ok_cnt, tot_cnt = 0, 0
        for idx in df_g.index:
            r_item = df_matrix.loc[idx]
            real_v = r_item[real_c]
            ok = bool(met_lookup.get(idx, {}).get(mk, False))
            if real_v is not None and not pd.isna(real_v):
                tot_cnt += 1
                if ok:
                    ok_cnt += 1
            sem_rows.append({"Equipo": r_item["Equipo"], "Jugador": r_item["Jugador"], "Criterio": lbl, "Esperado": r_item[exp_c], "Min": r_item[min_c], "Max": r_item[max_c], "Real": real_v, "Cumplió": "VERDE" if ok else "—"})
        rings.append(ring_svg((ok_cnt / tot_cnt * 100.0) if tot_cnt else 0.0, lbl, f"{ok_cnt}/{tot_cnt} evaluados"))
    st.markdown(f'<div class="ring-grid">{"".join(rings)}</div>', unsafe_allow_html=True)
    df_sem = pd.DataFrame(sem_rows)
    st.dataframe(
        df_sem.style.map(lambda v: green_css(v == "VERDE"), subset=["Cumplió"]).format({"Esperado": "{:.0f}", "Min": "{:.0f}", "Max": "{:.0f}", "Real": "{:.0f}"}, na_rep="—"),
        use_container_width=True, hide_index=True,
        column_config={"Equipo": st.column_config.TextColumn("Equipo", pinned=True), "Jugador": st.column_config.TextColumn("Jugador", pinned=True)},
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
        resumen_real = f"Real: <b>{int(pts_real_valid.sum())}</b> ({int(pts_real_valid.sum()) - pts_exp_sum:+d} vs esperado)." if not pts_real_valid.empty else "Sin cierre real registrado."
        st.markdown(
            f'<div class="conc-box"><b>{team_full(eq)} ({abbr})</b> · Esperado: <b>{pts_exp_sum} pts</b> · {resumen_real}<br>'
            f'<span style="color:#94a3b8;">Referente: <b>{leader["Jugador"]}</b> ({int(leader["Pts · Esperado"])} pts esperados).</span></div>',
            unsafe_allow_html=True,
        )

con.close()
