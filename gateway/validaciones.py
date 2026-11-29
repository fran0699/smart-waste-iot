"""
validaciones.py

Valida los mensajes MQTT recibidos por el gateway
antes de almacenarlos en SQLite.
"""

import math
from datetime import datetime, timezone


def validar_campos(datos, campos_obligatorios):
    """Recibe un diccionario y sus campos requeridos.
    Devuelve True si contiene todos los campos obligatorios.
    """

    if not isinstance(datos, dict):
        print("Error: el mensaje debe ser un diccionario.")
        return False

    for campo in campos_obligatorios:

        if campo not in datos:
            print(f"Error: falta el campo '{campo}'.")
            return False

    return True

def validar_datos_comunes(datos):
    """Recibe un diccionario y valida el dispositivo y timestamp.
    Devuelve True si ambos campos son validos.
    """

    if not validar_campos(datos, ["dispositivo", "timestamp"]):
        return False

    if not isinstance(datos["dispositivo"], str):
        print("Error: dispositivo debe ser texto.")
        return False

    if datos["dispositivo"] != "contenedor01":
        print("Error: dispositivo desconocido.")
        return False

    if type(datos["timestamp"]) is not int:
        print("Error: timestamp debe ser un entero.")
        return False

    if datos["timestamp"] <= 0:
        print("Error: timestamp debe ser mayor que cero.")
        return False

    # Comprobar que el timestamp pueda convertirse a fecha.
    try:
        datetime.fromtimestamp(
            datos["timestamp"],
            tz=timezone.utc
        )
    except (ValueError, OverflowError, OSError):
        print("Error: timestamp fuera del rango permitido.")
        return False

    return True

def validar_tipos_lectura(datos):
    """Recibe un diccionario de lectura.
    Devuelve True si contiene los campos y tipos requeridos.
    """

    campos_obligatorios = [
        "dispositivo",
        "timestamp",
        "llenado",
        "temperatura",
        "presencia",
        "color",
        "alarma",
        "tapa",
        "modo"
    ]

    if not validar_campos(datos, campos_obligatorios):
        return False

    if not validar_datos_comunes(datos):
        return False

    if datos["llenado"] is not None:
        if type(datos["llenado"]) is not int:
            print("Error: llenado debe ser un entero o None.")
            return False

    if datos["temperatura"] is not None:
        if type(datos["temperatura"]) not in (int, float):
            print("Error: temperatura debe ser numerica o None.")
            return False

    if not isinstance(datos["presencia"], bool):
        print("Error: presencia debe ser booleano.")
        return False

    if not isinstance(datos["color"], str):
        print("Error: color debe ser texto.")
        return False

    if not isinstance(datos["alarma"], bool):
        print("Error: alarma debe ser booleano.")
        return False

    if not isinstance(datos["tapa"], bool):
        print("Error: tapa debe ser booleano.")
        return False

    if not isinstance(datos["modo"], str):
        print("Error: modo debe ser texto.")
        return False

    return True

def validar_valores_lectura(datos):
    """Recibe un diccionario de lectura.
    Devuelve True si sus tipos y valores son válidos.
    """

    if not validar_tipos_lectura(datos):
        return False

    if datos["llenado"] is not None:
        if not 0 <= datos["llenado"] <= 100:
            print("Error: llenado fuera del rango de 0 a 100.")
            return False

    if datos["temperatura"] is not None:
        try:
            if not math.isfinite(datos["temperatura"]):
                print("Error: temperatura debe ser un numero finito.")
                return False
        except OverflowError:
            print("Error: temperatura demasiado grande.")
            return False

    if datos["color"] not in ("verde", "amarillo", "rojo"):
        print("Error: color no permitido.")
        return False

    if datos["modo"] not in ("auto", "manual"):
        print("Error: modo no permitido.")
        return False

    return True

def validar_evento(datos):
    """Recibe un diccionario de evento.
    Devuelve True si sus campos, tipos y valores son validos.
    """

    campos_obligatorios = [
        "dispositivo",
        "timestamp",
        "tipo",
        "detalle"
    ]

    if not validar_campos(datos, campos_obligatorios):
        return False

    if not validar_datos_comunes(datos):
        return False

    if not isinstance(datos["tipo"], str):
        print("Error: tipo debe ser texto.")
        return False

    if datos["tipo"] not in ("regla_automatica", "reconexion"):
        print("Error: tipo de evento no permitido.")
        return False

    if not isinstance(datos["detalle"], str):
        print("Error: detalle debe ser texto.")
        return False

    return True


def validar_comando(datos):
    """Recibe un diccionario de resultado de comando.
    Devuelve True si sus campos, tipos y valores son validos.
    """

    campos_obligatorios = [
        "dispositivo",
        "timestamp",
        "accion",
        "valor",
        "resultado",
        "motivo"
    ]

    if not validar_campos(datos, campos_obligatorios):
        return False

    if not validar_datos_comunes(datos):
        return False

    if not isinstance(datos["accion"], str):
        print("Error: accion debe ser texto.")
        return False

    if not isinstance(datos["resultado"], str):
        print("Error: resultado debe ser texto.")
        return False

    if datos["resultado"] not in ("ejecutado", "rechazado"):
        print("Error: resultado no permitido.")
        return False

    if not isinstance(datos["motivo"], str):
        print("Error: motivo debe ser texto.")
        return False

    # Un comando rechazado puede contener una accion
    # desconocida o un valor incorrecto.
    if datos["resultado"] == "rechazado":

        if not datos["motivo"].strip():
            print("Error: comando rechazado debe tener un motivo.")
            return False

        return True

    # Validar las acciones de los comandos ejecutados.
    if datos["accion"] not in ("tapa", "alarma", "modo"):
        print("Error: accion no permitida.")
        return False

    if datos["accion"] in ("tapa", "alarma"):
        if not isinstance(datos["valor"], bool):
            print("Error: valor debe ser booleano.")
            return False

    if datos["accion"] == "modo":
        if datos["valor"] not in ("auto", "manual"):
            print("Error: modo no permitido.")
            return False

    if datos["motivo"] != "":
        print("Error: comando ejecutado debe tener motivo vacio.")
        return False

    return True

def validar_orden_control(accion, valor):
    """Valida una orden de control antes de enviarla a la placa.

    Recibe la accion y el valor de la orden.
    Retorna True si es valida o False si es incorrecta.
    """

    if not isinstance(accion, str):
        print("Error: accion debe ser texto.")
        return False

    if accion not in ("tapa", "alarma", "modo"):
        print("Error: accion de control desconocida.")
        return False

    if accion in ("tapa", "alarma"):

        if type(valor) is not bool:
            print("Error: tapa y alarma requieren un booleano.")
            return False

    elif accion == "modo":

        if not isinstance(valor, str):
            print("Error: modo debe ser texto.")
            return False

        if valor not in ("auto", "manual"):
            print("Error: modo de control invalido.")
            return False

    return True
    