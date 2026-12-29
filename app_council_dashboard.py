if selected_date == TODAY_STR:
        st.caption("Agenda oficial de hoy (CST) — simulación vinculada al último historial disponible en DuckDB:")
        sched_labels = [f"{h} · {v} @ {l} ({s})" for h, v, l, s in TODAY_SCHEDULE_CST]
        sel_sched = st.radio("Partidos agendados hoy", range(len(sched_labels)), format_func=lambda i: sched_labels[i])
        v_abbr, l_abbr = TODAY_SCHEDULE_CST[sel_sched][1], TODAY_SCHEDULE_CST[sel_sched][2]

        # 1. Preferir duelo exacto entre ambos equipos
        exact_matches = games_all[
            games_all["teams"].apply(
                lambda ts: {v_abbr, l_abbr}.issubset({team_abbr(t) for t in ts})
            )
        ].reset_index(drop=True)

        if not exact_matches.empty:
            gid = exact_matches.loc[0, "game_id"]
            allowed_teams = {v_abbr, l_abbr}
            base_note = f"Duelo exacto: {exact_matches.loc[0, 'game_date']} ({gid})"
        else:
            # 2. Respaldo: último juego de visitante + último juego de local, sin mezclar terceros
            v_games = games_all[games_all["teams"].apply(lambda ts: v_abbr in {team_abbr(t) for t in ts})]
            l_games = games_all[games_all["teams"].apply(lambda ts: l_abbr in {team_abbr(t) for t in ts})]
            gids_pair = [g for g in [
                v_games.iloc[0]["game_id"] if not v_games.empty else None,
                l_games.iloc[0]["game_id"] if not l_games.empty else None,
            ] if g is not None]
            gid = "','".join(gids_pair)
            allowed_teams = {v_abbr, l_abbr}
            base_note = f"Último registro individual de {v_abbr} y {l_abbr}"

        st.caption(base_note)
        header_title = f"{v_abbr} @ {l_abbr} (Hoy · {TODAY_SCHEDULE_CST[sel_sched][0]} CST)"
    else:
        day_games = games_all[games_all["game_date"] == selected_date].reset_index(drop=True)
        labels = [f"{r['game_date']} · {' @ '.join(team_abbr(t) for t in r['teams'])}" for _, r in day_games.iterrows()]
        sel_idx = st.radio("Partidos de la fecha", range(len(labels)), format_func=lambda i: labels[i])
        gid = day_games.loc[sel_idx, "game_id"]
        allowed_teams = {team_abbr(t) for t in day_games.loc[sel_idx, "teams"]}
        header_title = labels[sel_idx]

df_g = con.execute(f"""
    SELECT * FROM player_priors_multi
    WHERE game_id IN ('{gid}') AND games_prev10 >= 3 AND min_prev10 IS NOT NULL
    ORDER BY team_id, min_prev10 DESC
""").df()

# Mantener solo los dos equipos del partido y deduplicar por jugador si vino de dos juegos distintos
df_g["team_abbr_tmp"] = df_g["team_id"].map(team_abbr)
df_g = df_g[df_g["team_abbr_tmp"].isin(allowed_teams)].copy()
df_g = df_g.sort_values(["team_abbr_tmp", "game_date", "min_prev10"], ascending=[True, False, False])
df_g = df_g.drop_duplicates(subset=["team_abbr_tmp", "player_name"], keep="first").reset_index(drop=True)
