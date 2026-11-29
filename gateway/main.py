"""
main.py

Gateway MQTT del Smart Waste IoT.

Se conecta al broker EMQX para recibir mensajes de la
Raspberry Pi Pico W, validarlos y almacenarlos en SQLite.

Tambien permitira la integracion con Adafruit IO.
"""

import json
import paho.mqtt.client as mqtt

from gateway.config import (
    MQTT_BROKER,
    MQTT_PUERTO,
    TOPICO_LECTURAS,
    TOPICO_EVENTOS,
    TOPICO_COMANDOS,
    TOPICO_CONTROL,
    TOKEN
)

from gateway.base_datos import (
    inicializar_base_datos,
    guardar_lectura,
    guardar_evento,
    guardar_comando
)

from gateway.validaciones import (
    validar_valores_lectura,
    validar_evento,
    validar_comando,
    validar_orden_control
)

def on_connect(cliente, userdata, flags, reason_code, properties):
    """Recibe el resultado de la conexion MQTT.
    Suscribe el gateway a los topicos si la conexion es exitosa.
    """

    if reason_code == 0:
        print("Gateway conectado correctamente a EMQX.")

        cliente.subscribe(TOPICO_LECTURAS)
        cliente.subscribe(TOPICO_EVENTOS)
        cliente.subscribe(TOPICO_COMANDOS)

        print(f"Suscrito a: {TOPICO_LECTURAS}")
        print(f"Suscrito a: {TOPICO_EVENTOS}")
        print(f"Suscrito a: {TOPICO_COMANDOS}")

    else:
        print(f"Error de conexion MQTT: {reason_code}")

def on_message(cliente, userdata, mensaje):
    """Recibe y convierte los mensajes MQTT a objetos de Python."""

    topico = mensaje.topic

    print(f"\nMensaje recibido en: {topico}")

    try:
        contenido = mensaje.payload.decode("utf-8")
        datos = json.loads(contenido)

    except UnicodeDecodeError:
        print("Error: no se pudo decodificar el mensaje.")
        return

    except json.JSONDecodeError:
        print("Error: el mensaje no tiene un formato JSON valido.")
        return

    print(f"Datos recibidos: {datos}")

    procesar_mensaje(topico, datos)

def procesar_mensaje(topico, datos):
    """Valida y almacena los datos segun el topico MQTT.
    Retorna True si se almacenan correctamente o False si ocurre un error.
    """

    if topico == TOPICO_LECTURAS:

        if not validar_valores_lectura(datos):
            print("Lectura descartada por validacion.")
            return False

        return guardar_lectura(datos)

    elif topico == TOPICO_EVENTOS:

        if not validar_evento(datos):
            print("Evento descartado por validacion.")
            return False

        return guardar_evento(datos)

    elif topico == TOPICO_COMANDOS:

        if not validar_comando(datos):
            print("Comando descartado por validacion.")
            return False

        return guardar_comando(datos)

    else:
        print(f"Error: topico desconocido: {topico}")
        return False

def iniciar_gateway():
    """Inicializa SQLite y mantiene el gateway conectado a EMQX."""

    print("Iniciando Gateway Smart Waste IoT...")

    if not inicializar_base_datos():
        print("No se pudo inicializar la base de datos.")
        return

    cliente = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)

    cliente.on_connect = on_connect
    cliente.on_message = on_message

    try:
        print(f"Conectando a EMQX: {MQTT_BROKER}:{MQTT_PUERTO}")

        cliente.connect(MQTT_BROKER, MQTT_PUERTO, 60)

        cliente.loop_forever()

    except KeyboardInterrupt:
        print("\nGateway detenido por el usuario.")

    except OSError as error:
        print(f"Error de conexion MQTT: {error}")

    finally:
        cliente.disconnect()

def construir_orden_control(accion, valor):
    """Construye el mensaje JSON de una orden de control.

    Recibe la accion y el valor de la orden.
    Retorna el mensaje JSON o None si la orden es invalida.
    """

    if not validar_orden_control(accion, valor):
        print("Orden de control descartada.")
        return None

    orden = {
        "auth_token": TOKEN,
        "accion": accion,
        "valor": valor
    }

    return json.dumps(orden)

def publicar_orden_control(cliente, accion, valor):
    """Publica una orden de control en EMQX.

    Recibe el cliente MQTT, la accion y el valor.
    Retorna True si la publicacion es aceptada por el cliente
    MQTT o False si ocurre un error.
    """

    mensaje = construir_orden_control(accion, valor)

    if mensaje is None:
        return False

    if not cliente.is_connected():
        print("Error: el cliente EMQX no esta conectado.")
        return False

    resultado = cliente.publish(
        TOPICO_CONTROL,
        mensaje,
        qos=1,
        retain=False
    )

    if resultado.rc != mqtt.MQTT_ERR_SUCCESS:
        print(f"Error al publicar orden: {resultado.rc}")
        return False

    print(f"Orden enviada al cliente MQTT: {accion} = {valor}")

    return True

if __name__ == "__main__":
    iniciar_gateway()
