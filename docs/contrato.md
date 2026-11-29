# Contrato entre módulos

Este documento fija lo que comparten los módulos: los pines, los tópicos MQTT, el formato de los mensajes, las reglas automáticas y los nombres de las funciones que un módulo llama de otro. Mientras todos lo respeten, cada uno puede programar y probar su parte sin esperar a los demás.

Si algo de aquí tiene que cambiar, se avisa en el grupo y primero se cambia este archivo, en una rama propia, y se fusiona junto con las demás.

## 1. Dueño de cada archivo

Cada archivo tiene un dueño, y solo él lo cambia. Si necesitas un archivo de otro para probar, créalo en tu copia de Wokwi o en tu PC, pero no lo agregues a tu commit.

| Archivo | Dueño | Qué hace |
|---|---|---|
| `placa/config.py` | Compartido | Pines, umbrales, Wi-Fi, broker, tópicos y token |
| `placa/sensores.py` | Francisco | Lee el HC-SR04 (llenado), el DHT22 (temperatura) y el PIR (presencia) |
| `placa/actuadores.py` | Francisco | Cambia el color del LED RGB, enciende y apaga el buzzer y mueve el servo de la tapa |
| `placa/reglas.py` | Francisco | Reglas automáticas (sección 5) |
| `placa/diagram.json` | Francisco | Circuito de Wokwi |
| `placa/red.py` | José | Wi-Fi con timeout y hora NTP |
| `placa/conexion_mqtt.py` | José | Conexión MQTT, publicar y recibir comandos |
| `placa/almacenamiento.py` | José | Guardar lecturas en la placa si se cae la conexión y reenviarlas |
| `placa/main.py` | José | Inicializa todo, atiende el Timer y la interrupción del PIR, y corre el bucle de eventos |
| `gateway/config.py` | Compartido | Broker, tópicos, token, ruta de la base de datos y feeds |
| `gateway/main.py` | Juan | Escucha MQTT, guarda en SQLite y reenvía comandos a la placa |
| `gateway/base_datos.py` | Juan | Funciones para guardar y consultar |
| `gateway/consultas.py` | Juan | Consultas de históricos desde la terminal |
| `sql/` y `requirements.txt` | Juan | Tablas, consultas y librerías del gateway |
| `gateway/nube.py` | Luis | Conexión con Adafruit IO |
| `gateway/secretos_ejemplo.py` | Luis | Plantilla para las claves de Adafruit IO |
| `docs/` y `README.md` | Luis | Arquitectura, flujo de datos, configuración de la nube y README final |

La carpeta `placa/` tiene exactamente los archivos del proyecto de Wokwi: se copian tal cual.

## 2. Pines (Raspberry Pi Pico W)

| Componente | Pin del componente | Pico W | Nota |
|---|---|---|---|
| HC-SR04 | TRIG | GP2 | Salida: un pulso de 10 µs inicia la medición |
| HC-SR04 | ECHO | GP3 | Entrada: el largo del pulso indica la distancia |
| PIR | OUT | GP14 | Entrada con interrupción |
| DHT22 | SDA | GP15 | También mide humedad, que no se usa |
| LED RGB | R | GP10 | Con resistencia de 220 Ω |
| LED RGB | G | GP11 | Con resistencia de 220 Ω |
| LED RGB | B | Sin conectar | Los tres colores salen de R y G (amarillo = R + G) |
| LED RGB | COM | 3V3(OUT) | Ánodo común (lo que trae Wokwi por defecto): un color se enciende con su pin en **0** |
| Servo | PWM | GP16 | PWM a 50 Hz |
| Buzzer | Pin 2 (+) | GP18 | PWM con el tono de la alarma; el pin 1 (−) va a GND |

- Alimentación: el HC-SR04, el PIR y el servo, a VBUS (5 V); el DHT22 y el LED RGB, a 3V3(OUT). El PIR va a 5 V porque así se alimenta el real (HC-SR501); su salida es de 3,3 V, segura para la Pico.
- En un circuito real, el ECHO del HC-SR04 devuelve 5 V y necesitaría un divisor de voltaje antes de llegar a la Pico. En Wokwi no hace falta.
- El servo y el buzzer necesitan frecuencias distintas. En la Pico, algunos pines comparten frecuencia de PWM (GP16 y GP17, por ejemplo); por eso el buzzer va en GP18 y no en GP17.

## 3. Tópicos MQTT

- Broker: `broker.emqx.io`, puerto `1883`, sin usuario ni contraseña.
- Base de todos los tópicos: `utp/fisc/ds8/fran0699/contenedor`. El broker es público; `fran0699` hace que ningún otro grupo use los mismos tópicos.

| Tópico (después de la base) | Publica → escucha | Para qué | Tabla en SQLite |
|---|---|---|---|
| `/lecturas` | Placa → gateway | Lecturas de los sensores y estado de los actuadores: cada 5 s y cada vez que el PIR cambia | `lecturas` |
| `/eventos` | Placa → gateway | Lo que hacen las reglas automáticas y las reconexiones | `eventos` |
| `/comandos` | Placa → gateway | Qué hizo la placa con cada orden recibida | `comandos` |
| `/control` | Gateway → placa | Órdenes que llegan desde el dashboard | — |

Regla fácil de recordar: cada tópico que sale de la placa se guarda en la tabla del mismo nombre. `control` lleva la orden; `comandos` lleva lo que la placa hizo con ella.

## 4. Formato de los mensajes

Todos los mensajes son JSON. En todos los que publica la placa:
- `dispositivo` vale `"contenedor01"`.
- `timestamp` son los segundos desde 1970 en UTC, tomados de la hora NTP. Así cada lectura guardada en la placa durante una caída conserva la hora en que se midió.

**`/lecturas`**
```json
{"dispositivo": "contenedor01", "timestamp": 1764170000, "llenado": 65, "temperatura": 28.4, "presencia": false, "color": "amarillo", "alarma": false, "tapa": false, "modo": "auto"}
```
- `llenado`: porcentaje de 0 a 100; `null` si el HC-SR04 no respondió.
- `temperatura`: en °C; `null` si el DHT22 falló en esa lectura.
- `presencia`: `true` si el PIR detecta movimiento en ese momento.
- `color`: lo que muestra el LED: `"verde"`, `"amarillo"` o `"rojo"`.
- `alarma`: `true` = buzzer sonando. `tapa`: `true` = abierta.
- `modo`: `"auto"` o `"manual"` (sección 5).
- La placa arranca con el LED en verde, la alarma apagada y la tapa cerrada.

**`/eventos`**
```json
{"dispositivo": "contenedor01", "timestamp": 1764170005, "tipo": "regla_automatica", "detalle": "Temperatura 63.5 C mayor que 60.0 C: posible fuego, alarma encendida"}
```
- `tipo`: `"regla_automatica"` o `"reconexion"` (por ejemplo, `"Se reenviaron 4 lecturas guardadas"`).
- Otros ejemplos de `detalle`: `"Llenado 82 %: LED en rojo"`, `"Presencia detectada: tapa abierta"`, `"Sin presencia: tapa cerrada"`.

**`/control`** (el gateway agrega el token antes de publicar)
```json
{"auth_token": "CONTENEDOR_DS8_2026", "accion": "tapa", "valor": true}
```
- `accion` y `valor`: `"tapa"` con `true` (abrir) o `false` (cerrar); `"alarma"` con `true` o `false`; `"modo"` con `"auto"` o `"manual"`.
- El LED no se controla desde el dashboard: siempre muestra el llenado.

**`/comandos`** (nunca incluye el token)
```json
{"dispositivo": "contenedor01", "timestamp": 1764170010, "accion": "tapa", "valor": true, "resultado": "ejecutado", "motivo": ""}
```
- `resultado`: `"ejecutado"` o `"rechazado"`.
- `motivo`, si fue rechazado: `"token invalido"`, `"accion desconocida"` o `"mensaje no es JSON"`.

## 5. Reglas automáticas y modos

| Regla | Cuándo actúa | Qué hace |
|---|---|---|
| Color | En cada lectura, en los dos modos | Verde si el llenado es menor que 50 %; amarillo de 50 % a 79 %; rojo desde 80 %. Si `llenado` es `null`, el color no cambia |
| Alarma | En cada lectura, solo en modo `auto` | Encendida si la temperatura supera 60.0 °C; apagada si no. Si `temperatura` es `null`, no cambia |
| Tapa | En cada lectura, solo en modo `auto` | Abierta si `presencia` es `true`; cerrada si es `false` |

- **Cómo entra la interrupción:** el Timer pide una lectura cada 5 s; la interrupción del PIR pide una lectura en el momento en que su salida sube o baja. Las dos usan el mismo ciclo de lectura, así que la tapa reacciona al instante sin una regla aparte. En Wokwi, la salida del PIR queda en alto 5 s después del último movimiento.
- La placa arranca en modo `auto`.
- Una orden de `tapa` o `alarma` aplica el valor y pasa la placa a modo `manual`: las reglas de alarma y tapa dejan de actuar. Sin esto, la regla deshace lo que pidió el botón en la siguiente lectura. La regla del color sigue actuando.
- La orden `modo` con valor `"auto"` devuelve el control a las reglas.
- En modo `manual` la alarma de fuego no se enciende sola. Se dejó así por simplicidad y alcanza para el enunciado; en un contenedor real convendría que la alarma de fuego actuara siempre.

## 6. Funciones que un módulo llama de otro

**Placa (José llama a las de Francisco)**
- `sensores.leer_sensores()`: devuelve `{"llenado": int o None, "temperatura": float o None, "presencia": bool}`. Se puede llamar en cualquier momento: si el DHT22 se leyó hace menos de 2 s (no admite lecturas más seguidas), devuelve la última temperatura.
- `sensores.pir`: el objeto `Pin` del PIR. José le asocia la interrupción en `main.py` con `sensores.pir.irq(...)`, para los dos flancos (subida y bajada) y con el filtro de rebotes.
- `actuadores.cambiar_tapa(abierta)` y `actuadores.cambiar_alarma(encendida)`: reciben `True` o `False`. José las usa para las órdenes del dashboard.
- `actuadores.estado_actuadores()`: devuelve `{"color": str, "alarma": bool, "tapa": bool}`.
- `reglas.aplicar_reglas(lectura, modo)`: recibe lo que devolvió `leer_sensores()` y el modo actual; aplica las reglas de la sección 5 y devuelve una lista de textos, uno por cada actuador que cambió (vacía si nada cambió). José la llama en todas las lecturas, en los dos modos, y publica cada texto como evento `regla_automatica`.

**Gateway (Juan llama a las de Luis)**
- `nube.conectar(al_recibir_comando)`: conecta con Adafruit IO. Cuando alguien presiona un botón del dashboard, llama a `al_recibir_comando(accion, valor)` con los valores de la sección 4 (`nube.py` traduce lo que manda el botón a ese formato).
- `nube.enviar_lectura(lectura)`: recibe el diccionario de `/lecturas`. Los sensores (`llenado` y `temperatura`) se envían como máximo una vez cada 15 s; los estados (`color`, `alarma`, `tapa` y `modo`), en cuanto cambian. Así el dashboard ve la tapa abrirse y cerrarse aunque quede abierta solo 5 s. El plan gratis de Adafruit IO permite 30 datos por minuto: los sensores gastan 8 (2 × 4) y los estados solo cuando cambian.
- `presencia` no va a la nube: se guarda en SQLite y en el dashboard se ve a través de la tapa. Feeds: `llenado`, `temperatura`, `estado-color`, `estado-alarma`, `estado-tapa`, `estado-modo`, `control-tapa`, `control-alarma` y `control-modo` (9 de los 10 del plan gratis).

## 7. Valores compartidos (`config.py`)

| Valor | Dónde | Contenido |
|---|---|---|
| Wi-Fi | Placa | `Wokwi-GUEST`, sin contraseña |
| Intervalo de lectura | Placa | 5000 ms, con `Timer` |
| Altura del contenedor | Placa | 100 cm: distancia del sensor al fondo. Llenado = (altura − distancia) ÷ altura × 100, redondeado y limitado entre 0 y 100 |
| Umbrales de llenado | Placa | Amarillo desde 50 %; rojo desde 80 % |
| Umbral de fuego | Placa | 60.0 °C: más que eso enciende la alarma (el DHT22 de Wokwi llega hasta 80 °C) |
| Filtro de rebotes del PIR | Placa | 250 ms |
| Token | Placa y gateway | `CONTENEDOR_DS8_2026` |
| CLIENT_ID de la placa | Placa | `"contenedor_"` + id único de la placa (`machine.unique_id()`) + un número aleatorio |
| CLIENT_ID del gateway | Gateway | Lo genera la librería; no se fija a mano |

- El token va escrito en el código porque Wokwi no tiene variables de entorno.
- El número aleatorio del CLIENT_ID es por si dos de nosotros simulamos a la vez: con el mismo CLIENT_ID, el broker los desconectaría a ambos una y otra vez.
- Las claves de Adafruit IO van solo en `gateway/secretos.py`, que nunca se sube (está en `.gitignore`).

## 8. Cómo probar sin esperar a los demás

- **Francisco:** sensores, actuadores y reglas en Wokwi, mostrando los valores con `print`, sin MQTT. Se prueban moviendo los deslizadores del HC-SR04 y del DHT22 y con el botón «Simulate Motion» del PIR.
- **José:** la interrupción del PIR, en Wokwi con solo el PIR y un `print`; la conexión y los mensajes, con lecturas inventadas, viendo lo que llega al broker con un cliente MQTT (por ejemplo, MQTTX).
- **Juan:** el gateway, publicando a mano mensajes con el formato de la sección 4 desde un cliente MQTT, sin la placa.
- **Luis:** `nube.py`, desde un script que llama a `enviar_lectura` con un diccionario de ejemplo.
