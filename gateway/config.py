"""
Configuración del gateway (Python en la PC).

Valores compartidos con la placa (broker, tópicos y token), ruta de la base
de datos y feeds de Adafruit IO. Vienen del contrato: docs/contrato.md.
Las claves de Adafruit IO NO van aquí: van en secretos.py, que no se sube.
"""

# --- MQTT (los mismos valores que placa/config.py) ---
MQTT_BROKER = "broker.emqx.io"
MQTT_PUERTO = 1883

TOPICO_BASE = "utp/fisc/ds8/fran0699/contenedor"
TOPICO_LECTURAS = TOPICO_BASE + "/lecturas"
TOPICO_EVENTOS = TOPICO_BASE + "/eventos"
TOPICO_COMANDOS = TOPICO_BASE + "/comandos"
TOPICO_CONTROL = TOPICO_BASE + "/control"

# El gateway agrega este token a cada orden que envía a la placa
TOKEN = "CONTENEDOR_DS8_2026"

# --- Base de datos (Juan) ---
RUTA_BASE_DATOS = "contenedor.db"   # Archivo SQLite que usa el gateway

# --- Adafruit IO (Luis) ---
# El usuario y la clave NO van aquí: van en secretos.py (ver secretos_ejemplo.py)
ADAFRUIT_SERVIDOR = "io.adafruit.com"
ADAFRUIT_PUERTO = 8883      # MQTT con TLS: la clave no viaja en texto plano.
                            # Si la red bloquea el 8883, usar 1883 (sin cifrar) solo para probar.

# Contrato, sección 6: los sensores se envían como máximo una vez cada 15 s
# (2 datos x 4 = 8 por minuto); los estados, en cuanto cambian.
# El plan gratis permite 30 datos por minuto.
INTERVALO_NUBE_S = 15

# Feeds que llena el gateway con lo que reporta la placa (el dashboard solo los muestra)
FEED_LLENADO = "llenado"
FEED_TEMPERATURA = "temperatura"
FEED_ESTADO_COLOR = "estado-color"
FEED_ESTADO_ALARMA = "estado-alarma"
FEED_ESTADO_TAPA = "estado-tapa"
FEED_ESTADO_MODO = "estado-modo"

# Feeds que escriben los botones del dashboard (el gateway solo los escucha).
# Van separados de los de estado: si fueran el mismo feed, el gateway recibiría
# su propio estado como si fuera una orden y pasaría la placa a modo manual.
FEED_CONTROL_TAPA = "control-tapa"
FEED_CONTROL_ALARMA = "control-alarma"
FEED_CONTROL_MODO = "control-modo"
