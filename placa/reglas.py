"""
Reglas automáticas del contenedor (docs/contrato.md, sección 5).

En cada lectura, el código de José (placa/main.py) llama a aplicar_reglas()
con lo que devolvió sensores.leer_sensores() y con el modo actual. Por cada
actuador que cambia, devuelve un texto que José publica como evento
"regla_automatica". Los umbrales vienen de config.py.
"""
import actuadores
import config


def elegir_color(llenado):
    """
    Devuelve el color que corresponde a un llenado en %:
    "rojo" desde 80, "amarillo" desde 50 y "verde" por debajo de 50.
    """
    if llenado >= config.LLENADO_ROJO:
        return "rojo"
    if llenado >= config.LLENADO_AMARILLO:
        return "amarillo"
    return "verde"


def regla_color(llenado):
    """
    Pone el LED del color que corresponde al llenado.
    Devuelve un texto si el color cambió, o None si quedó igual.
    """
    if llenado is None:
        return None  # El HC-SR04 falló: sin dato, mejor no cambiar nada
    color = elegir_color(llenado)
    if color == actuadores.estado_actuadores()["color"]:
        return None  # Ya está como debe estar
    actuadores.cambiar_color(color)
    return f"Llenado {llenado} %: LED en {color}"


def regla_alarma(temperatura):
    """
    Enciende la alarma si la temperatura supera el umbral de fuego; si no, la apaga.
    Devuelve un texto si la alarma cambió, o None si quedó igual.
    """
    if temperatura is None:
        return None  # El DHT22 falló: sin dato, mejor no cambiar nada
    debe_sonar = temperatura > config.TEMPERATURA_FUEGO
    if debe_sonar == actuadores.estado_actuadores()["alarma"]:
        return None  # Ya está como debe estar
    actuadores.cambiar_alarma(debe_sonar)
    if debe_sonar:
        return f"Temperatura {temperatura} C mayor que {config.TEMPERATURA_FUEGO} C: posible fuego, alarma encendida"
    return f"Temperatura {temperatura} C no supera {config.TEMPERATURA_FUEGO} C: alarma apagada"


def regla_tapa(presencia):
    """
    Abre la tapa si el PIR detecta a alguien; si no, la cierra.
    Devuelve un texto si la tapa cambió, o None si quedó igual.
    """
    if presencia == actuadores.estado_actuadores()["tapa"]:
        return None  # Ya está como debe estar
    actuadores.cambiar_tapa(presencia)
    if presencia:
        return "Presencia detectada: tapa abierta"
    return "Sin presencia: tapa cerrada"


def aplicar_reglas(lectura, modo):
    """
    Aplica las reglas a una lectura.
    Recibe {"llenado": ..., "temperatura": ..., "presencia": ...} y el modo
    ("auto" o "manual"). El color actúa en los dos modos; la alarma y la tapa,
    solo en "auto", porque en "manual" mandan los botones del dashboard.
    Devuelve una lista con un texto por cada actuador que cambió (vacía si nada cambió).
    """
    cambios = []
    texto = regla_color(lectura["llenado"])
    if texto:
        cambios.append(texto)
    if modo == "auto":
        texto = regla_alarma(lectura["temperatura"])
        if texto:
            cambios.append(texto)
        texto = regla_tapa(lectura["presencia"])
        if texto:
            cambios.append(texto)
    return cambios
