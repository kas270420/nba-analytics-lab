import os
import requests
import duckdb
import numpy as np
import pandas as pd
import streamlit as st

st.set_page_config(page_title="NBA Council Lab", layout="wide")

OWNER = "kas270420"
REPO = "nba-analytics-lab"
BRANCH = "main"
DB_PATH = "nba_lab.duckdb"
MARKETS = ["pts", "reb", "ast", "pf", "tov", "fg3m", "fta", "fga", "fg3a"]

COUNCIL_FILES = [
    "council/COUNCIL_CHARTER.md",
    "council/COUNCIL_INSTRUCTIONS.md",
    "council/PRE_RUN_CHECKLIST.md",
    "council/NBA_X_REPORTERS.md",
]

# Estilo Sofascore (azul superior, tarjetas limpias, pestañas horizontales)
st.markdown("""
<style>
  .topbar {background:#1d4ed8; color:#fff; padding:12px 18px; border-radius:10px; margin-bottom:12px;
           display:flex; justify-content:space-between; align-items:center; font-family:sans-serif;}
  .match-card {background:#fff; border:1px solid #e2e8f0; border-radius:12px; padding:16px; margin-bottom:12px;}
  .badge-ok {background:#dcfce7; color:#166534; padding:4px 10px; border-radius:999px; font-weight:700;}
  .badge-hold {background:#fee2e2; color:#991b1b; padding:4px 10px; border-radius:999px; font-weight:700;}
</style>
""", unsafe_allow_html=True)

@st.cache_data(ttl=300)
def check_council_gate():
    loaded, missing = [], []
    for p in COUNCIL_FILES:
        url = f"https://raw.githubusercontent.com/{OWNER}/{REPO}/{BRANCH}/{p}"
        try:
            r = requests.get(url, timeout=10)
            if r.status_code == 200 and r.text.strip():
                loaded.append(p)
            else:
                missing.append(p)
        except Exception:
            missing.append(p)
    return ("OK" if not missing else "HOLD"), loaded, missing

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

gate_status, loaded_md, missing_md = check_council_gate()
injury_ok = st.sidebar.checkbox("Cruce oficial + X confirmado", value=True)
if gate_status == "OK" and not injury_ok:
    gate_status = "HOLD"

badge_cls = "badge-ok" if gate_status == "OK" else "badge-hold"
st.markdown(
    f'<div class="topbar"><div><b>NBA Council Lab</b> · Bottom-Up Monte Carlo</div>'
    f'<span class="{badge_cls}">GATE: {gate_status}</span></div>',
    unsafe_allow_html=True,
)

if gate_status != "OK":
    st.error(f"Ejecución bloqueada (HOLD). Faltantes en GitHub: {missing_md or ['Confirmación de lesiones/X']}")
    st.stop()

if not os.path.exists(DB_PATH):
    st.warning("No se encontró `nba_lab.duckdb` en el directorio actual. Ejecuta primero el pipeline de Colab.")
    st.stop()

con = duckdb.connect(DB_PATH, read_only=True)
games = con.execute("""
    SELECT game_id, MAX(game_date) AS game_date,
           STRING_AGG(DISTINCT team_id, ' @ ') AS matchup
    FROM player_priors_multi
    WHERE games_prev10 >= 3
    GROUP BY game_id
    ORDER BY game_date DESC, game_id DESC
    LIMIT 40
""").df()

col_left, col_right = st.columns([1.15, 2.85], gap="large")

with col_left:
    st.subheader("Partidos")
    labels = [f"{r.game_date} · {r.matchup} ({r.game_id})" for r in games.itertuples()]
    selected_idx = st.radio("Selecciona un partido", range(len(labels)), format_func=lambda i: labels[i])
    gid = games.iloc[selected_idx]["game_id"]
    n_sim = st.select_slider("Simulaciones MC", options=[1000, 3000, 5000, 10000], value=3000)

df_g = con.execute(f"""
    SELECT * FROM player_priors_multi
    WHERE game_id = '{gid}' AND games_prev10 >= 3 AND min_prev10 IS NOT NULL
    ORDER BY team_id, min_prev10 DESC
""").df()

store = simulate_game(df_g, n_sim=n_sim)

with col_right:
    fecha = str(df_g["game_date"].iloc[0])
    equipos = sorted(df_g["team_id"].unique().tolist())
    st.markdown(
        f'<div class="match-card"><div style="display:flex;justify-content:space-between;">'
        f'<div><b>{equipos[0]}</b> vs <b>{equipos[1] if len(equipos)>1 else ""}</b></div>'
        f'<div>Juego <code>{gid}</code> · {fecha} · N={n_sim:,}</div></div></div>',
        unsafe_allow_html=True,
    )

    tab_box, tab_lineups, tab_markets, tab_council = st.tabs(
        ["Box Score MC", "Probables Alineaciones", "Totales & Playdoit Edge", "Dictamen Consejo"]
    )

    with tab_box:
        box = df_g[["team_id", "player_name", "min_prev10"]].copy()
        for m in ["pts", "reb", "ast", "fg3m", "tov", "pf"]:
            if m in store:
                box[f"{m}_p50"] = np.percentile(store[m], 50, axis=1).round(1)
                box[f"{m}_p10_90"] = [
                    f"{a:.0f}-{b:.0f}"
                    for a, b in zip(np.percentile(store[m], 10, axis=1), np.percentile(store[m], 90, axis=1))
                ]
        st.dataframe(box, use_container_width=True, hide_index=True)

    with tab_lineups:
        starters = df_g.groupby("team_id", group_keys=False).head(5)[
            ["team_id", "player_name", "min_prev10", "usg_pct", "opp_mult_pts", "opp_mult_reb", "opp_mult_ast"]
        ].round(2)
        st.dataframe(starters, use_container_width=True, hide_index=True)

    with tab_markets:
        rows_t = []
        for eq in equipos:
            mask = (df_g["team_id"] == eq).to_numpy()
            r = {"equipo": eq}
            for m in ["pts", "reb", "ast", "fg3m", "fga", "fg3a", "fta", "pf", "tov"]:
                if m in store:
                    tot = store[m][mask].sum(axis=0)
                    r[m.upper()] = f"{np.median(tot):.1f} ({np.percentile(tot,10):.0f}-{np.percentile(tot,90):.0f})"
            rows_t.append(r)
        st.dataframe(pd.DataFrame(rows_t), use_container_width=True, hide_index=True)

        st.markdown("#### Calculadora rápida vs. cuota de Playdoit (núcleo)")
        tot_pts_sim = store["pts"].sum(axis=0)
        c1, c2, c3 = st.columns(3)
        line_pts = c1.number_input("Línea Total Puntos", value=233.5, step=0.5)
        odds_over = c2.number_input("Cuota Americana Over", value=-112.0, step=1.0)
        p_over = float(np.mean(tot_pts_sim > line_pts))
        p_imp = implied_prob_american(odds_over)
        edge = p_over - p_imp
        c3.metric("Edge Over (Modelo - Impl.)", f"{edge*100:+.1f}%", f"P_mod={p_over*100:.1f}% vs P_imp={p_imp*100:.1f}%")

    with tab_council:
        st.write(f"Archivos cargados ({len(loaded_md)}/{len(COUNCIL_FILES)}):", loaded_md)
        st.info("Núcleo activo: Totales, Hándicap, PTS, REB, AST. Coherencia física: 3PA <= FGA, 3PM <= 3PA, PF <= 6.")
