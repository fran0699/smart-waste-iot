"""
Configuración de la placa (Pico W en Wokwi).

Aquí están todos los valores fijos de la placa: pines, umbrales, Wi-Fi,
broker MQTT, tópicos y token. Los demás módulos los importan, así que para
cambiar un valor solo se toca este archivo.
Los valores vienen del contrato: docs/contrato.md.
"""

# --- Pines (Francisco). Contrato, sección 2 ---
PIN_TRIG = 2            # HC-SR04: pulso que inicia la medición
PIN_ECHO = 3            # HC-SR04: pulso de regreso; su largo indica la distancia
PIN_PIR = 14            # Salida del sensor de movimiento (con interrupción)
PIN_DHT22 = 15          # Dato del sensor de temperatura
PIN_LED_ROJO = 10       # LED RGB, color rojo. Ánodo común: se enciende con 0
PIN_LED_VERDE = 11      # LED RGB, color verde. Ánodo común: se enciende con 0
PIN_SERVO = 16          # Servo de la tapa (PWM a 50 Hz)
PIN_BUZZER = 18         # Buzzer de la alarma (PWM). No va en GP17: comparte frecuencia con GP16

# --- Llenado y umbrales de las reglas automáticas (Francisco). Contrato, secciones 5 y 7 ---
ALTURA_CONTENEDOR_CM = 100   # Distancia del sensor al fondo: a 100 cm o más, el contenedor está vacío
LLENADO_AMARILLO = 50        # %: desde aquí, el LED se pone amarillo
LLENADO_ROJO = 80            # %: desde aquí, el LED se pone rojo
TEMPERATURA_FUEGO = 60.0     # °C: por encima, se enciende la alarma (comprobar en Wokwi)

# --- Muestreo e interrupción (José) ---
INTERVALO_LECTURA_MS = 5000  # Cada cuánto el Timer pide una lectura
REBOTE_PIR_MS = 250          # Regla #8: cambios del PIR más seguidos que esto se ignoran

# --- Wi-Fi (José) ---
WIFI_SSID = "Wokwi-GUEST"    # Red abierta que crea Wokwi
WIFI_CLAVE = ""
WIFI_TIMEOUT_S = 15          # Regla #1: no esperar la conexión para siempre

# --- MQTT (José) ---
MQTT_BROKER = "broker.emqx.io"
MQTT_PUERTO = 1883
MQTT_TIMEOUT_S = 5           # Evita que connect o publish se bloqueen si cae la red
DISPOSITIVO = "contenedor01"

# "fran0699" evita que otro grupo use los mismos tópicos en el broker público
TOPICO_BASE = "utp/fisc/ds8/fran0699/contenedor"
TOPICO_LECTURAS = TOPICO_BASE + "/lecturas"
TOPICO_EVENTOS = TOPICO_BASE + "/eventos"
TOPICO_COMANDOS = TOPICO_BASE + "/comandos"
TOPICO_CONTROL = TOPICO_BASE + "/control"

# Regla #11: la placa solo ejecuta las órdenes que traen este token
TOKEN = "CONTENEDOR_DS8_2026"

# --- Almacenamiento offline y tiempo UTC (José) ---
ARCHIVO_PENDIENTES = "pendientes.json"
MAX_LECTURAS_PENDIENTES = 50
SEGUNDOS_ENTRE_1970_Y_2000 = 946684800
NTP_TIMEOUT_S = 3  # Segundos de espera a NTP: en Wokwi, 1 s (el valor por defecto) no alcanzaba
