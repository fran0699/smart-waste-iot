"""
Coordinador principal del Contenedor Inteligente en la Raspberry Pi Pico W.

Conecta los módulos de hardware de Francisco (sensores, actuadores y reglas)
con los módulos de red, almacenamiento offline y MQTT de José, atendiendo
el Timer de 5 s, la interrupción del PIR y las órdenes del dashboard.
"""

import time
from machine import Pin, Timer
import config
import red
import almacenamiento
import conexion_mqtt
import sensores
import actuadores
import reglas

# Enfriamiento entre intentos fallidos de MQTT para no frenar el bucle local
ESPERA_REINTENTO_MQTT_MS = 5000
PAUSA_BUCLE_MS = 100
PAUSA_REENVIO_MS = 100

# Estado global mínimo del coordinador
modo_operacion = "auto"
cliente_mqtt = None
estaba_desconectado = False
numero_ciclo = 0
ultimo_intento_mqtt_ms = None

# Banderas ligeras para comunicar interrupciones y callbacks al bucle principal
lectura_timer_pendiente = False
lectura_pir_pendiente = False
lectura_orden_pendiente = False
ultimo_disparo_pir_ms = 0


def callback_timer(temporizador):
    """
    ISR del Timer periódico que solicita una lectura cada 5 segundos.
    Recibe temporizador (Timer). No devuelve nada ni ejecuta red o flash.
    """
    global lectura_timer_pendiente
    lectura_timer_pendiente = True


def callback_pir(pin):
    """
    ISR del PIR con filtro de rebotes que solicita una lectura al cambiar.
    Recibe pin (Pin). No devuelve nada para mantener la interrupción instantánea.
    """
    global lectura_pir_pendiente, ultimo_disparo_pir_ms

    ahora_ms = time.ticks_ms()
    if time.ticks_diff(ahora_ms, ultimo_disparo_pir_ms) >= config.REBOTE_PIR_MS:
        ultimo_disparo_pir_ms = ahora_ms
        lectura_pir_pendiente = True


def _marcar_desconexion_mqtt():
    """
    Cierra el cliente MQTT actual y marca el enlace como desconectado.
    No recibe parámetros. No devuelve ningún valor.
    """
    global cliente_mqtt, estaba_desconectado

    if cliente_mqtt is not None:
        conexion_mqtt.desconectar_mqtt(cliente_mqtt)
        cliente_mqtt = None
    estaba_desconectado = True


def ejecutar_accion_validada(accion, valor):
    """
    Aplica una orden ya validada sobre los actuadores o el modo de operación.
    Recibe accion (str) y valor (bool o str). No devuelve ningún valor.
    """
    global modo_operacion

    if accion == "tapa":
        actuadores.cambiar_tapa(valor)
        modo_operacion = "manual"
    elif accion == "alarma":
        actuadores.cambiar_alarma(valor)
        modo_operacion = "manual"
    elif accion == "modo":
        modo_operacion = valor


def al_recibir_control(topico_bytes, mensaje_bytes):
    """
    Procesa los mensajes recibidos en /control y publica respuesta en /comandos.
    Recibe topico_bytes y mensaje_bytes desde umqttsimple. No devuelve nada.
    """
    global lectura_orden_pendiente

    validacion = conexion_mqtt.validar_comando_recibido(mensaje_bytes)
    accion = validacion["accion"]
    valor = validacion["valor"]
    motivo = validacion["motivo"]

    if validacion["valido"]:
        ejecutar_accion_validada(accion, valor)
        resultado = "ejecutado"
        # Dispara lectura en el siguiente giro del bucle para refrescar el dashboard
        lectura_orden_pendiente = True
    else:
        resultado = "rechazado"

    conexion_mqtt.publicar_respuesta_comando(
        cliente_mqtt, accion, valor, resultado, motivo
    )

    print("\n========== Orden recibida ==========")
    if accion == "":
        print(f"Mensaje invalido -> {resultado} ({motivo})")
    elif motivo:
        print(f"{accion} = {valor} -> {resultado} ({motivo})")
    else:
        print(f"{accion} = {valor} -> {resultado}")


def reenviar_pendientes_y_notificar():
    """
    Reenvía las lecturas guardadas en orden cronológico y publica evento reconexion.
    No recibe parámetros. Devuelve True si vació la cola o False si falló el envío.
    """
    if cliente_mqtt is None or not red.hora_sincronizada:
        return False

    almacenamiento.resolver_timestamps_pendientes(red.reconstruir_timestamp)
    pendientes = almacenamiento.cargar_lecturas_pendientes()
    cantidad = len(pendientes)

    # Si no había lecturas acumuladas, no se emite evento de reconexión vacío
    if cantidad == 0:
        return True

    for indice in range(cantidad):
        lectura = pendientes[indice]
        enviado = conexion_mqtt.publicar_lectura(cliente_mqtt, lectura)
        if not enviado:
            # Guarda solo el remanente para evitar duplicados y pérdida de datos
            restantes = pendientes[indice:]
            almacenamiento.reemplazar_pendientes(restantes)
            print("Reenvío interrumpido; quedan", len(restantes), "lecturas pendientes.")
            return False
        time.sleep_ms(PAUSA_REENVIO_MS)

    almacenamiento.limpiar_lecturas_pendientes()
    detalle = "Se reenviaron " + str(cantidad) + " lecturas guardadas"
    conexion_mqtt.publicar_evento(cliente_mqtt, "reconexion", detalle)
    print("Reconexión completada:", detalle)
    return True


def _intentar_conectar_mqtt():
    """
    Intenta conectar al broker MQTT respetando el enfriamiento entre reintentos.
    No recibe parámetros. Devuelve True si quedó conectado o False si falló/espera.
    """
    global cliente_mqtt, ultimo_intento_mqtt_ms, estaba_desconectado

    ahora_ms = time.ticks_ms()
    if ultimo_intento_mqtt_ms is not None:
        transcurrido_ms = time.ticks_diff(ahora_ms, ultimo_intento_mqtt_ms)
        if transcurrido_ms < ESPERA_REINTENTO_MQTT_MS:
            return False

    ultimo_intento_mqtt_ms = ahora_ms
    cliente_mqtt = conexion_mqtt.conectar_mqtt(al_recibir_control)
    if cliente_mqtt is None:
        estaba_desconectado = True
        return False

    return True


def gestionar_conectividad():
    """
    Mantiene Wi-Fi, NTP, MQTT y el reenvío offline sin bloquear las tareas locales.
    No recibe parámetros. No devuelve ningún valor.
    """
    global estaba_desconectado

    if not red.actualizar_wifi():
        _marcar_desconexion_mqtt()
        return

    if not red.hora_sincronizada:
        red.sincronizar_hora_ntp()

    if red.hora_sincronizada and almacenamiento.hay_pendientes():
        almacenamiento.resolver_timestamps_pendientes(red.reconstruir_timestamp)

    if cliente_mqtt is None:
        if not _intentar_conectar_mqtt():
            return

    if red.hora_sincronizada and (estaba_desconectado or almacenamiento.hay_pendientes()):
        if reenviar_pendientes_y_notificar():
            estaba_desconectado = False
        else:
            _marcar_desconexion_mqtt()


def construir_lectura(datos_sensores, estado_actual):
    """
    Arma el diccionario contractual de /lecturas con timestamp UTC o marca relativa.
    Recibe datos_sensores (dict) y estado_actual (dict). Devuelve el dict de lectura.
    """
    timestamp = red.obtener_timestamp()
    lectura = {
        "dispositivo": config.DISPOSITIVO,
        "timestamp": timestamp,
        "llenado": datos_sensores["llenado"],
        "temperatura": datos_sensores["temperatura"],
        "presencia": datos_sensores["presencia"],
        "color": estado_actual["color"],
        "alarma": estado_actual["alarma"],
        "tapa": estado_actual["tapa"],
        "modo": modo_operacion
    }
    if timestamp is None:
        # Permite reconstruir la hora UTC real cuando NTP sincronice por primera vez
        lectura["_ticks_ms"] = red.obtener_ticks_ms()
    return lectura


def mostrar_ciclo(origen, lectura, eventos_reglas):
    """
    Imprime en consola el bloque estructurado de cada ciclo de lectura.
    Recibe origen (str), lectura (dict) y eventos_reglas (list[str]). No devuelve nada.
    """
    if lectura["llenado"] is None:
        llenado_texto = "sin dato"
    else:
        llenado_texto = f"{lectura['llenado']} %"

    if lectura["temperatura"] is None:
        temp_texto = "sin dato"
    else:
        temp_texto = f"{lectura['temperatura']} C"

    presencia_texto = "SI" if lectura["presencia"] else "NO"
    alarma_texto = "ENCENDIDA" if lectura["alarma"] else "apagada"
    tapa_texto = "ABIERTA" if lectura["tapa"] else "cerrada"

    print(f"\n========== Ciclo {numero_ciclo} ({origen}) | modo {lectura['modo']} ==========")
    print(f"Llenado: {llenado_texto} | Temperatura: {temp_texto} | Presencia: {presencia_texto}")
    print(f"Color: {lectura['color']} | Alarma: {alarma_texto} | Tapa: {tapa_texto}")
    for texto_evento in eventos_reglas:
        print(f"Regla: {texto_evento}")


def _publicar_ciclo_online(lectura, eventos_reglas):
    """
    Intenta enviar la lectura actual y sus eventos respetando el orden cronológico.
    Recibe lectura (dict) y eventos_reglas (list[str]). Devuelve True si se publicó.
    """
    global estaba_desconectado

    if cliente_mqtt is None or not red.hora_sincronizada:
        return False

    # Vacía primero la cola offline para nunca enviar lecturas fuera de orden
    if almacenamiento.hay_pendientes():
        if not reenviar_pendientes_y_notificar():
            _marcar_desconexion_mqtt()
            return False
        estaba_desconectado = False

    if not conexion_mqtt.publicar_lectura(cliente_mqtt, lectura):
        _marcar_desconexion_mqtt()
        return False

    print("Envio: lectura publicada en EMQX")
    for texto_evento in eventos_reglas:
        if not conexion_mqtt.publicar_evento(cliente_mqtt, "regla_automatica", texto_evento):
            _marcar_desconexion_mqtt()
            break
    return True


def procesar_ciclo_lectura(origen):
    """
    Lee sensores, aplica reglas en ambos modos, muestra consola y publica o guarda.
    Recibe origen (str): 'Timer', 'PIR' u 'Orden'. No devuelve ningún valor.
    """
    global numero_ciclo

    numero_ciclo = numero_ciclo + 1
    datos_sensores = sensores.leer_sensores()

    # Contrato §5 y §6: aplicar_reglas se llama en ambos modos (LED siempre actúa)
    eventos_reglas = reglas.aplicar_reglas(datos_sensores, modo_operacion)
    estado_actual = actuadores.estado_actuadores()

    lectura = construir_lectura(datos_sensores, estado_actual)
    mostrar_ciclo(origen, lectura, eventos_reglas)

    if _publicar_ciclo_online(lectura, eventos_reglas):
        return

    almacenamiento.guardar_lectura_pendiente(lectura)


def _atender_eventos_pendientes():
    """
    Despacha una solicitud de lectura pendiente priorizando PIR, Orden y Timer.
    No recibe parámetros. No devuelve ningún valor.
    """
    global lectura_pir_pendiente, lectura_orden_pendiente, lectura_timer_pendiente

    if lectura_pir_pendiente:
        lectura_pir_pendiente = False
        procesar_ciclo_lectura("PIR")
    elif lectura_orden_pendiente:
        lectura_orden_pendiente = False
        procesar_ciclo_lectura("Orden")
    elif lectura_timer_pendiente:
        lectura_timer_pendiente = False
        procesar_ciclo_lectura("Timer")


def iniciar():
    """
    Inicializa almacenamiento, interrupción PIR, Timer, Wi-Fi y bucle de eventos.
    No recibe parámetros. Ejecuta el coordinador indefinidamente.
    """
    global ultimo_disparo_pir_ms

    almacenamiento.inicializar_almacenamiento()

    # Permite atender un movimiento inmediato justo al encender la placa
    ultimo_disparo_pir_ms = time.ticks_add(time.ticks_ms(), -config.REBOTE_PIR_MS)
    sensores.pir.irq(
        trigger=Pin.IRQ_RISING | Pin.IRQ_FALLING,
        handler=callback_pir
    )

    temporizador = Timer(-1)
    temporizador.init(
        period=config.INTERVALO_LECTURA_MS,
        mode=Timer.PERIODIC,
        callback=callback_timer
    )

    # Wi-Fi arranca de forma no bloqueante para que el contenedor funcione desde t=0
    red.iniciar_conexion_wifi()

    while True:
        _atender_eventos_pendientes()

        if cliente_mqtt is not None:
            if not conexion_mqtt.revisar_mensajes(cliente_mqtt):
                _marcar_desconexion_mqtt()

        gestionar_conectividad()
        time.sleep_ms(PAUSA_BUCLE_MS)


if __name__ == "__main__":
    iniciar()