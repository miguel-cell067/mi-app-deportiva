
import sqlite3
import time
import math

from nba_api.stats.endpoints import boxscoretraditionalv3

DATABASE_NAME = "nba_stats.db"
PAUSA_ENTRE_PARTIDOS = 1.5


def numero(valor):
    """Convierte valores numéricos vacíos o no válidos en cero."""
    try:
        if valor is None:
            return 0
        resultado = float(valor)
        if not math.isfinite(resultado):
            return 0
        return int(resultado)
    except (ValueError, TypeError):
        return 0


def texto(valor):
    """Convierte valores vacíos en una cadena vacía."""
    if valor is None:
        return ""
    resultado = str(valor).strip()
    if resultado.lower() in ("nan", "none"):
        return ""
    return resultado


def convertir_minutos(valor):
    """Convierte '33:45' a minutos decimales."""
    valor = texto(valor)

    if not valor:
        return "0.00"

    try:
        if ":" in valor:
            minutos, segundos = valor.split(":")
            total = int(minutos) + int(segundos) / 60
        else:
            total = float(valor)

        return f"{total:.2f}"
    except (ValueError, TypeError):
        return "0.00"


def guardar_partido(conexion, game_id, temporada):
    respuesta = boxscoretraditionalv3.BoxScoreTraditionalV3(
        game_id=game_id,
        timeout=60,
    )

    jugadores = respuesta.get_data_frames()[0]

    if jugadores.empty:
        raise ValueError("La API no ha devuelto estadísticas.")

    cursor = conexion.cursor()
    guardados = 0

    for _, fila in jugadores.iterrows():
        player_id = texto(fila["personId"])

        if not player_id:
            continue

        nombre = (
            texto(fila["firstName"]) + " " +
            texto(fila["familyName"])
        ).strip()

        posicion = texto(fila.get("position")) or None
        team_id = texto(fila["teamId"])
        equipo = (
            texto(fila.get("teamCity")) + " " +
            texto(fila.get("teamName"))
        ).strip()

        minutos = convertir_minutos(fila.get("minutes"))

        puntos = numero(fila.get("points"))
        rebotes = numero(fila.get("reboundsTotal"))
        rebotes_ofensivos = numero(fila.get("reboundsOffensive"))
        rebotes_defensivos = numero(fila.get("reboundsDefensive"))
        asistencias = numero(fila.get("assists"))
        robos = numero(fila.get("steals"))
        tapones = numero(fila.get("blocks"))
        perdidas = numero(fila.get("turnovers"))
        faltas = numero(fila.get("foulsPersonal"))

        tiros_anotados = numero(fila.get("fieldGoalsMade"))
        tiros_intentados = numero(fila.get("fieldGoalsAttempted"))

        triples_anotados = numero(fila.get("threePointersMade"))
        triples_intentados = numero(fila.get("threePointersAttempted"))

        libres_anotados = numero(fila.get("freeThrowsMade"))
        libres_intentados = numero(fila.get("freeThrowsAttempted"))

        mas_menos = numero(fila.get("plusMinusPoints"))

        cursor.execute(
            """
            INSERT INTO jugadores (
                player_id, nombre, posicion
            )
            VALUES (?, ?, ?)
            ON CONFLICT(player_id) DO UPDATE SET
                nombre = excluded.nombre,
                posicion = COALESCE(
                    excluded.posicion, jugadores.posicion
                )
            """,
            (player_id, nombre, posicion),
        )

        cursor.execute(
            """
            INSERT INTO estadisticas_jugador_partido (
                game_id, player_id, team_id, equipo, temporada,
                minutos, puntos, rebotes, rebotes_ofensivos,
                rebotes_defensivos, asistencias, robos, tapones,
                perdidas, faltas, tiros_anotados, tiros_intentados,
                triples_anotados, triples_intentados,
                tiros_libres_anotados, tiros_libres_intentados,
                mas_menos, rebotes_total,
                tiros_campo_anotados, tiros_campo_intentados
            )
            VALUES (
                ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
                ?, ?, ?, ?, ?, ?, ?, ?, ?, ?
            )
            ON CONFLICT(game_id, player_id) DO UPDATE SET
                team_id = excluded.team_id,
                equipo = excluded.equipo,
                temporada = excluded.temporada,
                minutos = excluded.minutos,
                puntos = excluded.puntos,
                rebotes = excluded.rebotes,
                rebotes_ofensivos = excluded.rebotes_ofensivos,
                rebotes_defensivos = excluded.rebotes_defensivos,
                asistencias = excluded.asistencias,
                robos = excluded.robos,
                tapones = excluded.tapones,
                perdidas = excluded.perdidas,
                faltas = excluded.faltas,
                tiros_anotados = excluded.tiros_anotados,
                tiros_intentados = excluded.tiros_intentados,
                triples_anotados = excluded.triples_anotados,
                triples_intentados = excluded.triples_intentados,
                tiros_libres_anotados = excluded.tiros_libres_anotados,
                tiros_libres_intentados = excluded.tiros_libres_intentados,
                mas_menos = excluded.mas_menos,
                rebotes_total = excluded.rebotes_total,
                tiros_campo_anotados = excluded.tiros_campo_anotados,
                tiros_campo_intentados = excluded.tiros_campo_intentados
            """,
            (
                game_id, player_id, team_id, equipo, temporada,
                minutos, puntos, rebotes, rebotes_ofensivos,
                rebotes_defensivos, asistencias, robos, tapones,
                perdidas, faltas, tiros_anotados, tiros_intentados,
                triples_anotados, triples_intentados,
                libres_anotados, libres_intentados, mas_menos,
                rebotes, tiros_anotados, tiros_intentados,
            ),
        )

        guardados += 1

    conexion.commit()
    return guardados


def actualizar_estadisticas():
    conexion = sqlite3.connect(DATABASE_NAME)

    try:
        cursor = conexion.cursor()

        # Seleccionar los partidos que aún no tienen estadísticas.
        cursor.execute(
            """
            SELECT p.game_id, p.temporada
            FROM partidos p
            WHERE NOT EXISTS (
                SELECT 1
                FROM estadisticas_jugador_partido e
                WHERE e.game_id = p.game_id
            )
            ORDER BY p.fecha
            """
        )

        pendientes = cursor.fetchall()

        print(f"Partidos pendientes: {len(pendientes)}")

        if not pendientes:
            print("No hay partidos pendientes.")
            return

        completados = 0
        errores = []

        for indice, (game_id, temporada) in enumerate(pendientes, start=1):
            print(
                f"\n[{indice}/{len(pendientes)}] "
                f"Procesando partido {game_id}..."
            )

            try:
                jugadores = guardar_partido(
                    conexion,
                    str(game_id),
                    temporada,
                )

                completados += 1
                print(f"Correcto: {jugadores} jugadores procesados.")

            except Exception as error:
                conexion.rollback()
                errores.append((game_id, str(error)))
                print(f"Error en el partido {game_id}: {error}")

            if indice < len(pendientes):
                time.sleep(PAUSA_ENTRE_PARTIDOS)

        cursor = conexion.cursor()

        cursor.execute(
            """
            SELECT COUNT(DISTINCT game_id)
            FROM estadisticas_jugador_partido
            """
        )
        partidos_con_estadisticas = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM partidos")
        total_partidos = cursor.fetchone()[0]

        cursor.execute(
            "SELECT COUNT(*) FROM estadisticas_jugador_partido"
        )
        total_registros = cursor.fetchone()[0]

        print("\n--- RESUMEN ---")
        print(f"Partidos procesados correctamente: {completados}")
        print(f"Partidos con estadísticas: {partidos_con_estadisticas}")
        print(f"Total de partidos: {total_partidos}")
        print(f"Registros individuales guardados: {total_registros}")
        print(f"Partidos con errores: {len(errores)}")

        if errores:
            print("\nPartidos que necesitan revisión:")
            for game_id, detalle in errores:
                print(f"- {game_id}: {detalle}")

    finally:
        conexion.close()


if __name__ == "__main__":
    actualizar_estadisticas()
