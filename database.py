
import sqlite3

DATABASE_NAME = "nba_stats.db"


def crear_base_datos():
    """Crea y actualiza las tablas de la aplicación NBA."""

    conexion = sqlite3.connect(DATABASE_NAME)

    try:
        # 1. Crear la tabla de partidos si todavía no existe.
        conexion.execute("""
            CREATE TABLE IF NOT EXISTS partidos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                game_id TEXT UNIQUE NOT NULL,
                fecha TEXT,
                equipo_local TEXT,
                equipo_visitante TEXT,
                puntos_local INTEGER,
                puntos_visitante INTEGER,
                estado TEXT
            )
        """)

        # 2. Comprobar si la tabla partidos tiene la columna temporada.
        columnas_partidos = [
            fila[1]
            for fila in conexion.execute(
                "PRAGMA table_info(partidos)"
            ).fetchall()
        ]

        if "temporada" not in columnas_partidos:
            conexion.execute(
                "ALTER TABLE partidos ADD COLUMN temporada TEXT"
            )

        # 3. Crear la tabla de jugadores.
        # player_id será el identificador único de cada jugador.
        conexion.execute("""
            CREATE TABLE IF NOT EXISTS jugadores (
                player_id TEXT PRIMARY KEY,
                nombre TEXT NOT NULL,
                posicion TEXT,
                altura TEXT,
                peso TEXT
            )
        """)

        # 4. Crear la tabla con las estadísticas de cada jugador
        # en cada partido.
        conexion.execute("""
            CREATE TABLE IF NOT EXISTS estadisticas_jugador_partido (
                id INTEGER PRIMARY KEY AUTOINCREMENT,

                game_id TEXT NOT NULL,
                player_id TEXT NOT NULL,

                team_id TEXT,
                equipo TEXT,
                temporada TEXT,

                minutos TEXT,
                puntos INTEGER DEFAULT 0,
                rebotes INTEGER DEFAULT 0,
                rebotes_ofensivos INTEGER DEFAULT 0,
                rebotes_defensivos INTEGER DEFAULT 0,
                asistencias INTEGER DEFAULT 0,
                robos INTEGER DEFAULT 0,
                tapones INTEGER DEFAULT 0,
                perdidas INTEGER DEFAULT 0,
                faltas INTEGER DEFAULT 0,

                tiros_anotados INTEGER DEFAULT 0,
                tiros_intentados INTEGER DEFAULT 0,
                triples_anotados INTEGER DEFAULT 0,
                triples_intentados INTEGER DEFAULT 0,
                tiros_libres_anotados INTEGER DEFAULT 0,
                tiros_libres_intentados INTEGER DEFAULT 0,

                mas_menos INTEGER,

                UNIQUE (game_id, player_id),

                FOREIGN KEY (game_id)
                    REFERENCES partidos(game_id),

                FOREIGN KEY (player_id)
                    REFERENCES jugadores(player_id)
            )
        """)

        conexion.commit()

        print("Base de datos preparada correctamente.")
        print("Columna temporada comprobada.")
        print("Tabla de jugadores preparada.")
        print("Tabla de estadísticas por partido preparada.")

    except Exception:
        conexion.rollback()
        raise

    finally:
        conexion.close()


if __name__ == "__main__":
    crear_base_datos()


import sqlite3


def ampliar_tabla_estadisticas():
    conexion = sqlite3.connect("nba_stats.db")

    columnas_nuevas = {
        "rebotes_total": "INTEGER",
        "tiros_campo_anotados": "INTEGER",
        "tiros_campo_intentados": "INTEGER",
    }

    try:
        cursor = conexion.cursor()

        cursor.execute(
            "PRAGMA table_info(estadisticas_jugador_partido)"
        )
        columnas_existentes = {
            fila[1] for fila in cursor.fetchall()
        }

        for nombre, tipo in columnas_nuevas.items():
            if nombre not in columnas_existentes:
                cursor.execute(
                    f"""
                    ALTER TABLE estadisticas_jugador_partido
                    ADD COLUMN {nombre} {tipo}
                    """
                )
                print(f"Columna añadida: {nombre}")

        # Copiar los rebotes totales que ya existan.
        cursor.execute(
            """
            UPDATE estadisticas_jugador_partido
            SET rebotes_total = rebotes
            WHERE rebotes_total IS NULL
            """
        )

        # En la tabla antigua, tiros_anotados e intentados
        # representaban los tiros de campo.
        cursor.execute(
            """
            UPDATE estadisticas_jugador_partido
            SET tiros_campo_anotados = tiros_anotados
            WHERE tiros_campo_anotados IS NULL
            """
        )

        cursor.execute(
            """
            UPDATE estadisticas_jugador_partido
            SET tiros_campo_intentados = tiros_intentados
            WHERE tiros_campo_intentados IS NULL
            """
        )

        conexion.commit()
        print("Tabla de estadísticas ampliada correctamente.")

    except Exception:
        conexion.rollback()
        raise

    finally:
        conexion.close()


if __name__ == "__main__":
    ampliar_tabla_estadisticas()
