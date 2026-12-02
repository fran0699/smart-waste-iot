
"""
main.py

Gateway MQTT del Smart Waste IoT.

Se conecta al broker EMQX para recibir mensajes de la
Raspberry Pi Pico W, validarlos y almacenarlos en SQLite.

Tambien se conecta con Adafruit IO para mostrar lecturas
en el dashboard y reenviar ordenes de control hacia la placa.
"""

import json
from datetime import datetime, timezone, timedelta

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

# Zona horaria de Panama (UTC-5).
ZONA_PANAMA = timezone(timedelta(hours=-5))

# Separador para los bloques de la consola.
SEPARADOR = "=" * 45


def fecha_panama(timestamp):
    """Recibe un timestamp Unix y retorna la fecha en hora de Panama."""

    fecha = datetime.fromtimestamp(timestamp, tz=ZONA_PANAMA)

    return fecha.strftime("%Y-%m-%d %H:%M:%S")


def mostrar_lectura(datos):
    """Muestra los datos de una lectura validada en la consola."""

    llenado = datos["llenado"]
    temperatura = datos["temperatura"]

    if llenado is None:
        llenado = "Sin lectura"
    else:
        llenado = f"{llenado} %"

    if temperatura is None:
        temperatura = "Sin lectura"
    else:
        temperatura = f"{temperatura} C"

    presencia = "Si" if datos["presencia"] else "No"
    alarma = "Encendida" if datos["alarma"] else "Apagada"
    tapa = "Abierta" if datos["tapa"] else "Cerrada"

    print(
        "\n========== LECTURA RECIBIDA ==========\n"
        f"Dispositivo: {datos['dispositivo']}\n"
        f"Fecha (Panama): {fecha_panama(datos['timestamp'])}\n"
        f"Llenado: {llenado}\n"
        f"Temperatura: {temperatura}\n"
        f"Presencia: {presencia}\n"
        f"Color: {datos['color']}\n"
        f"Alarma: {alarma}\n"
        f"Tapa: {tapa}\n"
        f"Modo: {datos['modo']}\n"
    )


def mostrar_evento(datos):
    """Muestra los datos de un evento validado en la consola."""

    print(
        "\n========== EVENTO RECIBIDO ==========\n"
        f"Dispositivo: {datos['dispositivo']}\n"
        f"Fecha (Panama): {fecha_panama(datos['timestamp'])}\n"
        f"Tipo: {datos['tipo']}\n"
        f"Detalle: {datos['detalle']}\n"
    )


def mostrar_comando(datos):
    """Muestra la respuesta de un comando recibido desde la placa."""

    motivo = datos["motivo"] or "No aplica"

    print(
        "\n======= RESPUESTA DE COMANDO =======\n"
        f"Dispositivo: {datos['dispositivo']}\n"
        f"Fecha (Panama): {fecha_panama(datos['timestamp'])}\n"
        f"Accion: {datos['accion']}\n"
        f"Valor: {datos['valor']}\n"
        f"Resultado: {datos['resultado']}\n"
        f"Motivo: {motivo}\n"
    )


def mostrar_orden_control(accion, valor):
    """Muestra una orden recibida desde el dashboard."""

    print(
        "\n========= ORDEN DESDE NUBE =========\n"
        f"Accion: {accion}\n"
        f"Valor: {valor}\n"
    )


def on_connect(cliente, userdata, flags, reason_code, properties):
    """Recibe el resultado de la conexion MQTT.
    Suscribe el gateway a los topicos si la conexion es exitosa.
    """

    if reason_code == 0:
        cliente.subscribe(TOPICO_LECTURAS)
        cliente.subscribe(TOPICO_EVENTOS)
        cliente.subscribe(TOPICO_COMANDOS)

        print(
            "\n========== CONEXION EMQX ==========\n"
            "Estado: Conectado\n"
            "Topicos suscritos:\n"
            f" - {TOPICO_LECTURAS}\n"
            f" - {TOPICO_EVENTOS}\n"
            f" - {TOPICO_COMANDOS}\n"
            f"{SEPARADOR}"
        )

    else:
        print(f"Error de conexion MQTT: {reason_code}")


def on_message(cliente, userdata, mensaje):
    """Recibe y convierte los mensajes MQTT a objetos de Python."""

    topico = mensaje.topic

    try:
        contenido = mensaje.payload.decode("utf-8")
        datos = json.loads(contenido)

    except UnicodeDecodeError:
        print(f"\nTopico: {topico}")
        print("Error: no se pudo decodificar el mensaje.")
        return

    except json.JSONDecodeError:
        print(f"\nTopico: {topico}")
        print("Error: el mensaje no tiene un formato JSON valido.")
        return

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

        mostrar_lectura(datos)

        if not guardar_lectura(datos):
            print("SQLite: No se pudo almacenar la lectura.")
            print(SEPARADOR)
            return False

        print("SQLite: Lectura almacenada correctamente.")

        # Enviar a la nube despues de almacenar en SQLite.
        cantidad = nube.enviar_lectura(datos)

        if cantidad > 0:
            print(f"Adafruit IO: {cantidad} datos aceptados por MQTT.")

        elif not nube.hay_conexion():
            print("Adafruit IO: Sin conexion.")

        else:
            print("Adafruit IO: Sin nuevas publicaciones.")

        print(SEPARADOR)

        return True

    elif topico == TOPICO_EVENTOS:

        if not validar_evento(datos):
            print("Evento descartado por validacion.")
            return False

        mostrar_evento(datos)

        guardado = guardar_evento(datos)

        if guardado:
            print("SQLite: Evento almacenado correctamente.")
        else:
            print("SQLite: No se pudo almacenar el evento.")

        print(SEPARADOR)

        return guardado

    elif topico == TOPICO_COMANDOS:

        if not validar_comando(datos):
            print("Comando descartado por validacion.")
            return False

        mostrar_comando(datos)

        guardado = guardar_comando(datos)

        if guardado:
            print("SQLite: Comando almacenado correctamente.")
        else:
            print("SQLite: No se pudo almacenar el comando.")

        print(SEPARADOR)

        return guardado

    else:
        print(f"Error: topico desconocido: {topico}")
        return False


def iniciar_gateway():
    """Inicializa SQLite y las conexiones con EMQX y Adafruit IO."""

    global cliente_emqx

    print(
        f"\n{SEPARADOR}\n"
        "          SMART WASTE IoT\n"
        "             GATEWAY MQTT\n"
        f"{SEPARADOR}"
    )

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
        print("\n========== CIERRE DEL GATEWAY ==========")
        print("Gateway detenido por el usuario.")

    except OSError as error:
        print(f"Error de conexion MQTT: {error}")

    finally:
        nube.desconectar()
        cliente_emqx.disconnect()
        print(SEPARADOR)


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

    return True


def al_recibir_comando(accion, valor):
    """Recibe una orden de Adafruit IO y la publica hacia la placa.

    Recibe la accion y el valor traducidos por nube.py.
    Retorna True si la publicacion es aceptada o False si falla.
    """

    mostrar_orden_control(accion, valor)

    publicado = publicar_orden_control(cliente_emqx, accion, valor)

    if publicado:
        print("EMQX: Orden aceptada para publicacion.")
    else:
        print("EMQX: No se pudo publicar la orden.")

    print(SEPARADOR)

    return publicado


if __name__ == "__main__":
    iniciar_gateway()
