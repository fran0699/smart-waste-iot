"""
Cliente MQTT para publicar lecturas, eventos y respuestas, y validar órdenes.

Se conecta con placa/config.py, placa/red.py y placa/umqttsimple.py,
y es utilizado por placa/main.py para comunicarse con broker.emqx.io.
"""

import json
import machine
import urandom
from umqttsimple import MQTTClient, MQTTException
import config
import red

KEEPALIVE_MQTT_S = 60


def generar_client_id():
    """
    Construye un identificador único de sesión MQTT conforme al contrato.
    No recibe parámetros. Devuelve un string con formato contenedor_<id>_<aleatorio>.
    """
    id_placa = ""
    for byte in machine.unique_id():
        id_placa = id_placa + "{:02x}".format(byte)
    aleatorio = urandom.getrandbits(16)
    return "contenedor_" + id_placa + "_" + str(aleatorio)


def _aplicar_timeout_socket(cliente):
    """
    Aplica el timeout contractual al socket TCP del cliente MQTT.
    Recibe cliente (MQTTClient). No devuelve ningún valor.
    """
    if cliente is not None and cliente.sock is not None:
        cliente.sock.settimeout(config.MQTT_TIMEOUT_S)


def desconectar_mqtt(cliente):
    """
    Cierra de forma segura la conexión y el socket del cliente MQTT.
    Recibe cliente (MQTTClient o None). No devuelve ningún valor.
    """
    if cliente is None:
        return
    try:
        if cliente.sock is not None:
            cliente.disconnect()
    except OSError:
        # Si el enlace ya cayó, se fuerza el cierre local para no fugar sockets
        try:
            if cliente.sock is not None:
                cliente.sock.close()
        except OSError:
            pass
    cliente.sock = None


def conectar_mqtt(callback_mensajes):
    """
    Conecta al broker EMQX con timeout y se suscribe al tópico /control.
    Recibe callback_mensajes (callable). Devuelve el MQTTClient conectado o None.
    """
    client_id = generar_client_id()
    cliente = MQTTClient(
        client_id,
        config.MQTT_BROKER,
        port=config.MQTT_PUERTO,
        keepalive=KEEPALIVE_MQTT_S
    )
    cliente.set_callback(callback_mensajes)

    try:
        cliente.connect(timeout=config.MQTT_TIMEOUT_S)
        _aplicar_timeout_socket(cliente)
        cliente.subscribe(config.TOPICO_CONTROL.encode("utf-8"))
        # subscribe() usa wait_msg(), que quita el timeout del socket
        _aplicar_timeout_socket(cliente)
        print("MQTT conectado como:", client_id)
        print("Suscrito a:", config.TOPICO_CONTROL)
        return cliente
    except (OSError, MQTTException) as error:
        print("Error al conectar a MQTT:", error)
        desconectar_mqtt(cliente)
        return None


def publicar_json(cliente, topico, diccionario):
    """
    Serializa un diccionario a JSON y lo publica con protección de timeout.
    Recibe cliente (MQTTClient), topico (str) y diccionario (dict). Devuelve bool.
    """
    if cliente is None or cliente.sock is None:
        return False

    try:
        mensaje = json.dumps(diccionario)
        # check_msg() deja el socket en modo bloqueante sin límite; se restaura aquí
        _aplicar_timeout_socket(cliente)
        cliente.publish(topico.encode("utf-8"), mensaje.encode("utf-8"), qos=0)
        return True
    except (OSError, ValueError) as error:
        print("Error al publicar en", topico, ":", error)
        return False


def publicar_lectura(cliente, lectura):
    """
    Publica una lectura de sensores y actuadores en el tópico /lecturas.
    Recibe cliente (MQTTClient) y lectura (dict). Devuelve True si se envió o False.
    """
    if lectura.get("timestamp") is None:
        print("Publicación omitida: lectura sin timestamp UTC.")
        return False

    datos_envio = lectura
    if "_ticks_ms" in lectura:
        datos_envio = {}
        for clave in lectura:
            if clave != "_ticks_ms":
                datos_envio[clave] = lectura[clave]

    return publicar_json(cliente, config.TOPICO_LECTURAS, datos_envio)


def publicar_evento(cliente, tipo_evento, detalle_texto):
    """
    Arma y publica un evento (regla_automatica o reconexion) en /eventos.
    Recibe cliente, tipo_evento (str) y detalle_texto (str). Devuelve bool.
    """
    timestamp = red.obtener_timestamp()
    if timestamp is None:
        print("Evento omitido: reloj NTP aún no sincronizado.")
        return False

    evento = {
        "dispositivo": config.DISPOSITIVO,
        "timestamp": timestamp,
        "tipo": tipo_evento,
        "detalle": detalle_texto
    }
    return publicar_json(cliente, config.TOPICO_EVENTOS, evento)


def publicar_respuesta_comando(cliente, accion, valor, resultado, motivo):
    """
    Publica el resultado de una orden en /comandos sin incluir nunca el token.
    Recibe cliente, accion, valor, resultado (str) y motivo (str). Devuelve bool.
    """
    timestamp = red.obtener_timestamp()
    if timestamp is None:
        if red.sincronizar_hora_ntp(forzar=True):
            timestamp = red.obtener_timestamp()
    if timestamp is None:
        # Último recurso para no omitir la confirmación contractual en /comandos
        timestamp = 0

    respuesta = {
        "dispositivo": config.DISPOSITIVO,
        "timestamp": timestamp,
        "accion": accion,
        "valor": valor,
        "resultado": resultado,
        "motivo": motivo
    }
    return publicar_json(cliente, config.TOPICO_COMANDOS, respuesta)


def revisar_mensajes(cliente):
    """
    Consulta sin bloquear si llegaron órdenes en el tópico /control.
    Recibe cliente (MQTTClient). Devuelve True si el enlace sigue sano o False si cayó.
    """
    if cliente is None or cliente.sock is None:
        return False

    try:
        cliente.check_msg()
        return True
    except (OSError, MQTTException) as error:
        print("Fallo al revisar mensajes MQTT:", error)
        return False


def validar_comando_recibido(mensaje_bytes):
    """
    Valida formato JSON, token de seguridad, acción y tipo de valor de una orden.
    Recibe mensaje_bytes (bytes). Devuelve dict con valido, accion, valor y motivo.
    """
    try:
        texto = mensaje_bytes.decode("utf-8")
        datos = json.loads(texto)
    except (ValueError, TypeError):
        return {
            "valido": False,
            "accion": "",
            "valor": None,
            "motivo": "mensaje no es JSON"
        }

    if not isinstance(datos, dict):
        return {
            "valido": False,
            "accion": "",
            "valor": None,
            "motivo": "mensaje no es JSON"
        }

    accion = datos.get("accion", "")
    valor = datos.get("valor", None)

    if datos.get("auth_token") != config.TOKEN:
        return {
            "valido": False,
            "accion": accion,
            "valor": valor,
            "motivo": "token invalido"
        }

    if accion == "tapa" and type(valor) is bool:
        return {"valido": True, "accion": accion, "valor": valor, "motivo": ""}

    if accion == "alarma" and type(valor) is bool:
        return {"valido": True, "accion": accion, "valor": valor, "motivo": ""}

    if accion == "modo" and valor in ("auto", "manual"):
        return {"valido": True, "accion": accion, "valor": valor, "motivo": ""}

    return {
        "valido": False,
        "accion": accion,
        "valor": valor,
        "motivo": "accion desconocida"
    }