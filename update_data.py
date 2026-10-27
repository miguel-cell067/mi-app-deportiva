
import sqlite3
import time
import pandas as pd
import streamlit as st
from nba_api.stats.endpoints import leaguegamefinder

DATABASE_NAME = "nba_stats.db"

# Temporada NBA: 2026-27
TEMPORADA = "2026-27"


def actualizar_partidos():
    print(f"Descargando la temporada {TEMPORADA}...")

    # Consultamos todos los partidos de la temporada regular.
    respuesta = leaguegamefinder.LeagueGameFinder(
        player_or_team_abbreviation="T",
        season_nullable=TEMPORADA,
        season_type_nullable="Regular Season",
        league_id_nullable="00",
        timeout=60,
    )

    datos = respuesta.get_data_frames()[0]

    if datos.empty:
        print("La API no ha devuelto partidos.")
        print("Comprueba que la temporada está disponible.")
        return

    print(f"Filas recibidas de equipos: {len(datos)}")

    # Agrupamos las dos filas de cada partido.
    partidos_nuevos = []

    for game_id, grupo in datos.groupby("GAME_ID"):
        if len(grupo) != 2:
            continue

        local = grupo[
            grupo["MATCHUP"].str.contains("vs.", regex=False, na=False)
        ]
        visitante = grupo[
            grupo["MATCHUP"].str.contains("@", regex=False, na=False)
        ]

        if local.empty or visitante.empty:
            continue

        local = local.iloc[0]
        visitante = visitante.iloc[0]

        # Solo guardamos partidos con marcador final.
        if pd.isna(local["PTS"]) or pd.isna(visitante["PTS"]):
            continue

        partidos_nuevos.append((
            str(game_id),
            str(local["GAME_DATE"]),
            str(local["TEAM_NAME"]),
            str(visitante["TEAM_NAME"]),
            int(local["PTS"]),
            int(visitante["PTS"]),
            "Final",
            TEMPORADA,
        ))

    if not partidos_nuevos:
        print("No se encontraron partidos finalizados.")
        return


    conexion = sqlite3.connect(DATABASE_NAME)

    try:
        conexion.execute(
            "UPDATE partidos SET temporada = ? WHERE temporada IS NULL",
            (TEMPORADA,)
        )

        cursor = conexion.cursor()


        cursor.executemany("""
            INSERT OR IGNORE INTO partidos (
                game_id,
                fecha,
                equipo_local,
                equipo_visitante,
                puntos_local,
                puntos_visitante,
                estado,
                temporada
            )
            VALUES (?, ?, ?, ?, ?, ?, ?,?)
        """, partidos_nuevos)

        conexion.commit()

        print(f"Partidos procesados: {len(partidos_nuevos)}")

        cursor.execute("SELECT COUNT(*) FROM partidos")
        total = cursor.fetchone()[0]

        print(f"Total de partidos en la base de datos: {total}")

    finally:
        conexion.close()

    print("Actualización terminada.")


if __name__ == "__main__":
    actualizar_partidos()
