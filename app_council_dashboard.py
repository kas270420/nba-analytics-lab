import os
import requests
import duckdb
import numpy as np
import pandas as pd
import streamlit as st

st.set_page_config(page_title="NBA Council Lab · Sofascore Edition", layout="wide")

OWNER = "kas270420"
REPO = "nba-analytics-lab"
BRANCH = "main"
DB_PATH = "nba_lab.duckdb"
MARKETS = ["pts", "reb", "ast", "pf", "tov", "fg3m", "fta", "fga", "fg3a"]

NBA_TEAM_NAMES = {
    "1610612737": ("ATL", "Atlanta Hawks"),
    "1610612738": ("BOS", "Boston Celtics"),
    "1610612751": ("BKN", "Brooklyn Nets"),
    "1610612766": ("CHA", "Charlotte Hornets"),
    "1610612741": ("CHI", "Chicago Bulls"),
    "1610612739": ("CLE", "Cleveland Cavaliers"),
    "1610612742": ("DAL", "Dallas Mavericks"),
    "1610612743": ("DEN", "Denver Nuggets"),
    "1610612765": ("DET", "Detroit Pistons"),
    "1610612744": ("GSW", "Golden State Warriors"),
    "1610612745": ("HOU", "Houston Rockets"),
    "1610612754": ("IND", "Indiana Pacers"),
    "1610612746": ("LAC", "LA Clippers"),
    "1610612747": ("LAL", "Los Angeles Lakers"),
    "1610612763": ("MEM", "Memphis Grizzlies"),
    "1610612748": ("MIA", "Miami Heat"),
    "1610612749": ("MIL", "Milwaukee Bucks"),
    "1610612750": ("MIN", "Minnesota Timberwolves"),
    "1610612740": ("NOP", "New Orleans Pelicans"),
    "1610612752": ("NYK", "New York Knicks"),
    "1610612760": ("OKC", "Oklahoma City Thunder"),
    "1610612753": ("ORL", "Orlando Magic"),
    "1610612755": ("PHI", "Philadelphia 76ers"),
    "1610612756": ("PHX", "Phoenix Suns"),
    "1610612757": ("POR", "Portland Trail Blazers"),
    "1610612758": ("SAC", "Sacramento Kings"),
    "1610612759": ("SAS", "San Antonio Spurs"),
    "1610612761": ("TOR", "Toronto Raptors"),
    "1610612762": ("UTA", "Utah Jazz"),
    "1610612764": ("WAS", "Washington Wizards"),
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
  .topbar {background:#1d4ed8; color:#fff; padding:12px 18px; border-radius:10px; margin-bottom:12px;
           display:flex; justify-content:space-between; align-items:center;}
  .match-card {background:#fff; border:1px solid #e2e8f0; border-radius:12px; padding:14px 18px; margin-bottom:12px; color:#0f172a;}
  .pill-ok {background:#dcfce7; color:#166534; padding:4px 12px; border-radius:999px; font-weight:700;}
  .pill-hold {background:#fee2e2; color:#991b1b; padding:4px 12px; border-radius:999px; font-weight:700;}
  .prob-box {border-radius:10px; padding:12px 14px; border:1px solid #e2e8f0; background:#f8fafc; color:#0f172a;}
</style>
""", unsafe_allow_html=True)

def team_abbr(tid):
    s = str(tid).strip()
    if s in NBA_TEAM_NAMES:
        return NBA_TEAM_NAMES[s][0]
    for abbr, full in [
        ("ATL", "Hawks"), ("BOS", "Celtics"), ("BKN", "Nets"), ("CHA", "Hornets"),
        ("CHI", "Bulls"), ("CLE", "Cavaliers"), ("DAL", "Mavericks"), ("DEN", "Nuggets"),
        ("DET", "Pistons"), ("GSW", "Warriors"), ("HOU", "Rockets"), ("IND", "Pacers"),
        ("LAC", "Clippers"), ("LAL", "Lakers"), ("MEM", "Grizzlies"), ("MIA", "Heat"),
        ("MIL", "Bucks"), ("MIN", "Timberwolves"), ("NOP", "Pelicans"), ("NYK", "Knicks"),
        ("OKC", "Thunder"), ("ORL", "Magic"), ("PHI", "76ers"), ("PHX", "Suns"),
        ("POR", "Trail Blazers"), ("SAC", "Kings"), ("SAS", "Spurs"), ("TOR", "Raptors"),
        ("UTA", "Jazz"), ("WAS", "Wizards"),
    ]:
        if abbr == s.upper():
            return abbr
    return s

def team_full(tid):
    s = str(tid).strip()
    return NBA_TEAM_NAMES[s][1] if s in NBA_TEAM_NAMES else s

@st.cache_data(ttl=300)
def check_council_gate():
    missing = []
    for p in COUNCIL_FILES:
        url = f"https://raw.githubusercontent.com/{OWNER}/{REPO}/{BRANCH}/{p}"
        try:
            r = requests.get(url, timeout=10)
            if r.status_code != 200 or not r.text.strip():
                missing.append(p)
        except Exception:
            missing.append(p)
    return ("OK" if not missing else "HOLD"), missing

def implied_prob_american(odds: float) -> float:
    return (-odds) / (-odds + 100.0) if odds < 0 else 100.0 / (odds + 100.0)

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

def build_consensus_scenarios(df_g, store, equipos):
    most_likely, least_likely = [], []

    # 1. Totales por equipo y partido
    tot_pts = store["pts"].sum(axis=0)
    p10, p50, p90 = np.percentile(tot_pts, [10, 50, 90])
    most_likely.append(f"Total combinado proyectado en {p50:.0f} pts (rango probable {p10:.0f}–{p90:.0f}).")
    least_likely.append(f"Partido fuera de banda extrema (<{p10:.0f} o >{p90:.0f} pts combinados).")

    for eq in equipos:
        mask = (df_g["team_id"] == eq).to_numpy()
        eq_pts = store["pts"][mask].sum(axis=0)
        most_likely.append(f"{team_abbr(eq)} alrededor de {np.median(eq_pts):.0f} pts (P10–P90: {np.percentile(eq_pts,10):.0f}–{np.percentile(eq_pts,90):.0f}).")

    # 2. Jugadores con mayor piso/techo en PTS, REB y AST
    for idx, (_, row) in enumerate(df_g.iterrows()):
        name = row["player_name"]
        eq = team_abbr(row["team_id"])
        pts_p50 = np.median(store["pts"][idx])
        reb_p50 = np.median(store["reb"][idx])
        ast_p50 = np.median(store["ast"][idx])
        if pts_p50 >= 22:
            most_likely.append(f"{name} ({eq}): volumen alto de anotación (~{pts_p50:.0f} PTS).")
        if reb_p50 >= 9:
            most_likely.append(f"{name} ({eq}): dominio en el tablero (~{reb_p50:.0f} REB).")
        if ast_p50 >= 7:
            most_likely.append(f"{name} ({eq}): eje de creación (~{ast_p50:.0f} AST).")

        pts_p90 = np.percentile(store["pts"][idx], 90)
        if row["min_prev10"] >= 28 and pts_p90 >= 36:
            least_likely.append(f"{name} ({eq}) superando {pts_p90:.0f}+ PTS (cola alta).")

    return most_likely[:6], least_likely[:5]

gate_status, missing_md = check_council_gate()
st.sidebar.header("Control del Consejo")
injury_ok = st.sidebar.checkbox("Cruce oficial + X confirmado", value=True)
if gate_status == "OK" and not injury_ok:
    gate_status = "HOLD"

pill = "pill-ok" if gate_status == "OK" else "pill-hold"
st.markdown(
    f'<div class="topbar"><div><b>NBA Council Lab</b> · Estilo Sofascore · Núcleo: Total, Hándicap, PTS, REB, AST</div>'
    f'<span class="{pill}">GATE: {gate_status}</span></div>',
    unsafe_allow_html=True,
)

if gate_status != "OK":
    st.error(f"Ejecución bloqueada (HOLD). Faltantes: {missing_md or ['Confirmación de lesiones/X']}")
    st.stop()

if not os.path.exists(DB_PATH):
    st.warning("Falta `nba_lab.duckdb` en el repositorio.")
    st.stop()

con = duckdb.connect(DB_PATH, read_only=True)
dates_df = con.execute("""
    SELECT DISTINCT CAST(game_date AS VARCHAR) AS game_date
    FROM player_priors_multi
    ORDER BY game_date DESC
""").df()
avail_dates = dates_df["game_date"].tolist() if not dates_df.empty else []

games_all = con.execute("""
    SELECT game_id, CAST(game_date AS VARCHAR) AS game_date,
           LIST(DISTINCT team_id) AS teams
    FROM player_priors_multi
    WHERE games_prev10 >= 3
    GROUP BY game_id, game_date
    ORDER BY game_date DESC, game_id DESC
    LIMIT 80
""").df()

col_left, col_right = st.columns([1.15, 2.85], gap="large")

with col_left:
    st.subheader("Cartelera")
    selected_date = st.selectbox("Fecha con datos en DuckDB", avail_dates, index=0) if avail_dates else "2026-12-29"
    n_sim = st.select_slider("Simulaciones MC", options=[1000, 3000, 5000], value=3000)

    day_games = games_all[games_all["game_date"] == selected_date].reset_index(drop=True)
    if day_games.empty:
        day_games = games_all.head(10).reset_index(drop=True)

    labels = []
    for _, r in day_games.iterrows():
        t_list = [team_abbr(t) for t in r["teams"]]
        match_lbl = " @ ".join(t_list) if len(t_list) >= 2 else str(r["game_id"])
        labels.append(f"{r['game_date']} · {match_lbl}")

    sel_idx = st.radio("Selecciona un partido", range(len(labels)), format_func=lambda i: labels[i])
    gid = day_games.loc[sel_idx, "game_id"]

df_g = con.execute(f"""
    SELECT * FROM player_priors_multi
    WHERE game_id = '{gid}' AND games_prev10 >= 3 AND min_prev10 IS NOT NULL
    ORDER BY team_id, min_prev10 DESC
""").df()

equipos = sorted(df_g["team_id"].unique().tolist(), key=team_abbr)
store = simulate_game(df_g, n_sim=n_sim)
most_likely, least_likely = build_consensus_scenarios(df_g, store, equipos)

with col_right:
    eq_header = " @ ".join([f"{team_full(e)} ({team_abbr(e)})" for e in equipos])
    st.markdown(
        f'<div class="match-card"><div style="display:flex;justify-content:space-between;align-items:center;">'
        f'<div><h3 style="margin:0;">{eq_header}</h3></div>'
        f'<div>{selected_date} · N={n_sim:,} MC</div></div></div>',
        unsafe_allow_html=True,
    )

    tab_today, tab_box, tab_lineups, tab_markets, tab_edge = st.tabs([
        "Partidos de Hoy & Consenso",
        "Box Score",
        "Probables Alineaciones",
        "Totales & Rival",
        "Playdoit Edge",
    ])

    with tab_today:
        st.markdown("### Agenda oficial del día (2026-12-29, CST)")
        sched_df = pd.DataFrame(TODAY_SCHEDULE_CST, columns=["Hora (CST)", "Visitante", "Local", "Sede"])
        st.dataframe(sched_df, use_container_width=True, hide_index=True)

        st.markdown("### Pronósticos por consenso del Consejo (partido seleccionado)")
        c_pro, c_con = st.columns(2)
        with c_pro:
            st.markdown('<div class="prob-box"><b>Más probable que ocurra</b><br><br>' + "<br>".join([f"• {x}" for x in most_likely]) + "</div>", unsafe_allow_html=True)
        with c_con:
            st.markdown('<div class="prob-box"><b>Menos probable que ocurra</b><br><br>' + "<br>".join([f"• {x}" for x in least_likely]) + "</div>", unsafe_allow_html=True)

    with tab_box:
        box = pd.DataFrame({
            "Equipo": df_g["team_id"].map(team_abbr),
            "Jugador": df_g["player_name"],
            "MIN": df_g["min_prev10"].round(1),
            "PTS": np.median(store["pts"], axis=1).round(1),
            "Rango PTS": [f"{a:.0f}–{b:.0f}" for a, b in zip(np.percentile(store["pts"], 10, axis=1), np.percentile(store["pts"], 90, axis=1))],
            "REB": np.median(store["reb"], axis=1).round(1),
            "Rango REB": [f"{a:.0f}–{b:.0f}" for a, b in zip(np.percentile(store["reb"], 10, axis=1), np.percentile(store["reb"], 90, axis=1))],
            "AST": np.median(store["ast"], axis=1).round(1),
            "Rango AST": [f"{a:.0f}–{b:.0f}" for a, b in zip(np.percentile(store["ast"], 10, axis=1), np.percentile(store["ast"], 90, axis=1))],
            "3PM": np.median(store["fg3m"], axis=1).round(1) if "fg3m" in store else 0.0,
            "TOV": np.median(store["tov"], axis=1).round(1) if "tov" in store else 0.0,
            "PF": np.median(store["pf"], axis=1).round(1) if "pf" in store else 0.0,
        })
        st.dataframe(box, use_container_width=True, hide_index=True)

    with tab_lineups:
        starters = df_g.groupby("team_id", group_keys=False).head(5)
        line_df = pd.DataFrame({
            "Equipo": starters["team_id"].map(team_abbr),
            "Jugador": starters["player_name"],
            "MIN base": starters["min_prev10"].round(1),
            "Uso %": (starters["usg_pct"] * 100).round(1),
            "Rival PTS x": starters["opp_mult_pts"].round(2),
            "Rival REB x": starters["opp_mult_reb"].round(2),
            "Rival AST x": starters["opp_mult_ast"].round(2),
        })
        st.dataframe(line_df, use_container_width=True, hide_index=True)

    with tab_markets:
        rows_t = []
        for eq in equipos:
            mask = (df_g["team_id"] == eq).to_numpy()
            r = {"Equipo": team_abbr(eq)}
            for m, lbl in [("pts", "PTS"), ("reb", "REB"), ("ast", "AST"), ("fg3m", "3PM"), ("fga", "FGA"), ("fg3a", "3PA"), ("fta", "FTA"), ("pf", "PF"), ("tov", "TOV")]:
                if m in store:
                    tot = store[m][mask].sum(axis=0)
                    r[lbl] = f"{np.median(tot):.1f} ({np.percentile(tot,10):.0f}–{np.percentile(tot,90):.0f})"
            rows_t.append(r)
        st.dataframe(pd.DataFrame(rows_t), use_container_width=True, hide_index=True)

    with tab_edge:
        tot_pts_sim = store["pts"].sum(axis=0)
        c1, c2, c3 = st.columns(3)
        line_pts = c1.number_input("Línea Total Puntos (Playdoit)", value=233.5, step=0.5)
        odds_over = c2.number_input("Cuota Americana Over", value=-112.0, step=1.0)
        p_over = float(np.mean(tot_pts_sim > line_pts))
        p_imp = implied_prob_american(odds_over)
        edge = p_over - p_imp
        c3.metric("Ventaja (Modelo - Implícita)", f"{edge*100:+.1f}%", "CANDIDATE" if edge >= 0.03 else "NO_BET")
