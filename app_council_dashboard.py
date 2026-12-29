equipos_visibles = [team_abbr(e) for e in equipos]
        eq_filter = st.multiselect(
            "Filtrar equipo",
            options=equipos_visibles,
            default=equipos_visibles,
        )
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
        st.dataframe(box, use_container_width=True, hide_index=True)
