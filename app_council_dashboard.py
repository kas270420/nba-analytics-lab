import os
import requests
import duckdb
import numpy as np
import pandas as pd
import streamlit as st

st.set_page_config(
    page_title="NBA Council Lab · UI Pro",
    page_icon="🏀",
    layout="wide",
    initial_sidebar_state="expanded",
)

OWNER = "kas270420"
REPO = "nba-analytics-lab"
BRANCH = "main"
DB_PATH = "nba_lab.duckdb"
TODAY_STR = "2026-12-29"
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
  @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
  html, body, [class*="css"] { font-family: 'Inter', sans-serif; }
  .stApp { background: #f4f6fa; }
  .block-container { padding-top: 1.1rem; padding-bottom: 2rem; max-width: 1440px; }

  .pro-header {
    background: linear-gradient(135deg, #0b1f3a 0%, #1d4ed8 100%);
    color: #fff; padding: 18px 22px; border-radius: 16px;
    display: flex; justify-content: space-between; align-items: center;
    box-shadow: 0 10px 25px rgba(15, 23, 42, 0.12); margin-bottom: 16px;
  }
  .pro-title { font-size: 1.25rem; font-weight: 800; letter-spacing: -0.02em; margin: 0; }
  .pro-sub { font-size: 0.85rem; opacity: 0.85; margin-top: 2px; }
  .gate-pill { padding: 6px 14px; border-radius: 999px; font-size: 0.78rem; font-weight: 700; letter-spacing: 0.04em; }
  .gate-ok { background: #dcfce7; color: #14532d; }
  .gate-hold { background: #fee2e2; color: #7f1d1d; }

  .hero-card {
    background: #ffffff; border: 1px solid #e2e8f0; border-radius: 16px;
    padding: 18px 22px; margin-bottom: 14px; box-shadow: 0 2px 10px rgba(15, 23, 42, 0.04);
  }
  .matchup-big { font-size: 1.65rem; font-weight: 800; color: #0f172a; letter-spacing: -0.03em; margin: 0; }
  .meta-chip {
    display: inline-block; background: #eff6ff; color: #1d4ed8; border: 1px solid #bfdbfe;
    padding: 3px 10px; border-radius: 999px; font-size: 0.76rem; font-weight: 600; margin-right: 6px;
  }

  .kpi-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 10px; margin-bottom: 14px; }
  .kpi-box {
    background: #ffffff; border: 1px solid #e2e8f0; border-radius: 14px; padding: 12px 14px;
  }
  .kpi-lbl { font-size: 0.72rem; text-transform: uppercase; letter-spacing: 0.05em; color: #64748b; font-weight: 700; }
  .kpi-val { font-size: 1.35rem; font-weight: 800; color: #0f172a; font-variant-numeric: tabular-nums; margin-top: 2px; }
  .kpi-hint { font-size: 0.76rem; color: #475569; margin-top: 2px; }

  .prob-card {
    background: #ffffff; border: 1px solid #e2e8f0; border-radius: 12px;
    padding: 12px 14px; margin-bottom: 10px;
  }
  .prob-card.pro { border-left: 4px solid #16a34a; }
  .prob-card.con { border-left: 4px solid #e11d48; }
  .prob-top { display: flex; justify-content: space-between; font-weight: 700; color: #0f172a; font-size: 0.92rem; }
  .prob-bar-bg { width: 100%; height: 6px; background: #e2e8f0; border-radius: 999px; overflow: hidden; margin-top: 8px; }
  .prob-bar-fill.pro { height: 100%; background: #16a34a; }
  .prob-bar-fill.con { height: 100%; background: #e11d48; }

  div[data-testid="stDataFrame"] { font-variant-numeric: tabular-nums; }
  .stTabs [data-baseweb="tab-list"] { gap: 6px; }
  .stTabs [data-baseweb="tab"] {
    background: #ffffff; border: 1px solid #e2e8f0; border-radius: 10px;
    padding: 8px 14px; font-weight: 600; color: #334155;
  }
  .stTabs [aria-selected="true"] {
    background: #0f2942 !important; color: #ffffff !important; border-color: #0f2942 !important;
  }
</style>
""", unsafe_allow_html=True)


def team_abbr(tid):
    s = str(tid).strip()
    return NBA_TEAM_NAMES[s][0] if s in NBA_TEAM_NAMES else s.upper()


def team_full(tid):
    s = str(tid).strip()
    return NBA_TEAM_NAMES[s][1] if s in NBA_TEAM_NAMES else s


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


def top5_events(df_g, store, equipos):
    candidates = []
    tot_pts = store["pts"].sum(axis=0)
    p10_t, p50_t, p90_t = np.percentile(tot_pts, [10, 50, 90])
    candidates.append((f"Total combinado entre {p10_t:.0f} y {p90_t:.0f} puntos", "Partido · Banda central", 0.80))
    candidates.append((f"Total combinado supera {p90_t:.0f} puntos", "Partido · Cola alta", float(np.mean(tot_pts >= p90_t))))

    for eq in equipos:
        mask = (df_g["team_id"] == eq).to_numpy()
        eq_pts = store["pts"][mask].sum(axis=0)
        line_eq = np.floor(np.median(eq_pts) * 0.90)
        candidates.append((f"{team_abbr(eq)} anota {line_eq:.0f}+ puntos", "Equipo · Piso", float(np.mean(eq_pts >= line_eq))))
        high_eq = np.ceil(np.percentile(eq_pts, 95))
        candidates.append((f"{team_abbr(eq)} anota {high_eq:.0f}+ puntos", "Equipo · Techo", float(np.mean(eq_pts >= high_eq))))

    for idx, (_, row) in enumerate(df_g.iterrows()):
        if float(row["min_prev10"]) < 18:
            continue
        name = row["player_name"]
        eq = team_abbr(row["team_id"])
        for m, lbl, mult_hi, mult_lo in [
            ("pts", "Puntos", 1.45, 0.55),
            ("reb", "Rebotes", 1.65, 0.45),
            ("ast", "Asistencias", 1.70, 0.40),
            ("fg3m", "Triples", 2.00, 0.35),
        ]:
            if m not in store:
                continue
            med = float(np.median(store[m][idx]))
            if med < 1.5:
                continue
            hi_line = max(2.0, np.ceil(med * mult_hi))
            lo_line = max(1.0, np.floor(med * mult_lo))
            candidates.append((f"{name} ({eq}) · {hi_line:.0f}+ {lbl}", "Jugador · Techo", float(np.mean(store[m][idx] >= hi_line))))
            candidates.append((f"{name} ({eq}) · <= {lo_line:.0f} {lbl}", "Jugador · Caída", float(np.mean(store[m][idx] <= lo_line))))

    top5_likely = sorted(candidates, key=lambda x: x[2], reverse=True)[:5]
    top5_unlikely = sorted(candidates, key=lambda x: x[2])[:5]
    return top5_likely, top5_unlikely


gate_status, missing_md = check_council_gate()
with st.sidebar:
    st.markdown("### Gobernanza del Consejo")
    injury_ok = st.checkbox("Cruce oficial + X confirmado", value=True)
    n_sim = st.select_slider("Simulaciones Monte Carlo", options=[1000, 3000, 5000], value=5000)
    st.caption("Núcleo activo: Totales, Hándicap, Puntos, Rebotes y Asistencias.")

if gate_status == "OK" and not injury_ok:
    gate_status = "HOLD"

pill_cls = "gate-ok" if gate_status == "OK" else "gate-hold"
st.markdown(
    f"""
    <div class="pro-header">
      <div>
        <div class="pro-title">NBA Council Lab · Broadcast Edition</div>
        <div class="pro-sub">Simulación bottom-up · Consenso del Consejo · Lectura rápida estilo Sofascore</div>
      </div>
      <div class="gate-pill {pill_cls}">COUNCIL GATE: {gate_status}</div>
    </div>
    """,
    unsafe_allow_html=True,
)

if gate_status != "OK":
    st.error(f"Ejecución bloqueada (HOLD). Faltantes: {missing_md or ['Confirmación de lesiones/X']}")
    st.stop()

if not os.path.exists(DB_PATH):
    st.warning("Falta `nba_lab.duckdb` en el repositorio.")
    st.stop()

con = duckdb.connect(DB_PATH, read_only=True)
db_dates = con.execute("""
    SELECT DISTINCT SUBSTR(CAST(game_date AS VARCHAR), 1, 10) AS d
    FROM player_priors_multi
    ORDER BY d DESC
""").df()["d"].tolist()

games_all = con.execute("""
    SELECT game_id,
           SUBSTR(CAST(game_date AS VARCHAR), 1, 10) AS game_date,
           LIST(DISTINCT team_id) AS teams
    FROM player_priors_multi
    WHERE games_prev10 >= 3
    GROUP BY game_id, game_date
    ORDER BY game_date DESC, game_id DESC
    LIMIT 120
""").df()

col_left, col_right = st.columns([1.1, 2.9], gap="large")

with col_left:
    st.markdown("#### Cartelera")
    date_options = [TODAY_STR] + [d for d in db_dates if d != TODAY_STR]
    selected_date = st.selectbox("Fecha", date_options, index=0, label_visibility="collapsed")

    if selected_date == TODAY_STR:
        sched_labels = [f"{h}  ·  {v} @ {l}" for h, v, l, _ in TODAY_SCHEDULE_CST]
        sel_sched = st.radio("Partidos de hoy (CST)", range(len(sched_labels)), format_func=lambda i: sched_labels[i])
        hora_cst, v_abbr, l_abbr, sede = TODAY_SCHEDULE_CST[sel_sched]

        exact_matches = games_all[
            games_all["teams"].apply(lambda ts: {v_abbr, l_abbr}.issubset({team_abbr(t) for t in ts}))
        ].reset_index(drop=True)

        if not exact_matches.empty:
            gid = exact_matches.loc[0, "game_id"]
            allowed_teams = {v_abbr, l_abbr}
            base_note = f"Duelo exacto · {exact_matches.loc[0, 'game_date']}"
        else:
            v_games = games_all[games_all["teams"].apply(lambda ts: v_abbr in {team_abbr(t) for t in ts})]
            l_games = games_all[games_all["teams"].apply(lambda ts: l_abbr in {team_abbr(t) for t in ts})]
            gids_pair = [g for g in [
                v_games.iloc[0]["game_id"] if not v_games.empty else None,
                l_games.iloc[0]["game_id"] if not l_games.empty else None,
            ] if g is not None]
            gid = "','".join(gids_pair)
            allowed_teams = {v_abbr, l_abbr}
            base_note = f"Último registro de {v_abbr} y {l_abbr}"

        header_title = f"{v_abbr} @ {l_abbr}"
        header_meta = f"{TODAY_STR} · {hora_cst} CST · {sede} · {base_note}"
    else:
        day_games = games_all[games_all["game_date"] == selected_date].reset_index(drop=True)
        labels = [f"{' @ '.join(team_abbr(t) for t in r['teams'])}" for _, r in day_games.iterrows()]
        sel_idx = st.radio("Partidos de la fecha", range(len(labels)), format_func=lambda i: labels[i])
        gid = day_games.loc[sel_idx, "game_id"]
        allowed_teams = {team_abbr(t) for t in day_games.loc[sel_idx, "teams"]}
        header_title = labels[sel_idx]
        header_meta = f"{selected_date} · Historial DuckDB"

df_g = con.execute(f"""
    SELECT * FROM player_priors_multi
    WHERE game_id IN ('{gid}') AND games_prev10 >= 3 AND min_prev10 IS NOT NULL
    ORDER BY team_id, min_prev10 DESC
""").df()

df_g["team_abbr_tmp"] = df_g["team_id"].map(team_abbr)
df_g = df_g[df_g["team_abbr_tmp"].isin(allowed_teams)].copy()
df_g = df_g.sort_values(["team_abbr_tmp", "game_date", "min_prev10"], ascending=[True, False, False])
df_g = df_g.drop_duplicates(subset=["team_abbr_tmp", "player_name"], keep="first").reset_index(drop=True)

equipos = sorted(df_g["team_id"].unique().tolist(), key=team_abbr)
store = simulate_game(df_g, n_sim=n_sim)
top5_likely, top5_unlikely = top5_events(df_g, store, equipos)

tot_pts_sim = store["pts"].sum(axis=0)
tot_p10, tot_p50, tot_p90 = np.percentile(tot_pts_sim, [10, 50, 90])
top_idx = int(np.argmax(np.median(store["pts"], axis=1)))
top_player = f"{df_g.loc[top_idx, 'player_name']} ({np.median(store['pts'][top_idx]):.0f} pts)"

with col_right:
    st.markdown(
        f"""
        <div class="hero-card">
          <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:12px;flex-wrap:wrap;">
            <div>
              <span class="meta-chip">NÚCLEO ACTIVO</span>
              <span class="meta-chip">{n_sim:,} SIMULACIONES</span>
              <h2 class="matchup-big" style="margin-top:8px;">{header_title}</h2>
              <div style="color:#64748b;font-size:0.86rem;margin-top:4px;">{header_meta}</div>
            </div>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown(
        f"""
        <div class="kpi-grid">
          <div class="kpi-box"><div class="kpi-lbl">Total Proyectado (P50)</div><div class="kpi-val">{tot_p50:.1f}</div><div class="kpi-hint">Banda P10–P90: {tot_p10:.0f}–{tot_p90:.0f}</div></div>
          <div class="kpi-box"><div class="kpi-lbl">Anotador Ancla</div><div class="kpi-val" style="font-size:1.05rem;">{top_player}</div><div class="kpi-hint">Mediana de simulación</div></div>
          <div class="kpi-box"><div class="kpi-lbl">Top Probable</div><div class="kpi-val">{top5_likely[0][2]*100:.0f}%</div><div class="kpi-hint">{top5_likely[0][0][:34]}</div></div>
          <div class="kpi-box"><div class="kpi-lbl">Cola Menos Probable</div><div class="kpi-val">{top5_unlikely[0][2]*100:.1f}%</div><div class="kpi-hint">{top5_unlikely[0][0][:34]}</div></div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    tab_future, tab_probs, tab_teams, tab_edge = st.tabs([
        "Future Box Score",
        "Top 5 Probables / Improbables",
        "Equipos & Rival",
        "Playdoit Edge",
    ])

    with tab_future:
        equipos_visibles = [team_abbr(e) for e in equipos]
        eq_filter = st.pills("Equipos en tabla", options=equipos_visibles, default=equipos_visibles, selection_mode="multi")
        box = pd.DataFrame({
            "Equipo": df_g["team_id"].map(team_abbr),
            "Jugador": df_g["player_name"],
            "Minutos Proyectados": df_g["min_prev10"].round(1),
            "Puntos (P50)": np.median(store["pts"], axis=1).round(1),
            "Rango Puntos (P10–P90)": [
                f"{a:.0f}–{b:.0f}"
                for a, b in zip(np.percentile(store["pts"], 10, axis=1), np.percentile(store["pts"], 90, axis=1))
            ],
            "Rebotes (P50)": np.median(store["reb"], axis=1).round(1),
            "Asistencias (P50)": np.median(store["ast"], axis=1).round(1),
            "Triples Anotados": np.median(store["fg3m"], axis=1).round(1) if "fg3m" in store else 0.0,
            "Intentos de Triple": np.median(store["fg3a"], axis=1).round(1) if "fg3a" in store else 0.0,
            "Intentos de Campo": np.median(store["fga"], axis=1).round(1) if "fga" in store else 0.0,
            "Intentos de Tiro Libre": np.median(store["fta"], axis=1).round(1) if "fta" in store else 0.0,
            "Pérdidas de Balón": np.median(store["tov"], axis=1).round(1) if "tov" in store else 0.0,
            "Faltas Personales": np.median(store["pf"], axis=1).round(1) if "pf" in store else 0.0,
        })
        if eq_filter:
            box = box[box["Equipo"].isin(eq_filter)]
        st.dataframe(box, use_container_width=True, hide_index=True, height=460)

    with tab_probs:
        c_pro, c_con = st.columns(2, gap="medium")
        with c_pro:
            st.markdown("#### 5 acciones muy probables")
            for desc, tag, p in top5_likely:
                pct = max(2.0, min(100.0, p * 100.0))
                st.markdown(
                    f"""
                    <div class="prob-card pro">
                      <div class="prob-top"><span>{desc}</span><span>{p*100:.1f}%</span></div>
                      <div style="font-size:0.78rem;color:#64748b;margin-top:2px;">{tag}</div>
                      <div class="prob-bar-bg"><div class="prob-bar-fill pro" style="width:{pct:.0f}%;"></div></div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
        with c_con:
            st.markdown("#### 5 acciones nada probables")
            for desc, tag, p in top5_unlikely:
                pct = max(2.0, min(100.0, p * 100.0))
                st.markdown(
                    f"""
                    <div class="prob-card con">
                      <div class="prob-top"><span>{desc}</span><span>{p*100:.1f}%</span></div>
                      <div style="font-size:0.78rem;color:#64748b;margin-top:2px;">{tag}</div>
                      <div class="prob-bar-bg"><div class="prob-bar-fill con" style="width:{pct:.0f}%;"></div></div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

    with tab_teams:
        rows_t = []
        for eq in equipos:
            mask = (df_g["team_id"] == eq).to_numpy()
            r = {"Equipo": f"{team_full(eq)} ({team_abbr(eq)})"}
            for m, lbl in [
                ("pts", "Puntos"), ("reb", "Rebotes"), ("ast", "Asistencias"),
                ("fg3m", "Triples Anotados"), ("fg3a", "Intentos de Triple"),
                ("fga", "Intentos de Campo"), ("fta", "Intentos de Tiro Libre"),
                ("tov", "Pérdidas de Balón"), ("pf", "Faltas Personales"),
            ]:
                if m in store:
                    tot = store[m][mask].sum(axis=0)
                    r[lbl] = f"{np.median(tot):.1f} ({np.percentile(tot,10):.0f}–{np.percentile(tot,90):.0f})"
            rows_t.append(r)
        st.dataframe(pd.DataFrame(rows_t), use_container_width=True, hide_index=True)

    with tab_edge:
        c1, c2, c3 = st.columns(3)
        line_pts = c1.number_input("Línea Total Puntos (Playdoit)", value=233.5, step=0.5)
        odds_over = c2.number_input("Cuota Americana Over", value=-112.0, step=1.0)
        p_over = float(np.mean(tot_pts_sim > line_pts))
        p_imp = implied_prob_american(odds_over)
        edge = p_over - p_imp
        c3.metric("Ventaja (Modelo - Implícita)", f"{edge*100:+.1f}%", "CANDIDATE" if edge >= 0.03 else "NO_BET")
