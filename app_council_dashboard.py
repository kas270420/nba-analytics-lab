import os
import requests
import duckdb
import numpy as np
import pandas as pd
import streamlit as st

st.set_page_config(
    page_title="NBA Council Lab · Broadcast",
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

# Mapeo rápido de respaldo para IDs si la tabla aún no trae player_name real
KNOWN_PLAYERS = {
    "1630700": "Dyson Daniels",
    "1643412": "Zaccharie Risacher",
    "1629638": "Nickeil Alexander-Walker",
    "1630168": "Onyeka Okongwu",
    "1629652": "Luguentz Dort",
    "1629027": "Trae Young",
    "1630552": "Jalen Johnson",
    "1629631": "De'Andre Hunter",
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
  .menu-bar, .hero-strip, .kpi-box, .mind-card { background: #fff; border: 1px solid #e2e8f0; border-radius: 14px; }
  .menu-bar { padding: 10px 14px; margin-bottom: 12px; }
  .hero-strip { padding: 14px 18px; margin-bottom: 12px; }
  .kpi-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 10px; margin-bottom: 12px; }
  .kpi-box { padding: 11px 14px; }
  .kpi-lbl { font-size: 0.7rem; text-transform: uppercase; color: #64748b; font-weight: 700; }
  .kpi-val { font-size: 1.3rem; font-weight: 800; color: #0f172a; font-variant-numeric: tabular-nums; }
  .prob-card { background: #fff; border: 1px solid #e2e8f0; border-left: 4px solid #16a34a; border-radius: 12px; padding: 12px 14px; margin-bottom: 10px; }
  .prob-top { display: flex; justify-content: space-between; font-weight: 700; color: #0f172a; }
  .prob-bar-bg { width: 100%; height: 6px; background: #e2e8f0; border-radius: 999px; overflow: hidden; margin-top: 8px; }
  .prob-bar-fill { height: 100%; background: #16a34a; }
  .mind-card { padding: 14px 16px; margin-bottom: 10px; border-left: 4px solid #1d4ed8; }
  div[data-testid="stDataFrame"] { font-variant-numeric: tabular-nums; }
</style>
""", unsafe_allow_html=True)


def team_abbr(tid):
    s = str(tid).strip()
    return NBA_TEAM_NAMES[s][0] if s in NBA_TEAM_NAMES else s.upper()


def team_full(tid):
    s = str(tid).strip()
    return NBA_TEAM_NAMES[s][1] if s in NBA_TEAM_NAMES else s


def resolve_player_name(pid, raw_name):
    spid = str(pid).strip()
    sraw = str(raw_name).strip() if pd.notna(raw_name) else ""
    if sraw and not sraw.startswith("Jugador "):
        return sraw
    return KNOWN_PLAYERS.get(spid, f"Jugador {spid}")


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
            piso_line = max(1.0, np.floor(med * 0.70))
            p_piso = float(np.mean(store[m][idx] >= piso_line))
            pool.append({
                "desc": f"{player} · {piso_line:.0f}+ {lbl}",
                "tag": f"Esperado: {med:.1f} {lbl.lower()}",
                "prob": p_piso,
            })
    return sorted(pool, key=lambda x: x["prob"], reverse=True)[:5]


def status_color_css(status_str):
    if status_str == "VERDE":
        return "background-color: #dcfce7; color: #14532d; font-weight: 700;"
    if status_str == "NARANJA":
        return "background-color: #ffedd5; color: #9a3412; font-weight: 700;"
    if status_str == "ROJO":
        return "background-color: #fee2e2; color: #7f1d1d; font-weight: 700;"
    return ""


def eval_status(actual, mn, mx, tol=2.0):
    if pd.isna(actual):
        return "PENDIENTE"
    if mn <= actual <= mx:
        return "VERDE"
    if min(abs(actual - mn), abs(actual - mx)) <= tol:
        return "NARANJA"
    return "ROJO"


gate_status, missing_md = check_council_gate()
with st.sidebar:
    injury_ok = st.checkbox("Cruce oficial + X confirmado", value=True)
if gate_status == "OK" and not injury_ok:
    gate_status = "HOLD"

pill_cls = "gate-ok" if gate_status == "OK" else "gate-hold"
st.markdown(
    f'<div class="pro-header"><div><b>NBA Council Lab</b> · Broadcast Edition</div>'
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
df_g["display_name"] = [resolve_player_name(p, n) for p, n in zip(df_g["player_id"], df_g.get("player_name", [""] * len(df_g)))]

equipos = sorted(df_g["team_id"].unique().tolist(), key=team_abbr)
store = simulate_game(df_g, n_sim=n_sim)

tot_pts_sim = store["pts"].sum(axis=0)
tot_min, tot_exp, tot_max = np.percentile(tot_pts_sim, [10, 50, 90])

st.markdown(f'<div class="hero-strip"><h2 style="margin:0;">{header_title}</h2><div style="color:#64748b;">{header_meta}</div></div>', unsafe_allow_html=True)
st.markdown(
    f'<div class="kpi-grid">'
    f'<div class="kpi-box"><div class="kpi-lbl">Total Esperado</div><div class="kpi-val">{tot_exp:.1f}</div></div>'
    f'<div class="kpi-box"><div class="kpi-lbl">Rango Min–Max</div><div class="kpi-val">{tot_min:.0f}–{tot_max:.0f}</div></div>'
    f'<div class="kpi-box"><div class="kpi-lbl">Local</div><div class="kpi-val">{home_abbr}</div></div>'
    f'<div class="kpi-box"><div class="kpi-lbl">Visitante</div><div class="kpi-val">{away_abbr}</div></div>'
    f'</div>',
    unsafe_allow_html=True,
)

# Calcular semáforo en vivo comparando contra box score real si ya existe en base_player_logs_multi
audit_rows = []
for idx, row in df_g.iterrows():
    for m, lbl in [("pts", "Puntos"), ("reb", "Rebotes"), ("ast", "Asistencias")]:
        mn, med, mx = np.percentile(store[m][idx], [10, 50, 90])
        real_val = float(row[m]) if m in df_g.columns and pd.notna(row[m]) else np.nan
        audit_rows.append({
            "Equipo": row["team_abbr_tmp"],
            "Jugador": row["display_name"],
            "Mercado": lbl,
            "Esperado": round(float(med), 1),
            "Min": round(float(mn), 0),
            "Max": round(float(mx), 0),
            "Real": round(real_val, 1) if pd.notna(real_val) else np.nan,
            "Estado": eval_status(real_val, mn, mx),
        })
df_audit = pd.DataFrame(audit_rows)

tab_future, tab_probs, tab_teams, tab_audit, tab_minds = st.tabs([
    "Future Box Score",
    "Top 5 Probables",
    "Equipos & Rival",
    "Semáforo / Post-Mortem",
    "Análisis de las Grandes Mentes",
])

with tab_future:
    eq_vis = [team_abbr(e) for e in equipos]
    eq_filter = st.pills("Equipos", options=eq_vis, default=eq_vis, selection_mode="multi")

    pts_min, pts_med, pts_max = np.percentile(store["pts"], [10, 50, 90], axis=1)
    reb_min, reb_med, reb_max = np.percentile(store["reb"], [10, 50, 90], axis=1)
    ast_min, ast_med, ast_max = np.percentile(store["ast"], [10, 50, 90], axis=1)

    box = pd.DataFrame({
        "Equipo": df_g["team_abbr_tmp"],
        "Jugador": df_g["display_name"],
        "Minutos": df_g["min_prev10"].round(1),
        "Puntos": pts_med.round(1),
        "Puntos (Min–Max)": [f"{a:.0f}–{b:.0f}" for a, b in zip(pts_min, pts_max)],
        "Rebotes": reb_med.round(1),
        "Rebotes (Min–Max)": [f"{a:.0f}–{b:.0f}" for a, b in zip(reb_min, reb_max)],
        "Asistencias": ast_med.round(1),
        "Asistencias (Min–Max)": [f"{a:.0f}–{b:.0f}" for a, b in zip(ast_min, ast_max)],
        "Triples Anotados": np.median(store["fg3m"], axis=1).round(1) if "fg3m" in store else 0.0,
        "Intentos de Triple": np.median(store["fg3a"], axis=1).round(1) if "fg3a" in store else 0.0,
        "Intentos de Campo": np.median(store["fga"], axis=1).round(1) if "fga" in store else 0.0,
        "Intentos de Tiro Libre": np.median(store["fta"], axis=1).round(1) if "fta" in store else 0.0,
        "Pérdidas de Balón": np.median(store["tov"], axis=1).round(1) if "tov" in store else 0.0,
        "Faltas Personales": np.median(store["pf"], axis=1).round(1) if "pf" in store else 0.0,
    })

    # Colorear celdas según resultado real vs Min–Max si el box score ya existe
    def color_box_row(row):
        styles = [""] * len(row)
        idx_orig = row.name
        for col_name, m_key, mn_arr, mx_arr in [
            ("Puntos", "pts", pts_min, pts_max),
            ("Rebotes", "reb", reb_min, reb_max),
            ("Asistencias", "ast", ast_min, ast_max),
        ]:
            if m_key in df_g.columns and pd.notna(df_g.loc[idx_orig, m_key]):
                real_v = float(df_g.loc[idx_orig, m_key])
                st_lbl = eval_status(real_v, mn_arr[idx_orig], mx_arr[idx_orig])
                styles[row.index.get_loc(col_name)] = status_color_css(st_lbl)
        return styles

    if eq_filter:
        box = box[box["Equipo"].isin(eq_filter)]

    styled_box = box.style.apply(color_box_row, axis=1)
    st.dataframe(
        styled_box,
        use_container_width=True,
        hide_index=True,
        height=520,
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
                f'<div class="prob-card"><div class="prob-top"><span>{ev["desc"]}</span><span>{ev["prob"]*100:.1f}%</span></div>'
                f'<div style="font-size:0.78rem;color:#64748b;">{ev["tag"]}</div>'
                f'<div class="prob-bar-bg"><div class="prob-bar-fill" style="width:{max(2,ev["prob"]*100):.0f}%;"></div></div></div>',
                unsafe_allow_html=True,
            )
    with c_away:
        st.markdown(f"#### Visitante · {away_abbr} (Top 5 probables)")
        for ev in top5_probables_by_team(df_g, store, away_abbr):
            st.markdown(
                f'<div class="prob-card"><div class="prob-top"><span>{ev["desc"]}</span><span>{ev["prob"]*100:.1f}%</span></div>'
                f'<div style="font-size:0.78rem;color:#64748b;">{ev["tag"]}</div>'
                f'<div class="prob-bar-bg"><div class="prob-bar-fill" style="width:{max(2,ev["prob"]*100):.0f}%;"></div></div></div>',
                unsafe_allow_html=True,
            )

with tab_teams:
    rows_t = []
    for eq in equipos:
        mask = (df_g["team_id"] == eq).to_numpy()
        r = {"Equipo": f"{team_full(eq)} ({team_abbr(eq)})"}
        for m, lbl in [("pts", "Puntos"), ("reb", "Rebotes"), ("ast", "Asistencias"), ("fg3m", "Triples"), ("tov", "Pérdidas"), ("pf", "Faltas")]:
            if m in store:
                tot = store[m][mask].sum(axis=0)
                r[lbl] = f"{np.median(tot):.1f} ({np.percentile(tot,10):.0f}–{np.percentile(tot,90):.0f})"
        rows_t.append(r)
    st.dataframe(pd.DataFrame(rows_t), use_container_width=True, hide_index=True)

with tab_audit:
    eval_only = df_audit[df_audit["Estado"] != "PENDIENTE"]
    if not eval_only.empty:
        c1, c2, c3 = st.columns(3)
        c1.metric("🟢 Cumplidos", int((eval_only["Estado"] == "VERDE").sum()))
        c2.metric("🟠 Cerca", int((eval_only["Estado"] == "NARANJA").sum()))
        c3.metric("🔴 Fallos", int((eval_only["Estado"] == "ROJO").sum()))
    styled_audit = df_audit.style.map(status_color_css, subset=["Estado"])
    st.dataframe(
        styled_audit,
        use_container_width=True,
        hide_index=True,
        column_config={
            "Equipo": st.column_config.TextColumn("Equipo", pinned=True),
            "Jugador": st.column_config.TextColumn("Jugador", pinned=True),
        },
    )

with tab_minds:
    rojos = df_audit[df_audit["Estado"] == "ROJO"].copy()
    if rojos.empty:
        st.info("No hay desviaciones rojas registradas para este duelo.")
    else:
        rojos["Desv"] = (rojos["Real"] - rojos["Esperado"]).abs()
        top_misses = rojos.sort_values("Desv", ascending=False).head(6)
        st.markdown("#### Factores clave detrás de las desviaciones")
        for _, r in top_misses.iterrows():
            sentido = "por encima del techo" if r["Real"] > r["Max"] else "por debajo del piso"
            causa = (
                "Probable cambio de rotación, minutos extra o racha de tiro no capturada por la media de los últimos 10 juegos."
                if r["Real"] > r["Max"]
                else "Posible problema de faltas, blowout (basura de último cuarto) o reducción de uso ofensivo."
            )
            st.markdown(
                f'<div class="mind-card"><b>{r["Jugador"]} ({r["Equipo"]}) · {r["Mercado"]}</b><br>'
                f'Proyectado: {r["Esperado"]} (Rango {r["Min"]:.0f}–{r["Max"]:.0f}) · Real: <b>{r["Real"]}</b> ({sentido}).<br>'
                f'<span style="color:#475569;font-size:0.88rem;"><b>Diagnóstico:</b> {causa}</span></div>',
                unsafe_allow_html=True,
            )
