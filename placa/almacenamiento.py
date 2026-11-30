"""
Almacenamiento persistente en memoria flash para lecturas offline.

Se conecta con placa/config.py para el nombre del archivo y el límite de cola,
y es utilizado por placa/main.py durante caídas de red, arranques y reconexiones.
"""

import json
import os
import config

# Archivo temporal en la misma ruta para reemplazar pendientes.json de forma segura
ARCHIVO_TEMPORAL = config.ARCHIVO_PENDIENTES + ".tmp"

# Contador en RAM para saber en O(1) si hay pendientes sin leer flash en cada ciclo
cantidad_en_cola = 0


def _archivo_existe(nombre_archivo):
    """
    Comprueba si un archivo existe en el directorio actual de la flash.
    Recibe nombre_archivo (str). Devuelve True si existe o False si no.
    """
    try:
        return nombre_archivo in os.listdir()
    except OSError as error:
        print("Error al listar memoria flash:", error)
        return False


def _borrar_archivo(nombre_archivo):
    """
    Elimina un archivo de la memoria flash si existe.
    Recibe nombre_archivo (str). No devuelve ningún valor.
    """
    if not _archivo_existe(nombre_archivo):
        return
    try:
        os.remove(nombre_archivo)
    except OSError as error:
        print("Error al eliminar archivo", nombre_archivo, ":", error)


def _filtrar_diccionarios(datos):
    """
    Valida que el JSON cargado sea una lista compuesta únicamente por diccionarios.
    Recibe datos (any). Devuelve una lista de diccionarios o None si la estructura es inválida.
    """
    if not isinstance(datos, list):
        return None
    lecturas = []
    for elemento in datos:
        if not isinstance(elemento, dict):
            return None
        lecturas.append(elemento)
    return lecturas


def cargar_lecturas_pendientes():
    """
    Lee del sistema de archivos la cola de lecturas guardadas durante una caída.
    No recibe parámetros. Devuelve una lista de diccionarios en orden cronológico.
    """
    global cantidad_en_cola

    if not _archivo_existe(config.ARCHIVO_PENDIENTES):
        cantidad_en_cola = 0
        return []

    try:
        with open(config.ARCHIVO_PENDIENTES, "r") as archivo:
            datos = json.load(archivo)
    except (OSError, ValueError) as error:
        # Si el archivo quedó truncado o corrupto, se elimina para no bloquear la placa
        print("Archivo de pendientes corrupto o ilegible:", error)
        limpiar_lecturas_pendientes()
        return []

    lecturas = _filtrar_diccionarios(datos)
    if lecturas is None:
        print("Estructura inválida en pendientes.json; se reinicia la cola.")
        limpiar_lecturas_pendientes()
        return []

    cantidad_en_cola = len(lecturas)
    return lecturas


def escribir_pendientes_seguro(lista_lecturas):
    """
    Persiste la lista de lecturas usando escritura temporal y renombrado seguro.
    Recibe lista_lecturas (list[dict]). Devuelve True si se guardó o False si falló.
    """
    global cantidad_en_cola

    if len(lista_lecturas) == 0:
        limpiar_lecturas_pendientes()
        return True

    try:
        with open(ARCHIVO_TEMPORAL, "w") as archivo:
            json.dump(lista_lecturas, archivo)
    except (OSError, ValueError) as error:
        print("Error al escribir archivo temporal de pendientes:", error)
        _borrar_archivo(ARCHIVO_TEMPORAL)
        return False

    try:
        os.rename(ARCHIVO_TEMPORAL, config.ARCHIVO_PENDIENTES)
    except OSError:
        # Algunos sistemas de archivos en MicroPython no sobrescriben con os.rename()
        try:
            _borrar_archivo(config.ARCHIVO_PENDIENTES)
            os.rename(ARCHIVO_TEMPORAL, config.ARCHIVO_PENDIENTES)
        except OSError as error:
            print("Error al reemplazar archivo de pendientes:", error)
            _borrar_archivo(ARCHIVO_TEMPORAL)
            return False

    cantidad_en_cola = len(lista_lecturas)
    return True


def inicializar_almacenamiento():
    """
    Recupera las lecturas pendientes al arrancar y descarta las que no tienen hora UTC.
    No recibe parámetros. Devuelve la cantidad de lecturas válidas recuperadas.
    """
    global cantidad_en_cola

    # Un temporal sobrante indica un corte abrupto durante una escritura previa
    _borrar_archivo(ARCHIVO_TEMPORAL)

    pendientes = cargar_lecturas_pendientes()
    if len(pendientes) == 0:
        return 0

    validas = []
    descartadas = 0
    for lectura in pendientes:
        # Sin timestamp UTC tras un reinicio físico se pierde la referencia de ticks_ms()
        if lectura.get("timestamp") is None:
            descartadas = descartadas + 1
        else:
            if "_ticks_ms" in lectura:
                del lectura["_ticks_ms"]
            validas.append(lectura)

    if descartadas > 0:
        print("Arranque: se descartaron", descartadas, "lecturas sin hora NTP de un encendido previo.")
        escribir_pendientes_seguro(validas)
    else:
        cantidad_en_cola = len(validas)

    if cantidad_en_cola > 0:
        print("Arranque: se recuperaron", cantidad_en_cola, "lecturas pendientes en flash.")

    return cantidad_en_cola


def hay_pendientes():
    """
    Indica en tiempo constante si existen lecturas pendientes por reenviar.
    No recibe parámetros. Devuelve True si la cola tiene elementos o False si está vacía.
    """
    return cantidad_en_cola > 0


def guardar_lectura_pendiente(lectura):
    """
    Encola una lectura no enviada respetando el límite máximo FIFO de la placa.
    Recibe lectura (dict). Devuelve la cantidad total de lecturas almacenadas.
    """
    pendientes = cargar_lecturas_pendientes()

    # Descarta las más antiguas para no llenar la memoria flash en caídas prolongadas
    while len(pendientes) >= config.MAX_LECTURAS_PENDIENTES:
        pendientes.pop(0)

    pendientes.append(lectura)

    if escribir_pendientes_seguro(pendientes):
        print("Lectura guardada localmente. Pendientes:", cantidad_en_cola)
    return cantidad_en_cola


def resolver_timestamps_pendientes(fn_reconstruir):
    """
    Reconstruye el timestamp UTC de lecturas tomadas antes de la primera sincronización NTP.
    Recibe fn_reconstruir (callable). Devuelve cuántas lecturas fueron actualizadas.
    """
    if not hay_pendientes():
        return 0

    pendientes = cargar_lecturas_pendientes()
    reconstruidas = 0
    hubo_cambios = False

    for lectura in pendientes:
        if lectura.get("timestamp") is None and "_ticks_ms" in lectura:
            nuevo_timestamp = fn_reconstruir(lectura["_ticks_ms"])
            if nuevo_timestamp is not None:
                lectura["timestamp"] = nuevo_timestamp
                del lectura["_ticks_ms"]
                reconstruidas = reconstruidas + 1
                hubo_cambios = True

    if hubo_cambios:
        escribir_pendientes_seguro(pendientes)
        print("Timestamps reconstruidos tras NTP:", reconstruidas)

    return reconstruidas


def reemplazar_pendientes(lista_restante):
    """
    Guarda únicamente las lecturas que quedaron sin enviar tras una caída en el reenvío.
    Recibe lista_restante (list[dict]). Devuelve True si se actualizó la flash o False si falló.
    """
    return escribir_pendientes_seguro(lista_restante)


def limpiar_lecturas_pendientes():
    """
    Elimina los archivos de lecturas pendientes y reinicia el contador en memoria.
    No recibe parámetros. No devuelve ningún valor.
    """
    global cantidad_en_cola

    _borrar_archivo(config.ARCHIVO_PENDIENTES)
    _borrar_archivo(ARCHIVO_TEMPORAL)
    cantidad_en_cola = 0