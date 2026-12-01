
"""
consultas.py

Permite consultar los historicos del Smart Waste IoT
almacenados en la base de datos SQLite.

Incluye consultas de lecturas, eventos y comandos
mediante un menu interactivo en la terminal.

Las fechas se almacenan en UTC y se muestran
en hora de Panama (UTC-5).
"""

import sqlite3
import json
from contextlib import closing

from gateway.base_datos import RUTA_BD


def consultar_lecturas():
    """Consulta y muestra el historico de lecturas.

    No recibe parametros.
    Muestra los registros almacenados en SQLite.
    """

    try:
        with closing(sqlite3.connect(RUTA_BD)) as conexion:

            registros = conexion.execute("""
                SELECT id, dispositivo,
                       datetime(fecha, '-5 hours') AS fecha_panama,
                       llenado, temperatura, presencia, color,
                       alarma, tapa, modo
                FROM lecturas
                ORDER BY fecha DESC, id DESC
            """).fetchall()

        print("\n========== HISTORICO DE LECTURAS ==========")

        if not registros:
            print("No hay lecturas registradas.")
            return

        for registro in registros:

            (
                id_lectura,
                dispositivo,
                fecha,
                llenado,
                temperatura,
                presencia,
                color,
                alarma,
                tapa,
                modo
            ) = registro

            # Mostrar los sensores sin lectura de forma comprensible.
            llenado_texto = (
                f"{llenado} %" if llenado is not None
                else "Sin lectura"
            )

            temperatura_texto = (
                f"{temperatura} C" if temperatura is not None
                else "Sin lectura"
            )

            print(f"\nID: {id_lectura}")
            print(f"Dispositivo: {dispositivo}")
            print(f"Fecha (Panama): {fecha}")
            print(f"Llenado: {llenado_texto}")
            print(f"Temperatura: {temperatura_texto}")
            print(f"Presencia: {'Si' if presencia else 'No'}")
            print(f"Color: {color}")
            print(f"Alarma: {'Encendida' if alarma else 'Apagada'}")
            print(f"Tapa: {'Abierta' if tapa else 'Cerrada'}")
            print(f"Modo: {modo}")
            print("-" * 40)

        print(f"\nTotal de lecturas: {len(registros)}")

    except sqlite3.Error as error:
        print(f"Error al consultar lecturas: {error}")


def consultar_eventos():
    """Consulta y muestra el historico de eventos.

    No recibe parametros.
    Muestra los eventos almacenados en SQLite.
    """

    try:
        with closing(sqlite3.connect(RUTA_BD)) as conexion:

            registros = conexion.execute("""
                SELECT id, dispositivo,
                       datetime(fecha, '-5 hours') AS fecha_panama,
                       tipo, detalle
                FROM eventos
                ORDER BY fecha DESC, id DESC
            """).fetchall()

        print("\n========== HISTORICO DE EVENTOS ==========")

        if not registros:
            print("No hay eventos registrados.")
            return

        for registro in registros:

            (
                id_evento,
                dispositivo,
                fecha,
                tipo,
                detalle
            ) = registro

            print(f"\nID: {id_evento}")
            print(f"Dispositivo: {dispositivo}")
            print(f"Fecha (Panama): {fecha}")
            print(f"Tipo: {tipo}")
            print(f"Detalle: {detalle}")
            print("-" * 40)

        print(f"\nTotal de eventos: {len(registros)}")

    except sqlite3.Error as error:
        print(f"Error al consultar eventos: {error}")


def consultar_comandos():
    """Consulta y muestra el historico de comandos.

    No recibe parametros.
    Muestra los comandos almacenados en SQLite.
    """

    try:
        with closing(sqlite3.connect(RUTA_BD)) as conexion:

            registros = conexion.execute("""
                SELECT id, dispositivo,
                       datetime(fecha, '-5 hours') AS fecha_panama,
                       accion, valor, resultado, motivo
                FROM comandos
                ORDER BY fecha DESC, id DESC
            """).fetchall()

        print("\n========== HISTORICO DE COMANDOS ==========")

        if not registros:
            print("No hay comandos registrados.")
            return

        for registro in registros:

            (
                id_comando,
                dispositivo,
                fecha,
                accion,
                valor,
                resultado,
                motivo
            ) = registro

            # Recuperar el valor original almacenado como JSON.
            valor_original = json.loads(valor)

            print(f"\nID: {id_comando}")
            print(f"Dispositivo: {dispositivo}")
            print(f"Fecha (Panama): {fecha}")
            print(f"Accion: {accion}")
            print(f"Valor: {valor_original}")
            print(f"Resultado: {resultado}")
            print(f"Motivo: {motivo if motivo else 'No aplica'}")
            print("-" * 40)

        print(f"\nTotal de comandos: {len(registros)}")

    except sqlite3.Error as error:
        print(f"Error al consultar comandos: {error}")

    except json.JSONDecodeError as error:
        print(f"Error al interpretar el valor del comando: {error}")


def mostrar_menu():
    """Permite seleccionar una consulta de historicos.

    No recibe parametros.
    Ejecuta la consulta seleccionada por el usuario.
    """

    while True:

        print("\n====================================")
        print("         SMART WASTE IoT")
        print("       CONSULTA DE HISTORICOS")
        print("====================================")
        print("1. Consultar lecturas")
        print("2. Consultar eventos")
        print("3. Consultar comandos")
        print("4. Salir")

        opcion = input("\nSeleccione una opcion: ").strip()

        if opcion == "1":
            consultar_lecturas()

        elif opcion == "2":
            consultar_eventos()

        elif opcion == "3":
            consultar_comandos()

        elif opcion == "4":
            print("Saliendo del menu de consultas.")
            break

        else:
            print("Opcion invalida. Intente nuevamente.")


if __name__ == "__main__":
    mostrar_menu()
