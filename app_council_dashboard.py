import os
import requests
import duckdb
import numpy as np
import pandas as pd
import streamlit as st

st.set_page_config(
    page_title="NBA m1ndy Lab · Broadcast",
    page_icon="",
    layout="wide",
    initial_sidebar_state="collapsed",
)

OWNER = "kas270420"
REPO = "nba-analytics-lab"
BRANCH = "main"
DB_PATH = "nba_lab.duckdb"
TODAY_STR = "2026-12-29"
MARKETS = ["pts", "reb", "ast", "pf", "tov", "fg3m", "fta", "fga", "fg3a"]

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

TODAY_SCHEDULE_CST = [
    ("6:00 PM", "CHI", "ATL", "State Farm Arena"),
    ("6:00 PM", "LAC", "IND", "Bankers Life Fieldhouse"),
    ("6:00 PM", "ORL", "CHA", "Spectrum Center"),
    ("7:00 PM", "SAS", "MEM", "FedExForum"),
    ("7:00 PM", "MIL", "OKC", "Paycom Center"),
    ("7:00 PM", "MIA", "DAL", "American Airlines Center"),
    ("9:00 PM", "PHI", "SAC", "Golden 1 Center"),
    ("9:00 PM", "BKN", "POR", "Moda Center"),
    ("9:30 PM", "HOU", "LAL", "Crypto.com Arena"),
]

COUNCIL_FILES = [
    "council/COUNCIL_CHARTER.md",
    "council/COUNCIL_INSTRUCTIONS.md",
    "council/PRE_RUN_CHECKLIST.md",
    "council/NBA_X_REPORTERS.md",
]

st.markdown("""
<style>
  @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
  html, body, [class*="css"] { font-family: 'Inter', sans-serif; }
  .stApp { background: #f4f6fa; }
  .block-container { padding-top: 0.9rem; padding-bottom: 2rem; max-width: 100%; padding-left: 1.5rem; padding-right: 1.5rem; }
  .pro-header {
    background: linear-gradient(135deg, #0b1f3a 0%, #1d4ed8 100%);
    color: #fff; padding: 14px 20px; border-radius: 14px;
    display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px;
  }
  .gate-pill { padding: 5px 13px; border-radius: 999px; font-size: 0.76rem; font-weight: 700; }
  .gate-ok { background: #dcfce7; color: #14532d; }
  .gate-hold { background: #fee2e2; color: #7f1d1d; }
  .menu-bar, .hero-strip, .kpi-box, .mind-card, .cmp-box { background: #fff; border: 1px solid #e2e8f0; border-radius: 14px; }
  .menu-bar { padding: 10px 14px; margin-bottom: 12px; }
  .hero-strip { padding: 14px 18px; margin-bottom: 12px; }
  .kpi-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 10px; margin-bottom: 12px; }
  .kpi-box { padding: 11px 14px; }
  .kpi-lbl { font-size: 0.7rem; text-transform: uppercase; color: #64748b; font-weight: 700; }
  .kpi-val { font-size: 1.35rem; font-weight: 800; color: #0f172a; font-variant-numeric: tabular-nums; }
  .prob-card { background: #fff; border: 1px solid #e2e8f0; border-left: 4px solid #16a34a; border-radius: 12px; padding: 12px 14px; margin-bottom: 10px; }
  .prob-top { display: flex; justify-content: space-between; font-weight: 700; color: #0f172a; }
  .prob-bar-bg { width: 100%; height: 6px; background: #e2e8f0; border-radius: 999px; overflow: hidden; margin-top: 8px; }
  .prob-bar-fill { height: 100%; background: #16a34a; }
  .mind-card { padding: 14px 16px; margin-bottom: 10px; border-left: 4px solid #16a34a; }
  .cmp-box { padding: 14px 16px; margin-bottom: 10px; }
  .cmp-head { display: flex; justify-content: space-between; font-weight: 700; margin-bottom: 6px; color: #0f172a; }
  .cmp-track { display: flex; height: 10px; border-radius: 999px; overflow: hidden; background: #e2e8f0; }
  .cmp-left { background: #16a34a; }
  .cmp-right { background: #2563eb; }
  div[data-testid="stDataFrame"] { font-variant-numeric: tabular-nums; }
</style>
""", unsafe_allow_html=True)


def team_abbr(tid):
    s = str(tid).strip()
    return NBA_TEAM_NAMES[s][0] if s in NBA_TEAM_NAMES else s.upper()


def team_full(tid):
    s = str(tid).strip()
    return NBA_TEAM_NAMES[s][1] if s in NBA_TEAM_NAMES else s


def load_player_name_catalog(con, tables_now):
    catalog = {}
    if os.path.exists("audits/player_names.csv"):
        df_c = pd.read_csv("audits/player_names.csv")
        for _, r in df_c.iterrows():
            pid = str(r.get("player_id", "")).strip()
            nm = str(r.get("player_name", "")).strip()
            if pid and nm:
                catalog[pid] = nm
    if "player_dim" in tables_now:
        df_d = con.execute("SELECT CAST(player_id AS VARCHAR) AS player_id, player_name FROM player_dim").df()
        for _, r in df_d.iterrows():
            pid = str(r.get("player_id", "")).strip()
            nm = str(r.get("player_name", "")).strip()
            if pid and nm:
                catalog[pid] = nm
    return catalog


def resolve_player_name(pid, raw_name, catalog):
    spid = str(pid).strip()
    if spid in catalog and catalog[spid]:
        return catalog[spid]
    sraw = str(raw_name).strip() if pd.notna(raw_name) else ""
    if sraw and not sraw.startswith("Jugador "):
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


def top5_probables_by_team(df_g, store, target_team_abbr):
    pool = []
    for idx, (_, row) in enumerate(df_g.iterrows()):
        if team_abbr(row["team_id"]) != target_team_abbr:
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
            piso_line = max(1, int(np.floor(med * 0.70)))
            p_piso = float(np.mean(store[m][idx] >= piso_line))
            pool.append({
                "desc": f"{player} · {piso_line}+ {lbl}",
                "tag": f"Esperado: {int(round(med))} {lbl.lower()}",
                "prob": int(round(p_piso * 100)),
            })
    return sorted(pool, key=lambda x: x["prob"], reverse=True)[:5]


def is_met(actual, mn, mx, market_key):
    if pd.isna(actual):
        return False
    a = float(actual)
    if market_key in {"tov", "pf"}:
        return a <= float(mx) + 1.0
    return (float(mn) - 1.0) <= a <= (float(mx) + 1.0)


def green_only_css(flag):
    return "background-color: #dcfce7; color: #14532d; font-weight: 700;" if flag else ""


gate_status, missing_md = check_council_gate()
with st.sidebar:
    injury_ok = st.checkbox("Cruce oficial + X confirmado", value=True)
if gate_status == "OK" and not injury_ok:
    gate_status = "HOLD"

pill_cls = "gate-ok" if gate_status == "OK" else "gate-hold"
st.markdown(
    f'<div class="pro-header"><div><b>NBA m1ndy Lab</b> · Broadcast Edition</div>'
    f'<span class="gate-pill {pill_cls}">GATE: {gate_status}</span></div>',
    unsafe_allow_html=True,
)
if gate_status != "OK" or not os.path.exists(DB_PATH):
    st.stop()

con = duckdb.connect(DB_PATH, read_only=True)
tables_now = set(con.execute("SHOW TABLES").df()["name"].tolist())
if "player_priors_multi" not in tables_now:
    st.error(f"Falta `player_priors_multi`. Tablas: {sorted(tables_now)}")
    st.stop()

catalog = load_player_name_catalog(con, tables_now)

db_dates = con.execute(
    "SELECT DISTINCT SUBSTR(CAST(game_date AS VARCHAR), 1, 10) AS d FROM player_priors_multi ORDER BY d DESC"
).df()["d"].tolist()
games_all = con.execute("""
    SELECT game_id, SUBSTR(CAST(game_date AS VARCHAR), 1, 10) AS game_date, LIST(DISTINCT team_id) AS teams
    FROM player_priors_multi WHERE games_prev10 >= 3
    GROUP BY game_id, game_date ORDER BY game_date DESC, game_id DESC LIMIT 120
""").df()

st.markdown('<div class="menu-bar">', unsafe_allow_html=True)
m1, m2, m3 = st.columns([1.4, 1.4, 4.2], gap="medium")
selected_date = m1.selectbox("Fecha", [TODAY_STR] + [d for d in db_dates if d != TODAY_STR], index=0)
n_sim = m2.select_slider("Simulaciones MC", options=[1000, 3000, 5000], value=5000)

if selected_date == TODAY_STR:
    sched_labels = [f"{h} · {v} @ {l}" for h, v, l, _ in TODAY_SCHEDULE_CST]
    sel_sched = m3.pills("Cartelera de hoy (CST)", range(len(sched_labels)), format_func=lambda i: sched_labels[i], default=0) or 0
    hora_cst, v_abbr, l_abbr, sede = TODAY_SCHEDULE_CST[sel_sched]
    exact = games_all[games_all["teams"].apply(lambda ts: {v_abbr, l_abbr}.issubset({team_abbr(t) for t in ts}))].reset_index(drop=True)
    if not exact.empty:
        gid_list = [str(exact.loc[0, "game_id"])]
        header_meta = f"{TODAY_STR} · {hora_cst} CST · {sede} · Duelo exacto {exact.loc[0, 'game_date']}"
    else:
        vg = games_all[games_all["teams"].apply(lambda ts: v_abbr in {team_abbr(t) for t in ts})]
        lg = games_all[games_all["teams"].apply(lambda ts: l_abbr in {team_abbr(t) for t in ts})]
        gid_list = [str(g) for g in [
            vg.iloc[0]["game_id"] if not vg.empty else None,
            lg.iloc[0]["game_id"] if not lg.empty else None,
        ] if g is not None]
        header_meta = f"{TODAY_STR} · {hora_cst} CST · {sede} · Último registro de {v_abbr} y {l_abbr}"
    allowed_teams = {v_abbr, l_abbr}
    home_abbr, away_abbr = l_abbr, v_abbr
    header_title = f"{v_abbr} @ {l_abbr}"
else:
    day_games = games_all[games_all["game_date"] == selected_date].reset_index(drop=True)
    labels = [f"{' @ '.join(team_abbr(t) for t in r['teams'])}" for _, r in day_games.iterrows()]
    sel_idx = m3.pills("Partidos de la fecha", range(len(labels)), format_func=lambda i: labels[i], default=0) or 0
    gid_list = [str(day_games.loc[sel_idx, "game_id"])]
    eq_list = [team_abbr(t) for t in day_games.loc[sel_idx, "teams"]]
    away_abbr = eq_list[0] if eq_list else ""
    home_abbr = eq_list[1] if len(eq_list) > 1 else away_abbr
    allowed_teams = set(eq_list)
    header_title = labels[sel_idx]
    header_meta = f"{selected_date} · Historial DuckDB"
st.markdown('</div>', unsafe_allow_html=True)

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
df_g["display_name"] = [resolve_player_name(p, n, catalog) for p, n in zip(df_g["player_id"], raw_vals)]

equipos = sorted(df_g["team_id"].unique().tolist(), key=team_abbr)
store = simulate_game(df_g, n_sim=n_sim)

tot_pts_sim = store["pts"].sum(axis=0)
tot_min, tot_exp, tot_max = np.percentile(tot_pts_sim, [10, 50, 90])

st.markdown(
    f'<div class="hero-strip"><h2 style="margin:0;">{header_title}</h2><div style="color:#64748b;">{header_meta}</div></div>',
    unsafe_allow_html=True,
)
st.markdown(
    f'<div class="kpi-grid">'
    f'<div class="kpi-box"><div class="kpi-lbl">Total Esperado</div><div class="kpi-val">{int(round(tot_exp))}</div></div>'
    f'<div class="kpi-box"><div class="kpi-lbl">Rango Min–Max</div><div class="kpi-val">{int(round(tot_min))}–{int(round(tot_max))}</div></div>'
    f'<div class="kpi-box"><div class="kpi-lbl">Local</div><div class="kpi-val">{home_abbr}</div></div>'
    f'<div class="kpi-box"><div class="kpi-lbl">Visitante</div><div class="kpi-val">{away_abbr}</div></div>'
    f'</div>',
    unsafe_allow_html=True,
)

# Matriz m1ndy por jugador (enteros, sin decimales)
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
        "pts": is_met(pts_real, p_min, p_max, "pts"),
        "reb": is_met(reb_real, r_min, r_max, "reb"),
        "ast": is_met(ast_real, a_min, a_max, "ast"),
        "fg3m": is_met(fg3_real, max(0, fg3_exp - 1), fg3_exp + 2, "fg3m"),
        "fg3a": is_met(fg3a_real, max(0, fg3a_exp - 2), fg3a_exp + 3, "fg3a"),
        "fga": is_met(fga_real, max(0, fga_exp - 3), fga_exp + 4, "fga"),
        "fta": is_met(fta_real, max(0, fta_exp - 2), fta_exp + 3, "fta"),
        "tov": is_met(tov_real, 0, tov_exp, "tov"),
        "pf": is_met(pf_real, 0, pf_exp, "pf"),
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
        "Triples · Esperado": fg3_exp,
        "Intentos 3P": fg3a_exp,
        "Intentos Campo": fga_exp,
        "Intentos Libres": fta_exp,
        "Pérdidas": tov_exp,
        "Faltas": pf_exp,
    })

df_matrix = pd.DataFrame(matrix_rows)

tab_future, tab_probs, tab_teams, tab_audit, tab_minds, tab_instab = st.tabs([
    "Future Box Score",
    "Top 5 Probables",
    "Equipos & Rival",
    "Semáforo / Post-Mortem",
    "m1ndy",
    "Inestabilidad",
])

with tab_future:
    eq_vis = [team_abbr(e) for e in equipos]
    eq_filter = st.pills("Equipos", options=eq_vis, default=eq_vis, selection_mode="multi")
    view_m = df_matrix[df_matrix["Equipo"].isin(eq_filter)] if eq_filter else df_matrix

    col_map = {
        "Pts · Esperado": "pts", "Pts · Real": "pts",
        "Reb · Esperado": "reb", "Reb · Real": "reb",
        "Ast · Esperado": "ast", "Ast · Real": "ast",
        "Triples · Esperado": "fg3m",
        "Intentos 3P": "fg3a",
        "Intentos Campo": "fga",
        "Intentos Libres": "fta",
        "Pérdidas": "tov",
        "Faltas": "pf",
    }

    def style_green_only(row):
        styles = [""] * len(row)
        flags = met_lookup.get(row.name, {})
        for col_name, m_key in col_map.items():
            if col_name in row.index and flags.get(m_key, False):
                styles[row.index.get_loc(col_name)] = green_only_css(True)
        return styles

    styled_matrix = view_m.style.apply(style_green_only, axis=1).format(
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

with tab_probs:
    c_home, c_away = st.columns(2, gap="medium")
    with c_home:
        st.markdown(f"#### Local · {home_abbr} (Top 5 probables)")
        for ev in top5_probables_by_team(df_g, store, home_abbr):
            st.markdown(
                f'<div class="prob-card"><div class="prob-top"><span>{ev["desc"]}</span><span>{ev["prob"]}%</span></div>'
                f'<div style="font-size:0.78rem;color:#64748b;">{ev["tag"]}</div>'
                f'<div class="prob-bar-bg"><div class="prob-bar-fill" style="width:{max(2,ev["prob"])}%;"></div></div></div>',
                unsafe_allow_html=True,
            )
    with c_away:
        st.markdown(f"#### Visitante · {away_abbr} (Top 5 probables)")
        for ev in top5_probables_by_team(df_g, store, away_abbr):
            st.markdown(
                f'<div class="prob-card"><div class="prob-top"><span>{ev["desc"]}</span><span>{ev["prob"]}%</span></div>'
                f'<div style="font-size:0.78rem;color:#64748b;">{ev["tag"]}</div>'
                f'<div class="prob-bar-bg"><div class="prob-bar-fill" style="width:{max(2,ev["prob"])}%;"></div></div></div>',
                unsafe_allow_html=True,
            )

with tab_teams:
    team_totals = {}
    for eq in equipos:
        mask = (df_g["team_id"] == eq).to_numpy()
        abbr = team_abbr(eq)
        team_totals[abbr] = {
            m: int(round(float(np.median(store[m][mask].sum(axis=0)))))
            for m in ["pts", "reb", "ast", "fg3m", "fga", "fta", "tov", "pf"]
            if m in store
        }

    for lbl, m_key in [
        ("Puntos", "pts"), ("Rebotes", "reb"), ("Asistencias", "ast"),
        ("Triples", "fg3m"), ("Intentos de Campo", "fga"), ("Tiros Libres", "fta"),
        ("Pérdidas", "tov"), ("Faltas", "pf"),
    ]:
        v_left = team_totals.get(away_abbr, {}).get(m_key, 0)
        v_right = team_totals.get(home_abbr, {}).get(m_key, 0)
        total = max(1, v_left + v_right)
        pct_l = int(round(v_left / total * 100))
        pct_r = 100 - pct_l
        badge = " · VERDE" if (v_left > 0 and v_right > 0) else ""
        st.markdown(
            f'<div class="cmp-box"><div class="cmp-head"><span>{away_abbr}: {v_left}</span>'
            f'<span>{lbl}{badge}</span><span>{home_abbr}: {v_right}</span></div>'
            f'<div class="cmp-track"><div class="cmp-left" style="width:{pct_l}%;"></div>'
            f'<div class="cmp-right" style="width:{pct_r}%;"></div></div></div>',
            unsafe_allow_html=True,
        )

with tab_audit:
    audit_rows = []
    for idx, row in df_g.iterrows():
        flags = met_lookup.get(idx, {})
        for m_key, lbl, exp_c, min_c, max_c, real_c in [
            ("pts", "Puntos", "Pts · Esperado", "Pts · Min", "Pts · Max", "Pts · Real"),
            ("reb", "Rebotes", "Reb · Esperado", "Reb · Min", "Reb · Max", "Reb · Real"),
            ("ast", "Asistencias", "Ast · Esperado", "Ast · Min", "Ast · Max", "Ast · Real"),
        ]:
            r_item = df_matrix.loc[idx]
            cumplido = bool(flags.get(m_key, False))
            audit_rows.append({
                "Equipo": r_item["Equipo"],
                "Jugador": r_item["Jugador"],
                "Mercado": lbl,
                "Esperado": r_item[exp_c],
                "Min": r_item[min_c],
                "Max": r_item[max_c],
                "Real": r_item[real_c],
                "Cumplido": "VERDE" if cumplido else "PENDIENTE",
            })
    df_aud = pd.DataFrame(audit_rows)

    st.markdown("#### Precisión por criterio (m1ndy)")
    crit_stats = (
        df_aud.groupby("Mercado", as_index=False)
        .agg(Total=("Cumplido", "count"), Verdes=("Cumplido", lambda s: int((s == "VERDE").sum())))
    )
    crit_stats["Acierto %"] = (crit_stats["Verdes"] / crit_stats["Total"].clip(lower=1) * 100).round(0).astype(int)
    for _, cs in crit_stats.iterrows():
        st.progress(min(100, int(cs["Acierto %"])) / 100.0, text=f"{cs['Mercado']}: {cs['Acierto %']}% ({cs['Verdes']}/{cs['Total']})")

    styled_aud = df_aud.style.map(
        lambda v: green_only_css(v == "VERDE"),
        subset=["Cumplido"],
    ).format({"Esperado": "{:.0f}", "Min": "{:.0f}", "Max": "{:.0f}", "Real": "{:.0f}"}, na_rep="—")
    st.dataframe(
        styled_aud,
        use_container_width=True,
        hide_index=True,
        column_config={
            "Equipo": st.column_config.TextColumn("Equipo", pinned=True),
            "Jugador": st.column_config.TextColumn("Jugador", pinned=True),
        },
    )

with tab_minds:
    st.markdown("#### Diagnóstico colectivo m1ndy")
    no_cumplidos = []
    for idx, row in df_g.iterrows():
        flags = met_lookup.get(idx, {})
        for m_key, lbl, exp_c, min_c, max_c, real_c in [
            ("pts", "Puntos", "Pts · Esperado", "Pts · Min", "Pts · Max", "Pts · Real"),
            ("reb", "Rebotes", "Reb · Esperado", "Reb · Min", "Reb · Max", "Reb · Real"),
            ("ast", "Asistencias", "Ast · Esperado", "Ast · Min", "Ast · Max", "Ast · Real"),
        ]:
            r_item = df_matrix.loc[idx]
            if pd.notna(r_item[real_c]) and not flags.get(m_key, False):
                diff = int(r_item[real_c]) - int(r_item[exp_c])
                no_cumplidos.append((abs(diff), r_item["Equipo"], r_item["Jugador"], lbl, int(r_item[exp_c]), int(r_item[real_c]), diff))
    no_cumplidos.sort(reverse=True)
    if not no_cumplidos:
        st.success("Sin desviaciones pendientes de ajuste en los registros evaluados.")
    else:
        for _, eq, jug, lbl, esp, real_v, diff in no_cumplidos[:8]:
            causa = (
                "Exceso de volumen o minutos sobre el promedio de 10 juegos."
                if diff > 0
                else "Caída de rotación, faltas o ritmo por debajo de lo esperado."
            )
            st.markdown(
                f'<div class="mind-card"><b>{jug} ({eq}) · {lbl}</b> — Esperado: {esp} · Real: {real_v} ({diff:+d})<br>'
                f'<span style="color:#475569;">m1ndy: {causa}</span></div>',
                unsafe_allow_html=True,
            )

with tab_instab:
    st.markdown("#### Jugadores con mayor dispersión (Amplitud Max–Min)")
    inst_rows = []
    for idx, row in df_g.iterrows():
        p_min, _, p_max = np.percentile(store["pts"][idx], [10, 50, 90])
        r_min, _, r_max = np.percentile(store["reb"][idx], [10, 50, 90])
        a_min, _, a_max = np.percentile(store["ast"][idx], [10, 50, 90])
        amp_pts = int(round(p_max - p_min))
        amp_reb = int(round(r_max - r_min))
        amp_ast = int(round(a_max - a_min))
        score_inst = amp_pts + amp_reb * 2 + amp_ast * 2
        inst_rows.append({
            "Equipo": row["team_abbr_tmp"],
            "Jugador": row["display_name"],
            "Minutos": int(round(float(row["min_prev10"]))),
            "Amplitud Pts": amp_pts,
            "Amplitud Reb": amp_reb,
            "Amplitud Ast": amp_ast,
            "Índice m1ndy": score_inst,
            "Perfil": "Alta volatilidad" if score_inst >= 24 else "Moderada",
        })
    df_inst = pd.DataFrame(inst_rows).sort_values("Índice m1ndy", ascending=False)
    st.dataframe(
        df_inst,
        use_container_width=True,
        hide_index=True,
        column_config={
            "Equipo": st.column_config.TextColumn("Equipo", pinned=True),
            "Jugador": st.column_config.TextColumn("Jugador", pinned=True),
        },
    )
