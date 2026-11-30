
"""
main.py

Gateway MQTT del Smart Waste IoT.

Se conecta al broker EMQX para recibir mensajes de la
Raspberry Pi Pico W, validarlos y almacenarlos en SQLite.

Tambien se conecta con Adafruit IO para mostrar lecturas
en el dashboard y reenviar ordenes de control hacia la placa.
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

from gateway import nube


# Cliente MQTT compartido con la funcion que recibe
# las ordenes de control desde Adafruit IO.
cliente_emqx = None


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
    Envia las lecturas almacenadas a Adafruit IO.
    Retorna True si se almacenan correctamente o False si ocurre un error.
    """

    if topico == TOPICO_LECTURAS:

        if not validar_valores_lectura(datos):
            print("Lectura descartada por validacion.")
            return False

        if not guardar_lectura(datos):
            return False

        # Enviar a la nube despues de almacenar en SQLite.
        cantidad = nube.enviar_lectura(datos)

        if cantidad > 0:
            print(f"Nube: lectura enviada ({cantidad} datos).")

        return True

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
    """Inicializa SQLite y las conexiones con EMQX y Adafruit IO."""

    global cliente_emqx

    print("Iniciando Gateway Smart Waste IoT...")

    if not inicializar_base_datos():
        print("No se pudo inicializar la base de datos.")
        return

    cliente_emqx = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)

    cliente_emqx.on_connect = on_connect
    cliente_emqx.on_message = on_message

    try:
        print(f"Conectando a EMQX: {MQTT_BROKER}:{MQTT_PUERTO}")

        cliente_emqx.connect(MQTT_BROKER, MQTT_PUERTO, 60)

        # La conexion con la nube es independiente de EMQX.
        try:
            nube.conectar(al_recibir_comando)

        except (RuntimeError, OSError, ValueError, AttributeError) as error:
            print(f"Error al iniciar Adafruit IO: {error}")
            print("El gateway continuara funcionando sin la nube.")

        cliente_emqx.loop_forever()

    except KeyboardInterrupt:
        print("\nGateway detenido por el usuario.")

    except OSError as error:
        print(f"Error de conexion MQTT: {error}")

    finally:
        nube.desconectar()
        cliente_emqx.disconnect()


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

    if cliente is None or not cliente.is_connected():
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


def al_recibir_comando(accion, valor):
    """Recibe una orden de Adafruit IO y la publica hacia la placa.

    Recibe la accion y el valor traducidos por nube.py.
    Retorna True si la publicacion es aceptada o False si falla.
    """

    print(f"Nube: orden del dashboard -> {accion} = {valor}")

    return publicar_orden_control(cliente_emqx, accion, valor)


if __name__ == "__main__":
    iniciar_gateway()
