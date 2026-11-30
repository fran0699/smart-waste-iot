"""
Gestión no bloqueante de la conexión Wi-Fi y sincronización de hora UTC por NTP.

Se conecta con placa/config.py para leer credenciales y tiempos de espera,
y es utilizado por placa/conexion_mqtt.py y placa/main.py.
"""

import network
import time
import ntptime
import config

# Enfriamiento interno ante fallos de NTP para no saturar la red ni el bucle
ESPERA_REINTENTO_NTP_MS = 10000

# Estado interno de conectividad y reloj
_wlan = None
estado_wifi = "desconectado"
inicio_estado_ms = 0
hora_sincronizada = False
ultimo_intento_ntp_ms = None


def _obtener_wlan():
    """
    Devuelve la instancia única de la interfaz Wi-Fi en modo estación.
    No recibe parámetros. Devuelve un objeto network.WLAN.
    """
    global _wlan
    if _wlan is None:
        _wlan = network.WLAN(network.STA_IF)
    return _wlan


def iniciar_conexion_wifi():
    """
    Inicia un intento de conexión Wi-Fi sin bloquear el bucle principal.
    No recibe parámetros. Devuelve True si ya está conectado o False si inició el intento.
    """
    global estado_wifi, inicio_estado_ms

    wlan = _obtener_wlan()
    wlan.active(True)

    if wlan.isconnected():
        if estado_wifi != "conectado":
            estado_wifi = "conectado"
            print("Wi-Fi conectado. IP:", wlan.ifconfig()[0])
        return True

    print("Conectando a Wi-Fi:", config.WIFI_SSID)
    inicio_estado_ms = time.ticks_ms()

    try:
        wlan.connect(config.WIFI_SSID, config.WIFI_CLAVE)
        estado_wifi = "conectando"
    except OSError as error:
        print("Error al iniciar conexión Wi-Fi:", error)
        estado_wifi = "espera"

    return False


def wifi_conectado():
    """
    Verifica si el enlace Wi-Fi sigue activo y actualiza el estado si cayó.
    No recibe parámetros. Devuelve True si hay conexión Wi-Fi o False si no la hay.
    """
    global estado_wifi

    wlan = _obtener_wlan()
    activo = wlan.active() and wlan.isconnected()
    if not activo and estado_wifi == "conectado":
        print("Conexión Wi-Fi perdida.")
        estado_wifi = "desconectado"
    return activo


def _abortar_intento_wifi(wlan):
    """
    Detiene un intento de conexión Wi-Fi vencido y activa el enfriamiento.
    Recibe el objeto WLAN. No devuelve ningún valor.
    """
    global estado_wifi, inicio_estado_ms

    print("Tiempo de espera agotado al conectar a Wi-Fi.")
    try:
        wlan.disconnect()
    except OSError:
        # En algunos firmwares disconnect() falla si nunca completó asociación
        pass
    estado_wifi = "espera"
    inicio_estado_ms = time.ticks_ms()


def actualizar_wifi():
    """
    Avanza un paso la máquina de estados Wi-Fi sin bloquear la placa.
    No recibe parámetros. Devuelve True si está conectado o False si sigue intentando.
    """
    global estado_wifi

    wlan = _obtener_wlan()
    if wlan.active() and wlan.isconnected():
        if estado_wifi != "conectado":
            estado_wifi = "conectado"
            print("Wi-Fi conectado. IP:", wlan.ifconfig()[0])
        return True

    if estado_wifi == "conectado":
        print("Conexión Wi-Fi perdida.")
        estado_wifi = "desconectado"

    if estado_wifi == "desconectado":
        return iniciar_conexion_wifi()

    transcurrido_ms = time.ticks_diff(time.ticks_ms(), inicio_estado_ms)
    limite_ms = config.WIFI_TIMEOUT_S * 1000

    if estado_wifi == "conectando" and transcurrido_ms >= limite_ms:
        _abortar_intento_wifi(wlan)
    elif estado_wifi == "espera" and transcurrido_ms >= limite_ms:
        iniciar_conexion_wifi()

    return False


def sincronizar_hora_ntp(forzar=False):
    """
    Sincroniza el reloj interno en UTC mediante NTP respetando enfriamiento.
    Recibe forzar (bool) para omitir la espera entre intentos. Devuelve True o False.
    """
    global hora_sincronizada, ultimo_intento_ntp_ms

    if hora_sincronizada and not forzar:
        return True

    if not wifi_conectado():
        return False

    ahora_ms = time.ticks_ms()
    if not forzar and ultimo_intento_ntp_ms is not None:
        transcurrido_ms = time.ticks_diff(ahora_ms, ultimo_intento_ntp_ms)
        if transcurrido_ms < ESPERA_REINTENTO_NTP_MS:
            return False

    ultimo_intento_ntp_ms = ahora_ms
    try:
        ntptime.timeout = config.NTP_TIMEOUT_S
        ntptime.settime()
        hora_sincronizada = True
        print("Hora UTC sincronizada por NTP.")
        return True
    except OSError as error:
        # Si NTP falla, la placa sigue operando con reloj relativo hasta reintentar
        print("No se pudo sincronizar NTP:", error)
        return False


def obtener_timestamp():
    """
    Devuelve la hora actual en segundos desde 1970 (UTC) si NTP ya sincronizó.
    No recibe parámetros. Devuelve un entero UTC o None si aún no hay hora válida.
    """
    if not hora_sincronizada:
        return None

    segundos = int(time.time())
    # Corrige firmwares de MicroPython cuya época inicia en el año 2000
    if time.gmtime(0)[0] == 2000 or segundos < config.SEGUNDOS_ENTRE_1970_Y_2000:
        segundos = segundos + config.SEGUNDOS_ENTRE_1970_Y_2000
    return segundos


def obtener_ticks_ms():
    """
    Devuelve la marca de tiempo monotónica en milisegundos del encendido actual.
    No recibe parámetros. Devuelve un entero en milisegundos.
    """
    return time.ticks_ms()


def reconstruir_timestamp(ticks_captura_ms):
    """
    Calcula el timestamp UTC original de una lectura previa a la sincronización NTP.
    Recibe ticks_captura_ms (int). Devuelve un entero UTC o None si falta NTP.
    """
    if not hora_sincronizada or ticks_captura_ms is None:
        return None

    ahora_utc = obtener_timestamp()
    if ahora_utc is None:
        return None

    diferencia_ms = time.ticks_diff(time.ticks_ms(), ticks_captura_ms)
    if diferencia_ms < 0:
        diferencia_ms = 0
    return ahora_utc - (diferencia_ms // 1000)