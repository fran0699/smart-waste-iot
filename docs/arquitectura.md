# Arquitectura del sistema

El contenedor tiene tres capas: el **dispositivo** (Pico W simulada en Wokwi), el **gateway** (Python en la PC) y la **nube** (Adafruit IO). Entre el dispositivo y el gateway hay un broker MQTT público (EMQX); entre el gateway y la nube, el broker MQTT propio de Adafruit IO.

![Diagrama de arquitectura](img/arquitectura.png)

<details>
<summary>Código Mermaid del diagrama (GitHub lo dibuja solo)</summary>

```mermaid
flowchart LR
    subgraph WOKWI["Dispositivo · Wokwi"]
        HCSR["HC-SR04<br/>llenado %"] --> PICO
        DHT["DHT22<br/>temperatura"] --> PICO
        PIR["PIR<br/>presencia · interrupción"] --> PICO
        PICO["Raspberry Pi Pico W<br/>MicroPython<br/>placa/main.py"]
        PICO --> LED["LED RGB<br/>verde · amarillo · rojo"]
        PICO --> BUZ["Buzzer<br/>alarma de fuego"]
        PICO --> SERVO["Servo<br/>tapa"]
        PICO -.-> LOCAL[("Si se cae la red:<br/>pendientes.json")]
    end

    EMQX{{"Broker MQTT EMQX<br/>broker.emqx.io:1883"}}

    subgraph PC["Gateway · PC"]
        MAIN["gateway/main.py"] --> DB[("SQLite<br/>lecturas · eventos · comandos")]
        MAIN <--> NUBE["gateway/nube.py"]
    end

    subgraph CLOUD["Nube · Adafruit IO"]
        AIO{{"Broker MQTT<br/>io.adafruit.com:8883 TLS"}} <--> FEEDS[("9 feeds")]
        FEEDS <--> DASH["Dashboard<br/>Contenedor"]
    end

    PICO <-->|"MQTT · JSON<br/>sube: /lecturas /eventos /comandos<br/>baja: /control"| EMQX
    EMQX <-->|"paho-mqtt"| MAIN
    NUBE <-->|"paho-mqtt"| AIO
    USUARIO(("Usuario")) <--> DASH
```

</details>

## Componentes

| Capa | Componente | Responsable | Qué hace |
|---|---|---|---|
| Dispositivo | `placa/sensores.py` | Francisco | Lee el HC-SR04 (llenado en %), el DHT22 (temperatura) y el PIR (presencia) |
| Dispositivo | `placa/actuadores.py` | Francisco | Cambia el color del LED RGB, enciende y apaga el buzzer y abre o cierra la tapa con el servo |
| Dispositivo | `placa/reglas.py` | Francisco | Reglas automáticas: color según el llenado (siempre), alarma si pasa de 60 °C y tapa según la presencia (solo en modo `auto`) |
| Dispositivo | `placa/red.py`, `conexion_mqtt.py`, `almacenamiento.py`, `main.py`, `umqttsimple.py` | José | Wi-Fi con timeout, hora NTP, cliente MQTT, `Timer` de 5 s, interrupción del PIR, guardado local si se cae la conexión y órdenes del dashboard |
| Transporte | Broker EMQX | — | Broker MQTT público y gratuito; reparte los mensajes entre la placa y el gateway |
| Gateway | `gateway/main.py`, `validaciones.py`, `base_datos.py`, `consultas.py`, `sql/` | Juan | Escucha MQTT, valida, guarda todo en SQLite con su timestamp, consultas de históricos y reenvío de órdenes a la placa |
| Gateway | `gateway/nube.py` | Luis | Sube los datos a Adafruit IO y traduce los botones del dashboard a órdenes del contrato |
| Nube | Adafruit IO | Luis | Guarda los datos en feeds y los muestra en un dashboard con medidores, gráfica, indicadores y botones |

## Por qué está armado así

**Un gateway en el medio.** La placa solo habla con EMQX; no sabe que existe Adafruit IO. Así la Pico W no necesita guardar la clave de la nube (Wokwi no tiene variables de entorno), el gateway guarda el histórico completo en SQLite y decide cuántos datos suben a la nube. Cambiar de plataforma en la nube solo tocaría `nube.py`.

**MQTT en las dos mitades.** Es orientado a eventos: nadie pregunta cada tanto si hay datos nuevos, el broker avisa cuando llegan. El gateway usa dos clientes paho independientes, uno por broker; el de Adafruit IO corre en su propio hilo, así que una falla de la nube no detiene al de EMQX.

**Dos formas de pedir una lectura.** El `Timer` pide una cada 5 s, y la interrupción del PIR pide una en el momento en que alguien se acerca o se aleja. Las dos usan el mismo ciclo de lectura, así que la tapa reacciona al instante sin una regla aparte.

**Contrato entre módulos.** `docs/contrato.md` fija pines, tópicos, formato JSON, reglas y funciones. Por eso cada integrante pudo programar y probar su parte sin esperar a los demás.

**Feeds de control separados de los de estado.** Los botones escriben en `control-*` y el gateway publica el estado real en `estado-*`. Si fueran el mismo feed, el gateway recibiría su propio estado como si fuera una orden y pasaría la placa a modo manual sin que nadie lo pidiera. Además, los indicadores muestran lo que la placa reporta, no lo que el botón pidió.

**Sensores cada 15 s, estados al instante.** El plan gratis de Adafruit IO acepta 30 datos por minuto. `llenado` y `temperatura` salen como máximo cada 15 s (2 × 4 = 8 datos por minuto); `color`, `alarma`, `tapa` y `modo` salen en cuanto cambian, para que el dashboard vea la tapa abrirse aunque quede abierta solo 5 s. SQLite sí guarda todas las lecturas.

**Seguridad.**
- La placa solo ejecuta órdenes que traen el token `CONTENEDOR_DS8_2026`; el gateway lo agrega y la placa responde `rechazado` / `token invalido` si no coincide. `/comandos` nunca incluye el token.
- La conexión con Adafruit IO va cifrada con TLS (puerto 8883) y la clave vive en `gateway/secretos.py`, que está en `.gitignore`.
- Los tópicos de EMQX llevan `fran0699` en la ruta para que otro grupo del broker público no los use por accidente.

**Tolerancia a fallas.**
- Si se cae el Wi-Fi de la placa, las lecturas se guardan en la flash de la placa (`pendientes.json`, hasta 50) y se reenvían al volver, con la hora en que se midieron (evento `reconexion`).
- **Límite conocido:** las lecturas se publican con QoS 0, que no espera confirmación del broker. Mientras la placa no detecta la caída (unos 100 s, hasta que un envío da error), cada lectura se da por enviada y se pierde. Solo desde que detecta la caída empieza a guardarlas.
- **En Wokwi:** el reenvío se ve si la conexión se corta desde la placa, dentro de la simulación: al volver llegan las lecturas guardadas con su hora original y el evento `reconexion`. Si en cambio la PC pierde Internet, la red simulada no vuelve dentro de la misma simulación y el reenvío no llega a verse.
- Si se cae la conexión con Adafruit IO, paho reconecta sola; mientras tanto `enviar_lectura()` devuelve 0 y el gateway sigue guardando en SQLite.
- Si un sensor falla, su valor llega como `null`: la regla correspondiente no cambia nada y `nube.py` no lo convierte en cero.

## Tecnologías

| Tecnología | Versión | Uso |
|---|---|---|
| MicroPython | la de Wokwi | Programa de la Pico W |
| umqtt.simple | 1.8.1 (micropython-lib) | Cliente MQTT de la placa; copiado sin cambios en `placa/umqttsimple.py` porque el firmware de la Pico W no lo trae |
| Wokwi | — | Simulador del circuito |
| Python | 3.12 o superior | Gateway |
| paho-mqtt | 2.2.0 | Cliente MQTT del gateway, para EMQX y para Adafruit IO |
| EMQX | broker público | Broker MQTT entre placa y gateway |
| SQLite | incluido en Python | Base de datos local |
| Adafruit IO | plan gratis | Dashboard y control remoto |

Para el recorrido de cada mensaje, paso a paso, ver [flujo_datos.md](flujo_datos.md).
