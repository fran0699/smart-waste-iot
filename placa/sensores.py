"""
Sensores del contenedor: HC-SR04 (llenado), DHT22 (temperatura) y PIR (presencia).

Lo usa el código de José (placa/main.py): en cada lectura llama a leer_sensores()
y publica el resultado, y al objeto pir le asocia la interrupción del PIR.
Los pines y la altura del contenedor vienen de config.py.
"""
import time

import dht
from machine import Pin, time_pulse_us

import config

# Cada pin se crea una sola vez, cuando se importa este módulo
trig = Pin(config.PIN_TRIG, Pin.OUT)
echo = Pin(config.PIN_ECHO, Pin.IN)
pir = Pin(config.PIN_PIR, Pin.IN)
sensor_dht = dht.DHT22(Pin(config.PIN_DHT22))

ESPERA_MAXIMA_US = 30000        # 400 cm tardan unos 23 500 µs; con 30 000 sobra
VELOCIDAD_SONIDO_CM_US = 0.034  # 340 m/s: con este valor coincide con el deslizador de Wokwi
ESPERA_MINIMA_DHT_MS = 2000     # El DHT22 no admite lecturas más seguidas que esto

# Última lectura del DHT22, para no volver a leerlo antes de 2 s
ultima_temperatura = None
ultimo_tiempo_dht = None


def medir_distancia_cm():
    """
    Mide con el HC-SR04 la distancia de la tapa a la basura.
    Devuelve la distancia en cm, o None si el sensor no respondió.
    """
    trig.value(0)
    time.sleep_us(2)
    trig.value(1)
    time.sleep_us(10)          # 10 µs en alto: la orden de medir
    trig.value(0)
    duracion = time_pulse_us(echo, 1, ESPERA_MAXIMA_US)
    if duracion < 0:           # -2: el eco no empezó; -1: no terminó a tiempo
        return None
    # El eco va y vuelve: la distancia es la mitad del recorrido
    return duracion * VELOCIDAD_SONIDO_CM_US / 2


def calcular_llenado(distancia):
    """
    Convierte la distancia en porcentaje de llenado: 0 = vacío, 100 = lleno.
    Recibe la distancia en cm o None, y devuelve un entero o None.
    """
    if distancia is None:
        return None
    altura = config.ALTURA_CONTENEDOR_CM
    llenado = (altura - distancia) / altura * 100
    # Más lejos que el fondo (como los 400 cm de Wokwi) daría negativo: es vacío
    if llenado < 0:
        llenado = 0
    return round(llenado)


def leer_temperatura():
    """
    Lee la temperatura del DHT22, en °C con un decimal.
    Si se leyó hace menos de 2 s, devuelve la última lectura sin volver a medir.
    Devuelve None si el sensor falla, para que un fallo no detenga el programa.
    """
    global ultima_temperatura, ultimo_tiempo_dht
    ahora = time.ticks_ms()
    if ultimo_tiempo_dht is not None:
        if time.ticks_diff(ahora, ultimo_tiempo_dht) < ESPERA_MINIMA_DHT_MS:
            return ultima_temperatura
    try:
        sensor_dht.measure()
        # El DHT22 mide con un decimal; round() quita restos como 19.300002
        ultima_temperatura = round(sensor_dht.temperature(), 1)
    except OSError:
        ultima_temperatura = None
    ultimo_tiempo_dht = ahora
    return ultima_temperatura


def hay_presencia():
    """Devuelve True si el PIR detecta movimiento en este momento, o False si no."""
    return pir.value() == 1


def leer_sensores():
    """
    Lee los tres sensores.
    Devuelve {"llenado": int o None, "temperatura": float o None, "presencia": bool},
    el formato fijado en docs/contrato.md (sección 6).
    """
    return {
        "llenado": calcular_llenado(medir_distancia_cm()),
        "temperatura": leer_temperatura(),
        "presencia": hay_presencia(),
    }
