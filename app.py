
import sqlite3

import pandas as pd
import plotly.express as px
import streamlit as st


# --------------------------------------------------
# 1. CONFIGURACION DE LA PAGINA
# --------------------------------------------------

st.set_page_config(
    page_title="NBA Stats",
    page_icon="🏀",
    layout="wide",
)

DATABASE_NAME = "nba_stats.db"


# --------------------------------------------------
# 2. CARGAR LOS PARTIDOS DE LA BASE DE DATOS
# --------------------------------------------------

@st.cache_data
def cargar_partidos():
    conexion = sqlite3.connect(DATABASE_NAME)

    consulta = """
        SELECT
            game_id,
            fecha,
            equipo_local,
            equipo_visitante,
            puntos_local,
            puntos_visitante,
            estado,
            temporada
        FROM partidos
        ORDER BY fecha DESC
    """

    df = pd.read_sql_query(consulta, conexion)
    conexion.close()

    return df


st.title("🏀 NBA Stats")
st.caption("Resultados, clasificacion y analisis de equipos")


try:
    partidos = cargar_partidos()
except Exception as error:
    st.error(f"No se pudieron cargar los partidos: {error}")
    st.stop()


if partidos.empty:
    st.warning(
        "Todavia no hay partidos guardados. "
        "Ejecuta primero: python update_data.py"
    )
    st.stop()


temporadas = sorted(
    partidos["temporada"].dropna().unique(),
    reverse=True,
)

if not temporadas:
    st.warning(
        "No hay partidos etiquetados por temporada. "
        "Ejecuta python update_data.py."
    )
    st.stop()

temporada_seleccionada = st.selectbox(
    "Selecciona la temporada",
    temporadas,
)

partidos = partidos[
    partidos["temporada"] == temporada_seleccionada
].copy()


# Asegurarnos de que los puntos son numericos.
partidos["puntos_local"] = pd.to_numeric(
    partidos["puntos_local"], errors="coerce"
)
partidos["puntos_visitante"] = pd.to_numeric(
    partidos["puntos_visitante"], errors="coerce"
)

# Solo usamos partidos con marcador disponible.
partidos = partidos.dropna(
    subset=["puntos_local", "puntos_visitante"]
).copy()

partidos["fecha"] = pd.to_datetime(
    partidos["fecha"], errors="coerce"
)

partidos["fecha_texto"] = partidos["fecha"].dt.strftime(
    "%Y-%m-%d"
)


# --------------------------------------------------
# 3. CREAR ESTADISTICAS POR EQUIPO
# --------------------------------------------------


def calcular_estadisticas(df):
    filas = []

    for _, partido in df.iterrows():
        local = partido["equipo_local"]
        visitante = partido["equipo_visitante"]
        puntos_local = int(partido["puntos_local"])
        puntos_visitante = int(partido["puntos_visitante"])

        filas.append({
            "equipo": local,
            "puntos_favor": puntos_local,
            "puntos_contra": puntos_visitante,
            "victorias": int(puntos_local > puntos_visitante),
            "derrotas": int(puntos_local < puntos_visitante),
        })

        filas.append({
            "equipo": visitante,
            "puntos_favor": puntos_visitante,
            "puntos_contra": puntos_local,
            "victorias": int(puntos_visitante > puntos_local),
            "derrotas": int(puntos_visitante < puntos_local),
        })

    datos_equipos = pd.DataFrame(filas)

    tabla = (
        datos_equipos.groupby("equipo", as_index=False)
        .agg(
            PJ=("equipo", "size"),
            V=("victorias", "sum"),
            D=("derrotas", "sum"),
            Puntos_favor=("puntos_favor", "sum"),
            Puntos_contra=("puntos_contra", "sum"),
        )
    )

    tabla["% Victorias"] = (
        tabla["V"] / tabla["PJ"] * 100
    ).round(1)

    tabla["Media puntos"] = (
        tabla["Puntos_favor"] / tabla["PJ"]
    ).round(1)

    tabla["Media recibidos"] = (
        tabla["Puntos_contra"] / tabla["PJ"]
    ).round(1)

    tabla["Diferencia"] = (
        tabla["Puntos_favor"] - tabla["Puntos_contra"]
    )

    # Conferencia de cada equipo NBA
    conferencia_este = [
        "Atlanta Hawks", "Boston Celtics", "Brooklyn Nets",
        "Charlotte Hornets", "Chicago Bulls", "Cleveland Cavaliers",
        "Detroit Pistons", "Indiana Pacers", "Miami Heat",
        "Milwaukee Bucks", "New York Knicks", "Orlando Magic",
        "Philadelphia 76ers", "Toronto Raptors", "Washington Wizards",
    ]

    tabla["Conferencia"] = tabla["equipo"].apply(
        lambda equipo: (
            "Este" if equipo in conferencia_este
            else "Oeste"
        )
    )

    # Últimos cinco partidos y racha actual
    ultimos = []

    for equipo in tabla["equipo"]:
        partidos_equipo = df[
            (df["equipo_local"] == equipo)
            | (df["equipo_visitante"] == equipo)
        ].copy()

        partidos_equipo = partidos_equipo.sort_values("fecha")

        resultados = []

        for _, partido in partidos_equipo.iterrows():
            if partido["equipo_local"] == equipo:
                puntos_equipo = partido["puntos_local"]
                puntos_rival = partido["puntos_visitante"]
            else:
                puntos_equipo = partido["puntos_visitante"]
                puntos_rival = partido["puntos_local"]

            resultados.append(
                "V" if puntos_equipo > puntos_rival else "D"
            )

        recientes = resultados[-5:]
        victorias_recientes = recientes.count("V")
        derrotas_recientes = recientes.count("D")

        # La racha se calcula empezando por el partido más reciente
        racha = 0
        if resultados:
            ultimo_resultado = resultados[-1]

            for resultado in reversed(resultados):
                if resultado == ultimo_resultado:
                    racha += 1
                else:
                    break

            texto_racha = f"{racha} {'V' if ultimo_resultado == 'V' else 'D'}"
        else:
            texto_racha = "-"

        ultimos.append({
            "equipo": equipo,
            "Últimos 5": " - ".join(reversed(recientes)),
            "Balance últimos 5": (
                f"{victorias_recientes}V - {derrotas_recientes}D"
            ),
            "Racha": texto_racha,
        })

    tabla_forma = pd.DataFrame(ultimos)

    tabla = tabla.merge(
        tabla_forma,
        on="equipo",
        how="left",
    )

    tabla = tabla.sort_values(
        ["% Victorias", "Diferencia", "Puntos_favor"],
        ascending=False,
    ).reset_index(drop=True)

    tabla.insert(0, "Posicion", range(1, len(tabla) + 1))

    return tabla



estadisticas = calcular_estadisticas(partidos)


# --------------------------------------------------
# 4. PESTANAS PRINCIPALES
# --------------------------------------------------

tab_partidos, tab_clasificacion, tab_graficos, tab_comparador, tab_jugadores = st.tabs([
    "🏀 Partidos",
    "🏆 Clasificacion",
    "📊 Graficos",
    "⚔️ Comparador",
    "👤 Jugadores",
])


# --------------------------------------------------
# PESTANA 1: PARTIDOS
# --------------------------------------------------

with tab_partidos:
    st.header("Resultados de los partidos")

    equipos = sorted(
        set(partidos["equipo_local"].dropna())
        | set(partidos["equipo_visitante"].dropna())
    )

    equipo_seleccionado = st.selectbox(
        "Filtrar por equipo",
        ["Todos"] + equipos,
    )

    partidos_filtrados = partidos.copy()

    if equipo_seleccionado != "Todos":
        partidos_filtrados = partidos_filtrados[
            (partidos_filtrados["equipo_local"] == equipo_seleccionado)
            | (
                partidos_filtrados["equipo_visitante"]
                == equipo_seleccionado
            )
        ]

    c1, c2, c3 = st.columns(3)

    c1.metric("Partidos mostrados", len(partidos_filtrados))

    c2.metric(
        "Puntos locales",
        int(partidos_filtrados["puntos_local"].sum()),
    )

    c3.metric(
        "Puntos visitantes",
        int(partidos_filtrados["puntos_visitante"].sum()),
    )

    tabla_partidos = partidos_filtrados[
        [
            "fecha_texto",
            "equipo_local",
            "puntos_local",
            "puntos_visitante",
            "equipo_visitante",
        ]
    ].rename(columns={
        "fecha_texto": "Fecha",
        "equipo_local": "Equipo local",
        "puntos_local": "Puntos local",
        "puntos_visitante": "Puntos visitante",
        "equipo_visitante": "Equipo visitante",
    })

    st.dataframe(
        tabla_partidos,
        width="stretch",
        hide_index=True,
    )

    csv = tabla_partidos.to_csv(index=False).encode("utf-8-sig")

    st.download_button(
        "Descargar partidos en CSV",
        data=csv,
        file_name="partidos_nba.csv",
        mime="text/csv",
    )

    st.divider()
    st.subheader("Comparar dos equipos")

    col1, col2 = st.columns(2)

    with col1:
        equipo_a = st.selectbox(
            "Primer equipo",
            equipos,
            key="equipo_a",
        )

    with col2:
        equipo_b = st.selectbox(
            "Segundo equipo",
            equipos,
            index=min(1, len(equipos) - 1),
            key="equipo_b",
        )

    comparacion = estadisticas[
        estadisticas["equipo"].isin([equipo_a, equipo_b])
    ].set_index("equipo")

    if equipo_a == equipo_b:
        st.info("Selecciona dos equipos diferentes para compararlos.")
    else:
        st.dataframe(
            comparacion[
                [
                    "PJ",
                    "V",
                    "D",
                    "% Victorias",
                    "Media puntos",
                    "Media recibidos",
                    "Diferencia",
                ]
            ],
            width="stretch",
        )


# --------------------------------------------------
# PESTANA 2: CLASIFICACION
# --------------------------------------------------


with tab_clasificacion:
    st.header("Clasificación por equipos")

    st.caption(
        "Estadísticas calculadas con los partidos guardados "
        "de la temporada seleccionada."
    )

    conferencia_seleccionada = st.selectbox(
        "Filtrar por conferencia",
        ["Ambas", "Este", "Oeste"],
    )

    clasificacion = estadisticas.copy()

    if conferencia_seleccionada != "Ambas":
        clasificacion = clasificacion[
            clasificacion["Conferencia"] == conferencia_seleccionada
        ].copy()

    clasificacion = clasificacion.reset_index(drop=True)
    clasificacion["Posicion"] = range(1, len(clasificacion) + 1)

    columnas = [
        "Posicion",
        "equipo",
        "Conferencia",
        "PJ",
        "V",
        "D",
        "% Victorias",
        "Últimos 5",
        "Balance últimos 5",
        "Racha",
        "Media puntos",
        "Media recibidos",
        "Diferencia",
    ]

    st.dataframe(
        clasificacion[columnas],
        width="stretch",
        hide_index=True,
    )

    st.download_button(
        "Descargar clasificación en CSV",
        data=clasificacion.to_csv(index=False).encode("utf-8-sig"),
        file_name="clasificacion_nba.csv",
        mime="text/csv",
    )


# --------------------------------------------------
# PESTANA 3: GRAFICOS
# --------------------------------------------------

with tab_graficos:
    st.header("Graficos y analisis")

    st.subheader("Media de puntos por partido")

    cantidad_equipos = st.slider(
        "Numero de equipos que mostrar",
        min_value=5,
        max_value=min(30, len(estadisticas)),
        value=min(10, len(estadisticas)),
    )

    mejores_anotadores = estadisticas.nlargest(
        cantidad_equipos, "Media puntos"
    ).sort_values("Media puntos")

    fig_puntos = px.bar(
        mejores_anotadores,
        x="Media puntos",
        y="equipo",
        orientation="h",
        title="Equipos con mayor media de puntos",
        labels={
            "Media puntos": "Puntos por partido",
            "equipo": "Equipo",
        },
        hover_data=["PJ", "V", "D", "Media recibidos"],
    )

    st.plotly_chart(fig_puntos, width="stretch")

    st.subheader("Ataque y defensa")

    fig_ataque = px.scatter(
        estadisticas,
        x="Media puntos",
        y="Media recibidos",
        text="equipo",
        hover_data=["PJ", "V", "D", "% Victorias", "Diferencia"],
        title="Puntos anotados frente a puntos recibidos",
        labels={
            "Media puntos": "Media de puntos anotados",
            "Media recibidos": "Media de puntos recibidos",
        },
    )

    fig_ataque.update_traces(textposition="top center")
    st.plotly_chart(fig_ataque, width="stretch")

    st.subheader("Evolucion de un equipo")

    equipo_evolucion = st.selectbox(
        "Selecciona un equipo",
        equipos,
        key="equipo_evolucion",
    )

    evolucion = partidos[
        (partidos["equipo_local"] == equipo_evolucion)
        | (partidos["equipo_visitante"] == equipo_evolucion)
    ].copy()

    evolucion["Puntos del equipo"] = evolucion.apply(
        lambda fila: (
            fila["puntos_local"]
            if fila["equipo_local"] == equipo_evolucion
            else fila["puntos_visitante"]
        ),
        axis=1,
    )

    evolucion["Puntos del rival"] = evolucion.apply(
        lambda fila: (
            fila["puntos_visitante"]
            if fila["equipo_local"] == equipo_evolucion
            else fila["puntos_local"]
        ),
        axis=1,
    )

    evolucion = evolucion.sort_values("fecha")

    if evolucion.empty:
        st.info("No hay partidos disponibles para este equipo.")
    else:
        evolucion_larga = evolucion.melt(
            id_vars=["fecha_texto"],
            value_vars=["Puntos del equipo", "Puntos del rival"],
            var_name="Tipo",
            value_name="Puntos",
        )

        fig_evolucion = px.line(
            evolucion_larga,
            x="fecha_texto",
            y="Puntos",
            color="Tipo",
            markers=True,
            title=f"Evolucion de puntos: {equipo_evolucion}",
            labels={
                "fecha_texto": "Fecha",
                "Puntos": "Puntos",
                "Tipo": "Serie",
            },
        )

        st.plotly_chart(fig_evolucion, width="stretch")

    st.caption(
        "Las estadisticas se calculan exclusivamente con los "
        "partidos almacenados en tu base de datos."
    )




with tab_comparador:
    st.header("⚔️ Comparador de equipos")

    equipos_disponibles = sorted(
        set(partidos["equipo_local"].dropna())
        | set(partidos["equipo_visitante"].dropna())
    )

    if len(equipos_disponibles) < 2:
        st.warning("Necesitas al menos dos equipos para compararlos.")

    else:
        col1, col2 = st.columns(2)

        with col1:
            equipo_a = st.selectbox(
                "Primer equipo",
                equipos_disponibles,
                key="comparador_a",
            )

        with col2:
            equipo_b = st.selectbox(
                "Segundo equipo",
                equipos_disponibles,
                index=1,
                key="comparador_b",
            )

        if equipo_a == equipo_b:
            st.warning("Selecciona dos equipos diferentes.")

        else:
            datos_a = estadisticas[
                estadisticas["equipo"] == equipo_a
            ]

            datos_b = estadisticas[
                estadisticas["equipo"] == equipo_b
            ]

            if not datos_a.empty and not datos_b.empty:
                a = datos_a.iloc[0]
                b = datos_b.iloc[0]

                # 1. Estadisticas generales
                st.subheader("1. Estadísticas de los equipos")

                col_a, col_b = st.columns(2)

                with col_a:
                    st.markdown(f"### {equipo_a}")
                    st.metric("Partidos jugados", int(a["PJ"]))
                    st.metric("Victorias", int(a["V"]))
                    st.metric("Derrotas", int(a["D"]))
                    st.metric(
                        "Media de puntos",
                        round(a["Media puntos"], 1),
                    )
                    st.metric(
                        "Media recibidos",
                        round(a["Media recibidos"], 1),
                    )
                    st.metric(
                        "Diferencia de puntos",
                        int(a["Diferencia"]),
                    )

                with col_b:
                    st.markdown(f"### {equipo_b}")
                    st.metric("Partidos jugados", int(b["PJ"]))
                    st.metric("Victorias", int(b["V"]))
                    st.metric("Derrotas", int(b["D"]))
                    st.metric(
                        "Media de puntos",
                        round(b["Media puntos"], 1),
                    )
                    st.metric(
                        "Media recibidos",
                        round(b["Media recibidos"], 1),
                    )
                    st.metric(
                        "Diferencia de puntos",
                        int(b["Diferencia"]),
                    )

                # 2. Grafico de promedios
                st.divider()
                st.subheader("2. Comparación de puntos por partido")

                import plotly.express as px

                comparacion = pd.DataFrame({
                    "Equipo": [equipo_a, equipo_b],
                    "Puntos anotados": [
                        a["Media puntos"],
                        b["Media puntos"],
                    ],
                    "Puntos recibidos": [
                        a["Media recibidos"],
                        b["Media recibidos"],
                    ],
                })

                comparacion_larga = comparacion.melt(
                    id_vars="Equipo",
                    var_name="Tipo",
                    value_name="Puntos",
                )

                fig = px.bar(
                    comparacion_larga,
                    x="Equipo",
                    y="Puntos",
                    color="Tipo",
                    barmode="group",
                    text_auto=".1f",
                    title="Media de puntos anotados y recibidos",
                    labels={
                        "Equipo": "Equipo",
                        "Puntos": "Puntos por partido",
                        "Tipo": "Estadística",
                    },
                )

                fig.update_layout(
                    legend_title_text="Estadística",
                    xaxis_title="",
                    yaxis_title="Puntos por partido",
                )

                st.plotly_chart(fig, width="stretch")

            # 3. Enfrentamientos directos
            st.divider()
            st.subheader("3. Enfrentamientos directos")

            enfrentamientos = partidos[
                (
                    (partidos["equipo_local"] == equipo_a)
                    & (partidos["equipo_visitante"] == equipo_b)
                )
                |
                (
                    (partidos["equipo_local"] == equipo_b)
                    & (partidos["equipo_visitante"] == equipo_a)
                )
            ].copy()

            if enfrentamientos.empty:
                st.info(
                    "Todavía no hay enfrentamientos directos guardados "
                    "entre estos equipos en la temporada seleccionada."
                )

            else:
                victorias_a = (
                    (
                        (enfrentamientos["equipo_local"] == equipo_a)
                        & (
                            enfrentamientos["puntos_local"]
                            > enfrentamientos["puntos_visitante"]
                        )
                    )
                    |
                    (
                        (enfrentamientos["equipo_visitante"] == equipo_a)
                        & (
                            enfrentamientos["puntos_visitante"]
                            > enfrentamientos["puntos_local"]
                        )
                    )
                ).sum()

                victorias_b = (
                    (
                        (enfrentamientos["equipo_local"] == equipo_b)
                        & (
                            enfrentamientos["puntos_local"]
                            > enfrentamientos["puntos_visitante"]
                        )
                    )
                    |
                    (
                        (enfrentamientos["equipo_visitante"] == equipo_b)
                        & (
                            enfrentamientos["puntos_visitante"]
                            > enfrentamientos["puntos_local"]
                        )
                    )
                ).sum()

                m1, m2, m3 = st.columns(3)
                m1.metric(f"Victorias de {equipo_a}", int(victorias_a))
                m2.metric(f"Victorias de {equipo_b}", int(victorias_b))
                m3.metric("Partidos directos", len(enfrentamientos))

                if victorias_a > victorias_b:
                    st.info(f"Ventaja en victorias: {equipo_a}")
                elif victorias_b > victorias_a:
                    st.info(f"Ventaja en victorias: {equipo_b}")
                else:
                    st.info("Mismo número de victorias.")

                # 4. Grafico de marcadores directos
                st.divider()
                st.subheader("4. Evolución de los enfrentamientos")

                enfrentamientos = enfrentamientos.sort_values("fecha")

                filas_grafico = []

                for _, partido in enfrentamientos.iterrows():
                    filas_grafico.append({
                        "Fecha": partido["fecha_texto"],
                        "Equipo": partido["equipo_local"],
                        "Puntos": partido["puntos_local"],
                    })
                    filas_grafico.append({
                        "Fecha": partido["fecha_texto"],
                        "Equipo": partido["equipo_visitante"],
                        "Puntos": partido["puntos_visitante"],
                    })

                datos_grafico = pd.DataFrame(filas_grafico)

                fig_directos = px.bar(
                    datos_grafico,
                    x="Fecha",
                    y="Puntos",
                    color="Equipo",
                    barmode="group",
                    text="Puntos",
                    title="Marcador de cada enfrentamiento directo",
                    labels={
                        "Fecha": "Fecha del partido",
                        "Puntos": "Puntos anotados",
                        "Equipo": "Equipo",
                    },
                )

                fig_directos.update_layout(
                    xaxis_title="Fecha",
                    yaxis_title="Puntos",
                    legend_title_text="Equipo",
                )

                st.plotly_chart(
                    fig_directos,
                    width="stretch",
                )

                # Tabla de resultados
                tabla_directos = enfrentamientos[
                    [
                        "fecha_texto",
                        "equipo_local",
                        "puntos_local",
                        "puntos_visitante",
                        "equipo_visitante",
                    ]
                ].rename(columns={
                    "fecha_texto": "Fecha",
                    "equipo_local": "Equipo local",
                    "puntos_local": "Puntos local",
                    "puntos_visitante": "Puntos visitante",
                    "equipo_visitante": "Equipo visitante",
                })

                st.dataframe(
                    tabla_directos,
                    width="stretch",
                    hide_index=True,
                )


# --------------------------------------------------
# PESTAÑA 5: JUGADORES
# --------------------------------------------------

@st.cache_data
def cargar_estadisticas_jugadores(temporada):
    """Carga las estadísticas individuales de una temporada."""
    conexion = sqlite3.connect(DATABASE_NAME)
    try:
        consulta = """
            SELECT
                j.player_id,
                j.nombre,
                j.posicion,
                e.game_id,
                p.fecha,
                e.equipo,
                e.temporada,
                e.minutos,
                e.puntos,
                COALESCE(e.rebotes_total, e.rebotes, 0) AS rebotes,
                e.rebotes_ofensivos,
                e.rebotes_defensivos,
                e.asistencias,
                e.robos,
                e.tapones,
                e.perdidas,
                e.faltas,
                COALESCE(e.tiros_campo_anotados, e.tiros_anotados, 0) AS tiros_campo_anotados,
                COALESCE(e.tiros_campo_intentados, e.tiros_intentados, 0) AS tiros_campo_intentados,
                e.triples_anotados,
                e.triples_intentados,
                e.tiros_libres_anotados,
                e.tiros_libres_intentados,
                e.mas_menos,
                p.equipo_local,
                p.equipo_visitante,
                p.puntos_local,
                p.puntos_visitante
            FROM estadisticas_jugador_partido e
            INNER JOIN jugadores j ON j.player_id = e.player_id
            LEFT JOIN partidos p ON p.game_id = e.game_id
            WHERE e.temporada = ?
            ORDER BY p.fecha DESC, j.nombre
        """
        return pd.read_sql_query(consulta, conexion, params=(str(temporada),))
    finally:
        conexion.close()


def normalizar_nombre_equipo(nombre):
    """Normaliza nombres de equipos para comparar nombres completos y apodos."""
    import unicodedata
    if not isinstance(nombre, str):
        return ""
    nombre = unicodedata.normalize("NFKD", nombre).encode("ascii", "ignore").decode("ascii")
    return "".join(caracter.lower() for caracter in nombre if caracter.isalnum())


def encontrar_rival(fila):
    """Intenta identificar al rival aunque la API use el apodo del equipo."""
    local = fila.get("equipo_local")
    visitante = fila.get("equipo_visitante")
    equipo_jugador = fila.get("equipo")
    if not isinstance(local, str) or not isinstance(visitante, str):
        return "No disponible"

    propio = normalizar_nombre_equipo(equipo_jugador)
    norm_local = normalizar_nombre_equipo(local)
    norm_visitante = normalizar_nombre_equipo(visitante)

    # Si el nombre del equipo aparece dentro del nombre completo, se usa la
    # otra franquicia como rival.
    if propio and (propio in norm_local or norm_local in propio):
        return visitante
    if propio and (propio in norm_visitante or norm_visitante in propio):
        return local

    # Apodos habituales devueltos por BoxScoreTraditionalV3.
    apodos = {
        "76ers": "philadelphia76ers", "sixers": "philadelphia76ers",
        "celtics": "bostonceltics", "nets": "brooklynnets",
        "knicks": "newyorkknicks", "raptors": "torontoraptors",
        "bulls": "chicagobulls", "cavaliers": "clevelandcavaliers",
        "cavs": "clevelandcavaliers", "pistons": "detroitpistons",
        "pacers": "indianapacers", "bucks": "milwaukeebucks",
        "hawks": "atlantahawks", "hornets": "charlottehornets",
        "heat": "miamiheat", "magic": "orlandomagic",
        "wizards": "washingtonwizards", "nuggets": "denvernuggets",
        "timberwolves": "minnesotatimberwolves", "wolves": "minnesotatimberwolves",
        "thunder": "oklahomacitythunder", "blazers": "portlandtrailblazers",
        "trailblazers": "portlandtrailblazers", "jazz": "utahjazz",
        "warriors": "goldenstatewarriors", "clippers": "losangelesclippers",
        "lakers": "losangeleslakers", "suns": "phoenixsuns",
        "kings": "sacramentokings", "mavericks": "dallasmavericks",
        "mavs": "dallasmavericks", "rockets": "houstonrockets",
        "grizzlies": "memphisgrizzlies", "pelicans": "neworleanspelicans",
        "spurs": "sanantoniospurs"
    }
    propio_completo = apodos.get(propio, propio)
    if propio_completo and (propio_completo in norm_local or norm_local in propio_completo):
        return visitante
    if propio_completo and (propio_completo in norm_visitante or norm_visitante in propio_completo):
        return local
    return "No identificado"


with tab_jugadores:
    st.header("Estadísticas de jugadores")
    st.caption(
        "Selecciona un jugador para consultar sus estadísticas completas, "
        "sus últimos cinco partidos y el rival de cada encuentro."
    )

    try:
        datos_jugadores = cargar_estadisticas_jugadores(temporada_seleccionada)
    except Exception as error:
        st.error(f"No se pudieron cargar las estadísticas de jugadores: {error}")
        st.info(
            "Comprueba que has ejecutado database.py y "
            "actualizar_estadisticas_jugadores.py."
        )
    else:
        if datos_jugadores.empty:
            st.warning(
                "No hay estadísticas de jugadores para esta temporada. "
                "Ejecuta actualizar_estadisticas_jugadores.py."
            )
        else:
            columnas_numericas = [
                "puntos", "rebotes", "rebotes_ofensivos", "rebotes_defensivos",
                "asistencias", "robos", "tapones", "perdidas", "faltas",
                "tiros_campo_anotados", "tiros_campo_intentados",
                "triples_anotados", "triples_intentados",
                "tiros_libres_anotados", "tiros_libres_intentados", "mas_menos",
                "puntos_local", "puntos_visitante",
            ]
            for columna in columnas_numericas:
                datos_jugadores[columna] = pd.to_numeric(
                    datos_jugadores[columna], errors="coerce"
                )

            datos_jugadores["fecha"] = pd.to_datetime(
                datos_jugadores["fecha"], errors="coerce"
            )
            datos_jugadores["minutos_num"] = pd.to_numeric(
                datos_jugadores["minutos"], errors="coerce"
            ).fillna(0)
            datos_jugadores["rival"] = datos_jugadores.apply(encontrar_rival, axis=1)

            # Los filtros permiten reducir la lista de jugadores.
            col_busqueda, col_equipo, col_posicion = st.columns([2, 1, 1])
            with col_busqueda:
                busqueda_jugador = st.text_input(
                    "Buscar jugador por nombre", placeholder="Ej.: LeBron James"
                )
            equipos_jugadores = sorted(
                datos_jugadores["equipo"].dropna().unique().tolist()
            )
            with col_equipo:
                equipo_jugador = st.selectbox(
                    "Filtrar por equipo",
                    ["Todos"] + equipos_jugadores,
                    key="filtro_equipo_jugadores",
                )
            posiciones = sorted(
                datos_jugadores["posicion"].dropna().astype(str).unique().tolist()
            )
            with col_posicion:
                posicion_jugador = st.selectbox(
                    "Filtrar por posición",
                    ["Todas"] + posiciones,
                    key="filtro_posicion_jugadores",
                )

            lista_filtrada = datos_jugadores.copy()
            if busqueda_jugador.strip():
                lista_filtrada = lista_filtrada[
                    lista_filtrada["nombre"].str.contains(
                        busqueda_jugador.strip(), case=False, na=False
                    )
                ]
            if equipo_jugador != "Todos":
                lista_filtrada = lista_filtrada[
                    lista_filtrada["equipo"] == equipo_jugador
                ]
            if posicion_jugador != "Todas":
                lista_filtrada = lista_filtrada[
                    lista_filtrada["posicion"].astype(str) == posicion_jugador
                ]

            if lista_filtrada.empty:
                st.warning("No hay jugadores que coincidan con esos filtros.")
            else:
                # Resumen amplio de promedios por jugador.
                resumen_jugadores = (
                    lista_filtrada.groupby(
                        ["player_id", "nombre", "posicion"], dropna=False
                    )
                    .agg(
                        Partidos=("game_id", "nunique"),
                        Puntos=("puntos", "mean"),
                        Rebotes=("rebotes", "mean"),
                        Rebotes_ofensivos=("rebotes_ofensivos", "mean"),
                        Rebotes_defensivos=("rebotes_defensivos", "mean"),
                        Asistencias=("asistencias", "mean"),
                        Robos=("robos", "mean"),
                        Tapones=("tapones", "mean"),
                        Perdidas=("perdidas", "mean"),
                        Faltas=("faltas", "mean"),
                        Minutos=("minutos_num", "mean"),
                        Mas_menos=("mas_menos", "mean"),
                    )
                    .reset_index()
                )
                st.subheader("Promedios por jugador")
                st.dataframe(
                    resumen_jugadores.round(1).rename(columns={
                        "player_id": "ID NBA",
                        "nombre": "Jugador",
                        "posicion": "Posición",
                        "Rebotes_ofensivos": "Rebotes ofensivos",
                        "Rebotes_defensivos": "Rebotes defensivos",
                        "Mas_menos": "+/- medio",
                    }),
                    width="stretch",
                    hide_index=True,
                )

                opciones_jugadores = sorted(
                    lista_filtrada["nombre"].dropna().unique().tolist()
                )
                jugador_seleccionado = st.selectbox(
                    "Selecciona un jugador para ver TODAS sus estadísticas",
                    opciones_jugadores,
                    key="jugador_detalle",
                )
                ficha = datos_jugadores[
                    datos_jugadores["nombre"] == jugador_seleccionado
                ].copy()
                ficha = ficha.sort_values("fecha", ascending=False, na_position="last")
                partidos_con_minutos = ficha[ficha["minutos_num"] > 0].copy()
                if partidos_con_minutos.empty:
                    partidos_con_minutos = ficha.copy()

                # Promedios por partido y porcentajes de tiro.
                def media_segura(df, columna):
                    valores = pd.to_numeric(df[columna], errors="coerce").dropna()
                    return float(valores.mean()) if not valores.empty else 0.0

                def porcentaje(anotados, intentados):
                    anotados = pd.to_numeric(anotados, errors="coerce").fillna(0).sum()
                    intentados = pd.to_numeric(intentados, errors="coerce").fillna(0).sum()
                    return (anotados / intentados * 100) if intentados else 0.0

                st.divider()
                st.subheader(f"Ficha completa: {jugador_seleccionado}")
                st.caption(
                    "Los promedios se calculan sobre los partidos registrados. "
                    "Los porcentajes de tiro se calculan con el total de tiros anotados "
                    "dividido entre el total de intentos."
                )

                # Primera fila de métricas principales.
                principales = st.columns(4)
                principales[0].metric("Partidos", int(ficha["game_id"].nunique()))
                principales[1].metric("Puntos por partido", round(media_segura(partidos_con_minutos, "puntos"), 1))
                principales[2].metric("Rebotes por partido", round(media_segura(partidos_con_minutos, "rebotes"), 1))
                principales[3].metric("Asistencias por partido", round(media_segura(partidos_con_minutos, "asistencias"), 1))

                # Todas las estadísticas individuales registradas.
                st.markdown("#### Promedios por partido")
                estadisticas_media = [
                    ("Minutos", "minutos_num", 1),
                    ("Puntos", "puntos", 1),
                    ("Rebotes totales", "rebotes", 1),
                    ("Rebotes ofensivos", "rebotes_ofensivos", 1),
                    ("Rebotes defensivos", "rebotes_defensivos", 1),
                    ("Asistencias", "asistencias", 1),
                    ("Robos", "robos", 1),
                    ("Tapones", "tapones", 1),
                    ("Pérdidas", "perdidas", 1),
                    ("Faltas personales", "faltas", 1),
                    ("+/-", "mas_menos", 1),
                ]
                filas_medias = [
                    {"Estadística": etiqueta, "Promedio": round(media_segura(partidos_con_minutos, columna), decimales)}
                    for etiqueta, columna, decimales in estadisticas_media
                ]
                st.dataframe(pd.DataFrame(filas_medias), width="stretch", hide_index=True)

                st.markdown("#### Tiro: totales y porcentajes")
                tc_anotados = partidos_con_minutos["tiros_campo_anotados"].fillna(0).sum()
                tc_intentados = partidos_con_minutos["tiros_campo_intentados"].fillna(0).sum()
                triples_anotados = partidos_con_minutos["triples_anotados"].fillna(0).sum()
                triples_intentados = partidos_con_minutos["triples_intentados"].fillna(0).sum()
                tl_anotados = partidos_con_minutos["tiros_libres_anotados"].fillna(0).sum()
                tl_intentados = partidos_con_minutos["tiros_libres_intentados"].fillna(0).sum()
                tiro_cols = st.columns(3)
                tiro_cols[0].metric(
                    "Tiros de campo",
                    f"{int(tc_anotados)}/{int(tc_intentados)} ({porcentaje(partidos_con_minutos['tiros_campo_anotados'], partidos_con_minutos['tiros_campo_intentados']):.1f}%)"
                )
                tiro_cols[1].metric(
                    "Triples",
                    f"{int(triples_anotados)}/{int(triples_intentados)} ({porcentaje(partidos_con_minutos['triples_anotados'], partidos_con_minutos['triples_intentados']):.1f}%)"
                )
                tiro_cols[2].metric(
                    "Tiros libres",
                    f"{int(tl_anotados)}/{int(tl_intentados)} ({porcentaje(partidos_con_minutos['tiros_libres_anotados'], partidos_con_minutos['tiros_libres_intentados']):.1f}%)"
                )

                # Últimos cinco partidos, con rival y resultado del equipo.
                st.divider()
                st.subheader("Últimos 5 partidos")
                ultimos_cinco = ficha.drop_duplicates(subset=["game_id"]).head(5).copy()
                if ultimos_cinco.empty:
                    st.info("No hay partidos registrados para este jugador.")
                else:
                    def resultado_equipo(fila):
                        local = fila.get("equipo_local")
                        visitante = fila.get("equipo_visitante")
                        puntos_local = fila.get("puntos_local")
                        puntos_visitante = fila.get("puntos_visitante")
                        rival = fila.get("rival")
                        if pd.isna(puntos_local) or pd.isna(puntos_visitante):
                            return "Marcador no disponible"
                        propio = normalizar_nombre_equipo(fila.get("equipo"))
                        norm_local = normalizar_nombre_equipo(local)
                        norm_visitante = normalizar_nombre_equipo(visitante)
                        apodos = {
                            "76ers": "philadelphia76ers", "sixers": "philadelphia76ers",
                            "celtics": "bostonceltics", "nets": "brooklynnets",
                            "knicks": "newyorkknicks", "raptors": "torontoraptors",
                            "bulls": "chicagobulls", "cavaliers": "clevelandcavaliers",
                            "cavs": "clevelandcavaliers", "pistons": "detroitpistons",
                            "pacers": "indianapacers", "bucks": "milwaukeebucks",
                            "hawks": "atlantahawks", "hornets": "charlottehornets",
                            "heat": "miamiheat", "magic": "orlandomagic",
                            "wizards": "washingtonwizards", "nuggets": "denvernuggets",
                            "timberwolves": "minnesotatimberwolves", "wolves": "minnesotatimberwolves",
                            "thunder": "oklahomacitythunder", "blazers": "portlandtrailblazers",
                            "trailblazers": "portlandtrailblazers", "jazz": "utahjazz",
                            "warriors": "goldenstatewarriors", "clippers": "losangelesclippers",
                            "lakers": "losangeleslakers", "suns": "phoenixsuns",
                            "kings": "sacramentokings", "mavericks": "dallasmavericks",
                            "mavs": "dallasmavericks", "rockets": "houstonrockets",
                            "grizzlies": "memphisgrizzlies", "pelicans": "neworleanspelicans",
                            "spurs": "sanantoniospurs"
                        }
                        propio = apodos.get(propio, propio)
                        if propio and (propio in norm_local or norm_local in propio):
                            return "Victoria" if puntos_local > puntos_visitante else ("Derrota" if puntos_local < puntos_visitante else "Empate")
                        if propio and (propio in norm_visitante or norm_visitante in propio):
                            return "Victoria" if puntos_visitante > puntos_local else ("Derrota" if puntos_visitante < puntos_local else "Empate")
                        return f"{int(puntos_local)}-{int(puntos_visitante)}"

                    ultimos_cinco["Fecha"] = ultimos_cinco["fecha"].dt.strftime("%Y-%m-%d")
                    ultimos_cinco["Resultado"] = ultimos_cinco.apply(resultado_equipo, axis=1)
                    ultimos_cinco["Minutos"] = ultimos_cinco["minutos"].fillna("0")
                    columnas_ultimos = [
                        "Fecha", "rival", "equipo", "Resultado", "Minutos", "puntos",
                        "rebotes", "rebotes_ofensivos", "rebotes_defensivos",
                        "asistencias", "robos", "tapones", "perdidas", "faltas",
                        "tiros_campo_anotados", "tiros_campo_intentados",
                        "triples_anotados", "triples_intentados",
                        "tiros_libres_anotados", "tiros_libres_intentados", "mas_menos",
                    ]
                    tabla_ultimos = ultimos_cinco[columnas_ultimos].rename(columns={
                        "rival": "Contra quién",
                        "equipo": "Equipo del jugador",
                        "puntos": "Puntos",
                        "rebotes": "Rebotes",
                        "rebotes_ofensivos": "Reb. ofensivos",
                        "rebotes_defensivos": "Reb. defensivos",
                        "asistencias": "Asistencias",
                        "robos": "Robos",
                        "tapones": "Tapones",
                        "perdidas": "Pérdidas",
                        "faltas": "Faltas",
                        "tiros_campo_anotados": "TC anotados",
                        "tiros_campo_intentados": "TC intentados",
                        "triples_anotados": "Triples anotados",
                        "triples_intentados": "Triples intentados",
                        "tiros_libres_anotados": "TL anotados",
                        "tiros_libres_intentados": "TL intentados",
                        "mas_menos": "+/-",
                    })
                    st.dataframe(tabla_ultimos, width="stretch", hide_index=True)

                    # Gráficos de barras para comparar visualmente los últimos cinco partidos.
                    st.markdown("#### Rendimiento en los últimos 5 partidos")
                    datos_grafico_5 = ultimos_cinco.sort_values(
                        "fecha", ascending=True, na_position="first"
                    ).copy()
                    datos_grafico_5["Partido"] = datos_grafico_5.apply(
                        lambda fila: (
                            fila["fecha"].strftime("%d/%m")
                            if pd.notna(fila["fecha"]) else str(fila["game_id"])
                        ) + " vs " + str(fila["rival"]),
                        axis=1,
                    )

                    col_grafico_1, col_grafico_2 = st.columns(2)
                    with col_grafico_1:
                        datos_puntos = datos_grafico_5.melt(
                            id_vars=["Partido"],
                            value_vars=["puntos", "rebotes", "asistencias"],
                            var_name="Estadística",
                            value_name="Total",
                        )
                        datos_puntos["Estadística"] = datos_puntos["Estadística"].map({
                            "puntos": "Puntos",
                            "rebotes": "Rebotes",
                            "asistencias": "Asistencias",
                        })
                        fig_barras_rendimiento = px.bar(
                            datos_puntos,
                            x="Partido",
                            y="Total",
                            color="Estadística",
                            barmode="group",
                            text_auto=True,
                            title="Puntos, rebotes y asistencias",
                            labels={"Partido": "Partido", "Total": "Cantidad"},
                        )
                        fig_barras_rendimiento.update_layout(
                            legend_title_text="Estadística",
                            xaxis_tickangle=-30,
                            margin=dict(t=60, b=90),
                        )
                        st.plotly_chart(fig_barras_rendimiento, width="stretch")

                    with col_grafico_2:
                        datos_defensa = datos_grafico_5.melt(
                            id_vars=["Partido"],
                            value_vars=["robos", "tapones", "perdidas"],
                            var_name="Estadística",
                            value_name="Total",
                        )
                        datos_defensa["Estadística"] = datos_defensa["Estadística"].map({
                            "robos": "Robos",
                            "tapones": "Tapones",
                            "perdidas": "Pérdidas",
                        })
                        fig_barras_defensa = px.bar(
                            datos_defensa,
                            x="Partido",
                            y="Total",
                            color="Estadística",
                            barmode="group",
                            text_auto=True,
                            title="Robos, tapones y pérdidas",
                            labels={"Partido": "Partido", "Total": "Cantidad"},
                        )
                        fig_barras_defensa.update_layout(
                            legend_title_text="Estadística",
                            xaxis_tickangle=-30,
                            margin=dict(t=60, b=90),
                        )
                        st.plotly_chart(fig_barras_defensa, width="stretch")

                    st.markdown("#### Acierto en el tiro durante los últimos 5 partidos")
                    tiro_partido = datos_grafico_5.copy()
                    tiro_partido["% Tiros de campo"] = tiro_partido.apply(
                        lambda fila: (
                            fila["tiros_campo_anotados"] / fila["tiros_campo_intentados"] * 100
                            if fila["tiros_campo_intentados"] and fila["tiros_campo_intentados"] > 0
                            else 0
                        ),
                        axis=1,
                    )
                    tiro_partido["% Triples"] = tiro_partido.apply(
                        lambda fila: (
                            fila["triples_anotados"] / fila["triples_intentados"] * 100
                            if fila["triples_intentados"] and fila["triples_intentados"] > 0
                            else 0
                        ),
                        axis=1,
                    )
                    tiro_partido["% Tiros libres"] = tiro_partido.apply(
                        lambda fila: (
                            fila["tiros_libres_anotados"] / fila["tiros_libres_intentados"] * 100
                            if fila["tiros_libres_intentados"] and fila["tiros_libres_intentados"] > 0
                            else 0
                        ),
                        axis=1,
                    )
                    tiros_largo = tiro_partido.melt(
                        id_vars=["Partido"],
                        value_vars=["% Tiros de campo", "% Triples", "% Tiros libres"],
                        var_name="Tipo de tiro",
                        value_name="Acierto (%)",
                    )
                    fig_tiros = px.bar(
                        tiros_largo,
                        x="Partido",
                        y="Acierto (%)",
                        color="Tipo de tiro",
                        barmode="group",
                        range_y=[0, 100],
                        title="Porcentaje de acierto por partido",
                        labels={"Partido": "Partido", "Acierto (%)": "Acierto (%)"},
                    )
                    fig_tiros.update_layout(
                        legend_title_text="Tipo de tiro",
                        xaxis_tickangle=-30,
                        margin=dict(t=60, b=90),
                    )
                    st.plotly_chart(fig_tiros, width="stretch")

                # Gráfico de evolución con puntos, rebotes y asistencias.
                st.subheader("Evolución del jugador")
                grafico_jugador = ficha.dropna(subset=["fecha"]).sort_values("fecha")
                if not grafico_jugador.empty:
                    grafico_largo = grafico_jugador.melt(
                        id_vars="fecha",
                        value_vars=["puntos", "rebotes", "asistencias", "robos", "tapones"],
                        var_name="Estadística",
                        value_name="Valor",
                    )
                    grafico_largo["Estadística"] = grafico_largo["Estadística"].map({
                        "puntos": "Puntos", "rebotes": "Rebotes",
                        "asistencias": "Asistencias", "robos": "Robos",
                        "tapones": "Tapones",
                    })
                    fig_jugador = px.line(
                        grafico_largo, x="fecha", y="Valor", color="Estadística",
                        markers=True, title=f"Rendimiento por partido: {jugador_seleccionado}",
                        labels={"fecha": "Fecha", "Valor": "Cantidad"},
                    )
                    st.plotly_chart(fig_jugador, width="stretch")

                # Histórico completo partido a partido, además de los últimos cinco.
                with st.expander("Ver todos los partidos de la temporada"):
                    historico = ficha.copy()
                    historico["Fecha"] = historico["fecha"].dt.strftime("%Y-%m-%d")
                    columnas_historico = [
                        "Fecha", "rival", "equipo", "minutos", "puntos", "rebotes",
                        "rebotes_ofensivos", "rebotes_defensivos", "asistencias",
                        "robos", "tapones", "perdidas", "faltas",
                        "tiros_campo_anotados", "tiros_campo_intentados",
                        "triples_anotados", "triples_intentados",
                        "tiros_libres_anotados", "tiros_libres_intentados", "mas_menos",
                    ]
                    historico = historico[columnas_historico].rename(columns={
                        "rival": "Contra quién", "equipo": "Equipo",
                        "minutos": "Minutos", "puntos": "Puntos",
                        "rebotes": "Rebotes", "rebotes_ofensivos": "Reb. ofensivos",
                        "rebotes_defensivos": "Reb. defensivos", "asistencias": "Asistencias",
                        "robos": "Robos", "tapones": "Tapones", "perdidas": "Pérdidas",
                        "faltas": "Faltas", "tiros_campo_anotados": "TC anotados",
                        "tiros_campo_intentados": "TC intentados",
                        "triples_anotados": "Triples anotados",
                        "triples_intentados": "Triples intentados",
                        "tiros_libres_anotados": "TL anotados",
                        "tiros_libres_intentados": "TL intentados", "mas_menos": "+/-",
                    })
                    st.dataframe(historico, width="stretch", hide_index=True)
                    st.download_button(
                        "Descargar histórico completo en CSV",
                        data=historico.to_csv(index=False).encode("utf-8-sig"),
                        file_name=f"estadisticas_{jugador_seleccionado.replace(' ', '_')}.csv",
                        mime="text/csv",
                    )
