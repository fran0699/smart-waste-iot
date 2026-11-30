"""
base_datos.py

Gestiona la base de datos SQLite del proyecto Smart Waste IoT.
Inicializa las tablas desde crear_tablas.sql y almacena los
mensajes MQTT recibidos por el gateway.
"""

import sqlite3
import json
from pathlib import Path
from datetime import datetime, timezone
from contextlib import closing

from gateway.config import RUTA_BASE_DATOS


# Obtener la carpeta principal del proyecto
RUTA_PROYECTO = Path(__file__).resolve().parent.parent

# Obtener la carpeta del gateway
RUTA_GATEWAY = Path(__file__).resolve().parent

# Ubicación del script SQL
RUTA_SQL = RUTA_PROYECTO / "sql" / "crear_tablas.sql"

# Ubicación de la base de datos
RUTA_BD = Path(RUTA_BASE_DATOS)

if not RUTA_BD.is_absolute():
    RUTA_BD = RUTA_GATEWAY / RUTA_BD


def inicializar_base_datos():
    """Crea las tablas de SQLite y devuelve True si tiene éxito."""

    try:
        with open(RUTA_SQL, "r", encoding="utf-8") as archivo:
            instrucciones_sql = archivo.read()

        with closing(sqlite3.connect(RUTA_BD)) as conexion:
            with conexion:
                conexion.executescript(instrucciones_sql)

        print("Base de datos inicializada correctamente.")
        return True

    except (sqlite3.Error, OSError) as error:
        print(f"Error al inicializar la base de datos: {error}")
        return False


def convertir_fecha(timestamp):
    """Recibe un timestamp Unix y devuelve una fecha en texto UTC."""

    fecha = datetime.fromtimestamp(timestamp, tz=timezone.utc)

    return fecha.strftime("%Y-%m-%d %H:%M:%S")


def guardar_lectura(datos):
    """Recibe un diccionario de lectura y devuelve True si se guarda."""

    try:
        fecha = convertir_fecha(datos["timestamp"])

        with closing(sqlite3.connect(RUTA_BD)) as conexion:
            with conexion:
                conexion.execute(
                    """
                    INSERT INTO lecturas (
                        dispositivo, fecha, llenado, temperatura,
                        presencia, color, alarma, tapa, modo
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        datos["dispositivo"],
                        fecha,
                        datos["llenado"],
                        datos["temperatura"],
                        datos["presencia"],
                        datos["color"],
                        datos["alarma"],
                        datos["tapa"],
                        datos["modo"]
                    )
                )

        print("Lectura guardada correctamente.")
        return True

    except (sqlite3.Error, KeyError, ValueError, TypeError,
            OverflowError, OSError) as error:
        print(f"Error al guardar lectura: {error}")
        return False


def guardar_evento(datos):
    """Recibe un diccionario de evento y devuelve True si se guarda."""

    try:
        fecha = convertir_fecha(datos["timestamp"])

        with closing(sqlite3.connect(RUTA_BD)) as conexion:
            with conexion:
                conexion.execute(
                    """
                    INSERT INTO eventos (
                        dispositivo, fecha, tipo, detalle
                    )
                    VALUES (?, ?, ?, ?)
                    """,
                    (
                        datos["dispositivo"],
                        fecha,
                        datos["tipo"],
                        datos["detalle"]
                    )
                )

        print("Evento guardado correctamente.")
        return True

    except (sqlite3.Error, KeyError, ValueError, TypeError,
            OverflowError, OSError) as error:
        print(f"Error al guardar evento: {error}")
        return False


def guardar_comando(datos):
    """Recibe un diccionario de comando y devuelve True si se guarda."""

    try:
        fecha = convertir_fecha(datos["timestamp"])

        with closing(sqlite3.connect(RUTA_BD)) as conexion:
            with conexion:
                conexion.execute(
                    """
                    INSERT INTO comandos (
                        dispositivo, fecha, accion,
                        valor, resultado, motivo
                    )
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        datos["dispositivo"],
                        fecha,
                        datos["accion"],
                        json.dumps(datos["valor"]),
                        datos["resultado"],
                        datos["motivo"]
                    )
                )

        print("Comando guardado correctamente.")
        return True

    except (sqlite3.Error, KeyError, ValueError, TypeError,
            OverflowError, OSError) as error:
        print(f"Error al guardar comando: {error}")
        return False


if __name__ == "__main__":
    inicializar_base_datos()