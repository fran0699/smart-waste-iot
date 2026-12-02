"""
Prueba de gateway/nube.py sin la placa ni el gateway de Juan.

Se conecta a Adafruit IO con un callback de prueba y cada 5 s (lo mismo que
la placa) le pasa a nube.enviar_lectura() una lectura inventada con el
formato de /lecturas (docs/contrato.md, sección 4). Sirve para:
- Ver en el dashboard cómo sube el llenado y cambian el color y la tapa.
- Comprobar que los sensores salen como máximo cada 15 s y los estados
  en cuanto cambian.
- Presionar los botones del dashboard y ver en la terminal la orden traducida.

Ejecutar desde la raíz del proyecto:  py -m gateway.prueba_nube
(en Mac o Linux: python -m gateway.prueba_nube). Se detiene con Ctrl+C.
"""
import random
import time

from gateway import nube

INTERVALO_PRUEBA_S = 5      # Igual que INTERVALO_LECTURA_MS de la placa


def mostrar_comando(accion, valor):
    """Callback de prueba: hace de gateway y muestra la orden que llegó del dashboard."""
    print("\n========= ORDEN DESDE NUBE =========")
    print("Accion:", accion)
    print("Valor:", valor)
    print("(el gateway la publicaría en /control con el token)\n")


def color_para(llenado):
    """Mismo criterio que la regla del color (contrato, sección 5)."""
    if llenado >= 80:
        return "rojo"
    if llenado >= 50:
        return "amarillo"
    return "verde"


def lectura_inventada(numero):
    """
    Devuelve una lectura con el formato de /lecturas.
    El llenado sube 5 % por lectura y vuelve a 0 (contenedor vaciado);
    la presencia cambia cada tres lecturas; a veces el DHT22 "falla" (None).
    """
    llenado = (numero * 5) % 105
    presencia = (numero // 3) % 2 == 1
    temperatura = round(random.uniform(26, 32), 1)
    if numero % 7 == 0:
        temperatura = None
    return {
        "dispositivo": "contenedor01",
        "timestamp": int(time.time()),
        "llenado": llenado,
        "temperatura": temperatura,
        "presencia": presencia,
        "color": color_para(llenado),
        "alarma": False,
        "tapa": presencia,
        "modo": "auto",
    }


def main():
    """Conecta, espera la conexión y envía lecturas hasta que se presione Ctrl+C."""
    nube.conectar(mostrar_comando)
    for _ in range(10):
        if nube.hay_conexion():
            break
        time.sleep(1)  # La conexión se hace en otro hilo: se le da tiempo
    if not nube.hay_conexion():
        print("No se pudo conectar a Adafruit IO. Revisa Internet y secretos.py.")
        nube.desconectar()
        return

    numero = 1
    try:
        while True:
            lectura = lectura_inventada(numero)
            enviados = nube.enviar_lectura(lectura)
            print(
                "Lectura", numero, "| llenado", lectura["llenado"], "%",
                "| temperatura", lectura["temperatura"],
                "| tapa", "abierta" if lectura["tapa"] else "cerrada",
                "| Adafruit IO:", enviados, "datos",
            )
            numero = numero + 1
            time.sleep(INTERVALO_PRUEBA_S)
    except KeyboardInterrupt:
        print("\nPrueba terminada.")
    finally:
        nube.desconectar()


if __name__ == "__main__":
    main()
