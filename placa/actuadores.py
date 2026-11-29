"""
Actuadores del contenedor: LED RGB (color del llenado), buzzer (alarma de fuego)
y servo (tapa).

Los usan reglas.py (reglas automáticas) y el código de José (placa/main.py):
las órdenes del dashboard llaman a cambiar_tapa() y cambiar_alarma(), y
estado_actuadores() da lo que se publica. Los pines vienen de config.py.
"""
from machine import PWM, Pin

import config

# LED RGB de ánodo común: cada color se ENCIENDE con 0 y se apaga con 1
ENCENDIDO = 0
APAGADO = 1
led_rojo = Pin(config.PIN_LED_ROJO, Pin.OUT)
led_verde = Pin(config.PIN_LED_VERDE, Pin.OUT)

# El buzzer y el servo se controlan con PWM
buzzer = PWM(Pin(config.PIN_BUZZER))
servo = PWM(Pin(config.PIN_SERVO))

FRECUENCIA_ALARMA_HZ = 1000     # Tono de la alarma
CICLO_ALARMA = 32768            # duty_u16 a la mitad (de 0 a 65535) mientras suena
FRECUENCIA_SERVO_HZ = 50        # Los servos esperan un pulso cada 20 ms
# Ángulos de la TAPA, no del servo: cerrada = acostada (0°); abierta = levantada (90°)
PULSO_TAPA_CERRADA_US = 1500    # Medido en Wokwi: brazo horizontal, apuntando a las 3
PULSO_TAPA_ABIERTA_US = 500     # Medido en Wokwi: brazo vertical, apuntando a las 12

buzzer.freq(FRECUENCIA_ALARMA_HZ)
servo.freq(FRECUENCIA_SERVO_HZ)

# Estado actual de los actuadores; el inicial se fija al final de este archivo
color_actual = None
alarma_encendida = False
tapa_abierta = False


def cambiar_color(color):
    """
    Enciende el LED en "verde", "amarillo" o "rojo".
    El amarillo sale de encender el rojo y el verde a la vez.
    """
    global color_actual
    if color == "verde":
        led_rojo.value(APAGADO)
        led_verde.value(ENCENDIDO)
    elif color == "amarillo":
        led_rojo.value(ENCENDIDO)
        led_verde.value(ENCENDIDO)
    elif color == "rojo":
        led_rojo.value(ENCENDIDO)
        led_verde.value(APAGADO)
    else:
        return  # Un color desconocido no cambia nada
    color_actual = color


def cambiar_alarma(encendida):
    """Hace sonar el buzzer (True) o lo silencia (False)."""
    global alarma_encendida
    if encendida:
        buzzer.duty_u16(CICLO_ALARMA)
    else:
        buzzer.duty_u16(0)
    alarma_encendida = encendida


def cambiar_tapa(abierta):
    """Abre la tapa (True: la levanta a 90°) o la cierra (False: la acuesta a 0°) con el servo."""
    global tapa_abierta
    if abierta:
        servo.duty_ns(PULSO_TAPA_ABIERTA_US * 1000)
    else:
        servo.duty_ns(PULSO_TAPA_CERRADA_US * 1000)
    tapa_abierta = abierta


def estado_actuadores():
    """
    Devuelve {"color": str, "alarma": bool, "tapa": bool},
    el formato fijado en docs/contrato.md (sección 6).
    """
    return {"color": color_actual, "alarma": alarma_encendida, "tapa": tapa_abierta}


# Estado inicial (contrato, sección 4): LED verde, alarma apagada y tapa cerrada
cambiar_color("verde")
cambiar_alarma(False)
cambiar_tapa(False)
