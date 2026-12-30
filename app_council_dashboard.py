import os
from io import StringIO
import requests
import duckdb
import numpy as np
import pandas as pd
import streamlit as st

st.set_page_config(
    page_title="NBA Lab · Proyecciones",
    page_icon="🏀",
    layout="wide",
    initial_sidebar_state="collapsed",
)

OWNER = "kas270420"
REPO = "nba-analytics-lab"
BRANCH = "main"
DB_PATH = "nba_lab.duckdb"
TODAY_STR = "2026-12-30"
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

COUNCIL_FILES = [
    "council/COUNCIL_CHARTER.md",
    "council/COUNCIL_INSTRUCTIONS.md",
    "council/PRE_RUN_CHECKLIST.md",
    "council/NBA_X_REPORTERS.md",
]

# Sistema de diseño unificado (responsivo, accesible WCAG AA, consistente)
st.markdown("""
<style>
  @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

  :root {
    --bg: #f1f5f9;
    --surface: #ffffff;
    --surface-alt: #f8fafc;
    --border: #cbd5e1;
    --text: #0f172a;
    --muted: #475569;
    --accent: #1d4ed8;
    --accent-dark: #0b1f3a;
    --success-bg: #dcfce7;
    --success-text: #14532d;
    --success-bar: #15803d;
    --danger-bg: #fee2e2;
    --danger-text: #7f1d1d;
    --radius: 14px;
    --shadow: 0 1px 3px rgba(15, 23, 42, 0.08);
  }

  html, body, [class*="css"] {
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
    color: var(--text);
  }
  .stApp { background: var(--bg); }
  .block-container {
    padding: 1rem 1.5rem 2.5rem 1.5rem;
    max-width: 100%;
  }

  /* Foco accesible para navegación por teclado */
  button:focus-visible, select:focus-visible, [role="tab"]:focus-visible {
    outline: 3px solid var(--accent) !important;
    outline-offset: 2px !important;
  }

  .app-header {
    background: linear-gradient(135deg, var(--accent-dark) 0%, var(--accent) 100%);
    color: #ffffff;
    padding: 16px 20px;
    border-radius: var(--radius);
    display: flex;
    flex-wrap: wrap;
    gap: 10px;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 12px;
    box-shadow: var(--shadow);
  }
  .app-header h1 {
    font-size: 1.2rem;
    font-weight: 800;
    margin: 0;
    letter-spacing: -0.01em;
  }
  .app-header p {
    font-size: 0.85rem;
    margin: 2px 0 0 0;
    color: #dbeafe;
  }
  .status-badge {
    padding: 6px 14px;
    border-radius: 999px;
    font-size: 0.78rem;
    font-weight: 700;
    letter-spacing: 0.03em;
  }
  .status-ok { background: var(--success-bg); color: var(--success-text); }
  .status-hold { background: var(--danger-bg); color: var(--danger-text); }

  .card {
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: var(--radius);
    padding: 14px 18px;
    margin-bottom: 12px;
    box-shadow: var(--shadow);
  }

  .hero-title {
    font-size: 1.45rem;
    font-weight: 800;
    margin: 0;
    color: var(--text);
  }
  .hero-sub {
    font-size: 0.88rem;
    color: var(--muted);
    margin-top: 3px;
  }

  .kpi-grid {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 10px;
    margin-bottom: 12px;
  }
  .kpi-card {
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: var(--radius);
    padding: 12px 15px;
    box-shadow: var(--shadow);
  }
  .kpi-label {
    font-size: 0.72rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    color: var(--muted);
  }
  .kpi-value {
    font-size: 1.45rem;
    font-weight: 800;
    color: var(--text);
    font-variant-numeric: tabular-nums;
    margin-top: 2px;
  }

  .pick-card {
    background: var(--surface);
    border: 1px solid var(--border);
    border-left: 5px solid var(--success-bar);
    border-radius: 12px;
    padding: 12px 15px;
    margin-bottom: 10px;
    box-shadow: var(--shadow);
  }
  .pick-row {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 8px;
    font-size: 0.95rem;
    font-weight: 700;
    color: var(--text);
  }
  .pick-pct {
    background: var(--success-bg);
    color: var(--success-text);
    padding: 2px 9px;
    border-radius: 999px;
    font-size: 0.82rem;
    font-weight: 800;
    font-variant-numeric: tabular-nums;
  }
  .pick-meta {
    font-size: 0.82rem;
    color: var(--muted);
    margin-top: 4px;
  }

  .ring-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
    gap: 12px;
    margin-bottom: 16px;
  }
  .ring-card {
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: var(--radius);
    padding: 14px;
    text-align: center;
    box-shadow: var(--shadow);
  }
  .ring-title { font-size: 0.9rem; font-weight: 700; color: var(--text); margin-top: 6px; }
  .ring-sub { font-size: 0.78rem; color: var(--muted); margin-top: 2px; }

  .note-card {
    background: var(--surface);
    border: 1px solid var(--border);
    border-left: 5px solid var(--accent);
    border-radius: 12px;
    padding: 14px 16px;
    margin-bottom: 10px;
    font-size: 0.92rem;
    line-height: 1.5;
    box-shadow: var(--shadow);
  }

  /* Consistencia en pestañas */
  div[data-baseweb="tab-list"] {
    gap: 6px;
    border-bottom: 1px solid var(--border);
  }
  button[data-baseweb="tab"] {
    font-weight: 600;
    font-size: 0.9rem;
    color: var(--muted);
    padding: 8px 14px;
  }
  button[data-baseweb="tab"][aria-selected="true"] {
    color: var(--accent);
    font-weight: 700;
  }

  div[data-testid="stDataFrame"] {
    font-variant-numeric: tabular-nums;
  }

  /* Adaptación móvil y tableta */
  @media (max-width: 1024px) {
    .kpi-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    .block-container { padding: 0.75rem 1rem 2rem 1rem; }
  }
  @media (max-width: 640px) {
    .kpi-grid { grid-template-columns: 1fr 1fr; gap: 8px; }
    .hero-title { font-size: 1.2rem; }
    .kpi-value { font-size: 1.2rem; }
    .app-header { padding: 12px 14px; }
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
    if not names:
        try:
            from nba_api.stats.static import players as nba_players
            for p in nba_players.get_players():
                names[str(p["id"])] = p["full_name"]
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
        if team_abbr(row["team_id"]) != target_abbr:
            continue
        if float(row["min_prev10"]) < 18:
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
            picks.append({
                "jugador": player,
                "linea": f"{line}+ {lbl}",
                "esperado": int(round(med)),
                "prob": prob,
            })
    return sorted(picks, key=lambda x: x["prob"], reverse=True)[:5]


def strict_met(actual, mn, mx, exp_val, market_key):
    if actual is None or pd.isna(actual):
        return False
    a = float(actual)
    if market_key in {"tov", "pf"}:
        return a <= float(exp_val)
    return float(mn) <= a <= float(mx)


def green_css(flag):
    return "background-color: #dcfce7; color: #14532d; font-weight: 700;" if flag else ""


def ring_svg(pct, label, detail):
    pct = max(0, min(100, int(round(pct))))
    r = 30
    circ = 2 * np.pi * r
    dash = circ * (pct / 100.0)
    color = "#15803d" if pct >= 65 else ("#1d4ed8" if pct >= 45 else "#475569")
    return (
        f'<div class="ring-card" role="img" aria-label="{label}: {pct} por ciento de acierto, {detail}">'
        f'<svg width="76" height="76" viewBox="0 0 76 76" aria-hidden="true">'
        f'<circle cx="38" cy="38" r="{r}" fill="none" stroke="#e2e8f0" stroke-width="7"/>'
        f'<circle cx="38" cy="38" r="{r}" fill="none" stroke="{color}" stroke-width="7" '
        f'stroke-dasharray="{dash:.1f} {circ:.1f}" stroke-linecap="round" transform="rotate(-90 38 38)"/>'
        f'<text x="38" y="43" text-anchor="middle" font-size="14" font-weight="800" fill="#0f172a">{pct}%</text>'
        f'</svg>'
        f'<div class="ring-title">{label}</div>'
        f'<div class="ring-sub">{detail}</div>'
        f'</div>'
    )


# Cabecera principal
gate_status, missing_md = check_council_gate()
with st.sidebar:
    injury_ok = st.checkbox("Cruce oficial + reportes confirmado", value=True)
if gate_status == "OK" and not injury_ok:
    gate_status = "HOLD"

badge_cls = "status-ok" if gate_status == "OK" else "status-hold"
st.markdown(
    f'<header class="app-header" role="banner">'
    f'<div><h1>NBA Lab · Panel de Proyecciones</h1>'
    f'<p>Vista adaptable · Contraste accesible · Auditoría sin decimales</p></div>'
    f'<span class="status-badge {badge_cls}" role="status">ESTADO: {gate_status}</span>'
    f'</header>',
    unsafe_allow_html=True,
)
if gate_status != "OK" or not os.path.exists(DB_PATH):
    st.error("Falta validación de estado o el archivo `nba_lab.duckdb`.")
    st.stop()

con = duckdb.connect(DB_PATH, read_only=True)
tables_now = set(con.execute("SHOW TABLES").df()["name"].tolist())
if "player_priors_multi" not in tables_now:
    st.error(f"Falta `player_priors_multi`. Tablas encontradas: {sorted(tables_now)}")
    st.stop()

cat = load_name_catalog(con, tables_now)

db_dates = con.execute(
    "SELECT DISTINCT SUBSTR(CAST(game_date AS VARCHAR), 1, 10) AS d FROM player_priors_multi ORDER BY d DESC"
).df()["d"].tolist()

games_all = con.execute("""
    SELECT game_id, SUBSTR(CAST(game_date AS VARCHAR), 1, 10) AS game_date, LIST(DISTINCT team_id) AS teams
    FROM player_priors_multi
    WHERE games_prev10 >= 3
    GROUP BY game_id, game_date
    ORDER BY game_date DESC, game_id DESC
    LIMIT 180
""").df()

# Barra de navegación unificada
st.markdown('<div class="menu-bar card">', unsafe_allow_html=True)
c_date, c_sim, c_games = st.columns([1.3, 1.3, 4.9], gap="medium")
selected_date = c_date.selectbox("Fecha", db_dates, index=0 if db_dates else 0)
n_sim = c_sim.select_slider("Simulaciones", options=[1000, 3000, 5000], value=5000)

day_games = games_all[games_all["game_date"] == selected_date].reset_index(drop=True)
labels = [f"{' @ '.join(team_abbr(t) for t in r['teams'])}" for _, r in day_games.iterrows()]
labels.append(SLATE_LABEL)
sel_val = c_games.pills("Partidos del día", labels, default=labels[0])
st.markdown('</div>', unsafe_allow_html=True)

is_slate_view = (sel_val == SLATE_LABEL)

# Vista exclusiva: Resumen de la jornada
if is_slate_view:
    day_df = con.execute(
        "SELECT * FROM player_priors_multi WHERE SUBSTR(CAST(game_date AS VARCHAR), 1, 10) = ? AND games_prev10 >= 3 AND min_prev10 IS NOT NULL",
        [selected_date],
    ).df()
    st.markdown(
        f'<section class="card" aria-label="Resumen de la jornada">'
        f'<h2 class="hero-title">{SLATE_LABEL}</h2>'
        f'<div class="hero-sub">{selected_date} · Acumulado de todos los partidos registrados</div>'
        f'</section>',
        unsafe_allow_html=True,
    )
    if day_df.empty:
        st.info("No hay registros disponibles para esta fecha.")
        st.stop()

    day_df["eq"] = day_df["team_id"].map(team_abbr)
    rings_html = []
    for mk, lbl in [("pts", "Puntos"), ("reb", "Rebotes"), ("ast", "Asistencias"), ("fg3m", "Triples"), ("tov", "Pérdidas"), ("pf", "Faltas")]:
        rpm_c = f"rpm_prev10_{mk}"
        if mk in day_df.columns and rpm_c in day_df.columns:
            esp = day_df[rpm_c] * day_df["min_prev10"]
            valid = day_df[mk].notna() & esp.notna()
            if valid.any():
                if mk in {"tov", "pf"}:
                    ok_s = day_df.loc[valid, mk] <= esp.loc[valid]
                else:
                    ok_s = (day_df.loc[valid, mk] - esp.loc[valid]).abs() <= np.maximum(2.0, esp.loc[valid] * 0.25)
                rings_html.append(ring_svg(float(ok_s.mean() * 100), lbl, f"{int(ok_s.sum())}/{int(valid.sum())} jugadores"))
    st.markdown(f'<div class="ring-grid">{"".join(rings_html)}</div>', unsafe_allow_html=True)

    team_sum = day_df.groupby("eq", as_index=False).agg(
        Jugadores=("player_id", "nunique"),
        Minutos=("min_prev10", lambda s: int(round(s.sum()))),
        Puntos=("pts", lambda s: int(round(s.fillna(0).sum()))),
        Rebotes=("reb", lambda s: int(round(s.fillna(0).sum()))),
        Asistencias=("ast", lambda s: int(round(s.fillna(0).sum()))),
    ).sort_values("Puntos", ascending=False)
    st.dataframe(team_sum, use_container_width=True, hide_index=True)
    st.stop()

# Vista de partido individual
sel_idx = labels.index(sel_val) if sel_val in labels else 0
gid_list = [str(day_games.loc[sel_idx, "game_id"])]
eq_list = [team_abbr(t) for t in day_games.loc[sel_idx, "teams"]]
away_abbr = eq_list[0] if eq_list else ""
home_abbr = eq_list[1] if len(eq_list) > 1 else away_abbr
allowed_teams = set(eq_list)
header_title = labels[sel_idx]
header_meta = f"{selected_date} · Registro del partido"

placeholders = ", ".join(["?"] * len(gid_list))
df_g = con.execute(
    f"SELECT * FROM player_priors_multi WHERE CAST(game_id AS VARCHAR) IN ({placeholders}) AND games_prev10 >= 3 AND min_prev10 IS NOT NULL",
    gid_list,
).df()
if df_g.empty:
    st.warning("No hay jugadores para esta selección.")
    st.stop()

df_g["team_abbr_tmp"] = df_g["team_id"].map(team_abbr)
df_g = df_g[df_g["team_abbr_tmp"].isin(allowed_teams)].sort_values(
    ["team_abbr_tmp", "game_date", "min_prev10"], ascending=[True, False, False]
)
df_g = df_g.drop_duplicates(subset=["team_abbr_tmp", "player_id"], keep="first").reset_index(drop=True)
raw_col = "player_name_resolved" if "player_name_resolved" in df_g.columns else ("player_name" if "player_name" in df_g.columns else None)
raw_vals = df_g[raw_col].tolist() if raw_col else [""] * len(df_g)
df_g["display_name"] = [resolve_name(p, n, cat) for p, n in zip(df_g["player_id"], raw_vals)]

sin_nombre = int(df_g["display_name"].str.startswith("ID ").sum())
if sin_nombre > 0:
    st.warning(f"Hay {sin_nombre} jugador(es) sin nombre en `audits/player_names.csv`. Ejecuta el Paso 1 en Colab y súbelo al repositorio.")

equipos = sorted(df_g["team_id"].unique().tolist(), key=team_abbr)
store = simulate_game(df_g, n_sim=n_sim)

tot_pts_sim = store["pts"].sum(axis=0)
tot_min, tot_exp, tot_max = np.percentile(tot_pts_sim, [10, 50, 90])

st.markdown(
    f'<section class="card" aria-label="Encabezado del partido">'
    f'<h2 class="hero-title">{header_title}</h2>'
    f'<div class="hero-sub">{header_meta}</div>'
    f'</section>',
    unsafe_allow_html=True,
)
st.markdown(
    f'<div class="kpi-grid" role="region" aria-label="Indicadores clave del partido">'
    f'<div class="kpi-card"><div class="kpi-label">Puntos Esperados</div><div class="kpi-value">{int(round(tot_exp))}</div></div>'
    f'<div class="kpi-card"><div class="kpi-label">Rango Min–Max</div><div class="kpi-value">{int(round(tot_min))}–{int(round(tot_max))}</div></div>'
    f'<div class="kpi-card"><div class="kpi-label">Local</div><div class="kpi-value">{home_abbr}</div></div>'
    f'<div class="kpi-card"><div class="kpi-label">Visitante</div><div class="kpi-value">{away_abbr}</div></div>'
    f'</div>',
    unsafe_allow_html=True,
)

# Construcción de matriz unificada sin decimales
matrix_rows = []
met_lookup = {}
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

    flags = {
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
    met_lookup[idx] = flags

    matrix_rows.append({
        "Equipo": row["team_abbr_tmp"],
        "Jugador": row["display_name"],
        "Minutos": int(round(float(row["min_prev10"]))),
        "Pts · Esperado": int(round(p_exp)),
        "Pts · Min": int(round(p_min)),
        "Pts · Max": int(round(p_max)),
        "Pts · Real": pts_real,
        "Reb · Esperado": int(round(r_exp)),
        "Reb · Min": int(round(r_min)),
        "Reb · Max": int(round(r_max)),
        "Reb · Real": reb_real,
        "Ast · Esperado": int(round(a_exp)),
        "Ast · Min": int(round(a_min)),
        "Ast · Max": int(round(a_max)),
        "Ast · Real": ast_real,
        "Triples": fg3_exp,
        "Intentos 3P": fg3a_exp,
        "Intentos Campo": fga_exp,
        "Intentos Libres": fta_exp,
        "Pérdidas": tov_exp,
        "Faltas": pf_exp,
    })

df_matrix = pd.DataFrame(matrix_rows)

tab_future, tab_top5, tab_teams, tab_sem, tab_conc = st.tabs([
    "Future Box Score",
    "Top 5",
    "Equipos & Rival",
    "Semáforo",
    "Conclusiones",
])

with tab_future:
    eq_vis = [team_abbr(e) for e in equipos]
    eq_filter = st.pills("Filtrar por equipo", options=eq_vis, default=eq_vis, selection_mode="multi")
    view_m = df_matrix[df_matrix["Equipo"].isin(eq_filter)] if eq_filter else df_matrix

    col_map = {
        "Pts · Esperado": "pts", "Pts · Real": "pts",
        "Reb · Esperado": "reb", "Reb · Real": "reb",
        "Ast · Esperado": "ast", "Ast · Real": "ast",
        "Triples": "fg3m", "Intentos 3P": "fg3a", "Intentos Campo": "fga",
        "Intentos Libres": "fta", "Pérdidas": "tov", "Faltas": "pf",
    }

    def style_green_strict(row):
        styles = [""] * len(row)
        flags = met_lookup.get(row.name, {})
        for col_name, m_key in col_map.items():
            if col_name in row.index and flags.get(m_key, False):
                styles[row.index.get_loc(col_name)] = green_css(True)
        return styles

    styled_matrix = view_m.style.apply(style_green_strict, axis=1).format(
        {c: "{:.0f}" for c in view_m.columns if c not in {"Equipo", "Jugador"}},
        na_rep="—",
    )
    st.dataframe(
        styled_matrix,
        use_container_width=True,
        hide_index=True,
        height=540,
        column_config={
            "Equipo": st.column_config.TextColumn("Equipo", pinned=True),
            "Jugador": st.column_config.TextColumn("Jugador", pinned=True, width="medium"),
        },
    )

with tab_top5:
    c_home, c_away = st.columns(2, gap="medium")
    with c_home:
        st.markdown(f"#### Local · {home_abbr}")
        for p in top5_team_picks(df_g, store, home_abbr):
            st.markdown(
                f'<div class="pick-card">'
                f'<div class="pick-row"><span>{p["jugador"]} · {p["linea"]}</span>'
                f'<span class="pick-pct">{p["prob"]}%</span></div>'
                f'<div class="pick-meta">Proyección esperada: {p["esperado"]}</div>'
                f'</div>',
                unsafe_allow_html=True,
            )
    with c_away:
        st.markdown(f"#### Visitante · {away_abbr}")
        for p in top5_team_picks(df_g, store, away_abbr):
            st.markdown(
                f'<div class="pick-card">'
                f'<div class="pick-row"><span>{p["jugador"]} · {p["linea"]}</span>'
                f'<span class="pick-pct">{p["prob"]}%</span></div>'
                f'<div class="pick-meta">Proyección esperada: {p["esperado"]}</div>'
                f'</div>',
                unsafe_allow_html=True,
            )

with tab_teams:
    rows_t = []
    team_met = {}
    for eq in equipos:
        mask = (df_g["team_id"] == eq).to_numpy()
        abbr = team_abbr(eq)
        idxs = df_g.index[mask].tolist()
        r = {"Equipo": f"{team_full(eq)} ({abbr})"}
        flags_t = {}
        for m, lbl in [
            ("pts", "Puntos"), ("reb", "Rebotes"), ("ast", "Asistencias"),
            ("fg3m", "Triples"), ("fga", "Intentos Campo"), ("fta", "Intentos Libres"),
            ("tov", "Pérdidas"), ("pf", "Faltas"),
        ]:
            if m in store:
                tot = store[m][mask].sum(axis=0)
                exp_t = int(round(float(np.median(tot))))
                min_t = int(round(float(np.percentile(tot, 10))))
                max_t = int(round(float(np.percentile(tot, 90))))
                r[lbl] = f"{exp_t} ({min_t}–{max_t})"
                real_sum = df_g.loc[idxs, m].dropna().sum() if m in df_g.columns else np.nan
                flags_t[lbl] = (not pd.isna(real_sum)) and (min_t <= real_sum <= max_t)
        team_met[r["Equipo"]] = flags_t
        rows_t.append(r)

    df_teams = pd.DataFrame(rows_t)
    def style_teams(row):
        styles = [""] * len(row)
        fmap = team_met.get(row["Equipo"], {})
        for col, ok in fmap.items():
            if ok and col in row.index:
                styles[row.index.get_loc(col)] = green_css(True)
        return styles

    st.dataframe(df_teams.style.apply(style_teams, axis=1), use_container_width=True, hide_index=True)

with tab_sem:
    sem_rows = []
    rings = []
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
            sem_rows.append({
                "Equipo": r_item["Equipo"],
                "Jugador": r_item["Jugador"],
                "Criterio": lbl,
                "Esperado": r_item[exp_c],
                "Min": r_item[min_c],
                "Max": r_item[max_c],
                "Real": real_v,
                "Cumplió": "VERDE" if ok else "—",
            })
        pct = (ok_cnt / tot_cnt * 100.0) if tot_cnt else 0.0
        rings.append(ring_svg(pct, lbl, f"{ok_cnt}/{tot_cnt} evaluados"))

    st.markdown(f'<div class="ring-grid">{"".join(rings)}</div>', unsafe_allow_html=True)
    df_sem = pd.DataFrame(sem_rows)
    styled_sem = df_sem.style.map(lambda v: green_css(v == "VERDE"), subset=["Cumplió"]).format(
        {"Esperado": "{:.0f}", "Min": "{:.0f}", "Max": "{:.0f}", "Real": "{:.0f}"}, na_rep="—"
    )
    st.dataframe(
        styled_sem,
        use_container_width=True,
        hide_index=True,
        column_config={
            "Equipo": st.column_config.TextColumn("Equipo", pinned=True),
            "Jugador": st.column_config.TextColumn("Jugador", pinned=True),
        },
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
        if not pts_real_valid.empty:
            pts_real_sum = int(pts_real_valid.sum())
            delta = pts_real_sum - pts_exp_sum
            resumen_real = f"Real acumulado: <b>{pts_real_sum}</b> ({delta:+d} vs esperado)."
        else:
            resumen_real = "Sin box score real registrado aún."
        st.markdown(
            f'<div class="note-card"><b>{team_full(eq)} ({abbr})</b> · Esperado: <b>{pts_exp_sum} pts</b> · {resumen_real}<br>'
            f'Referente ofensivo: <b>{leader["Jugador"]}</b> ({int(leader["Pts · Esperado"])} pts esperados).</div>',
            unsafe_allow_html=True,
        )
