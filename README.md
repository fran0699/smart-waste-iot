# Smart Waste IoT — Contenedor de residuos inteligente

Sistema IoT que monitorea y controla un contenedor de residuos urbanos simulado en Wokwi. Proyecto final de Desarrollo de Software VIII, Universidad Tecnológica de Panamá.

La Raspberry Pi Pico W mide qué tan lleno está el contenedor, vigila la temperatura por si hay fuego y detecta cuando alguien se acerca. Según eso, cambia el color de un LED, hace sonar una alarma y abre o cierra la tapa. Envía todo por MQTT a un gateway en Python, que lo guarda en SQLite y lo muestra en un dashboard de Adafruit IO. Desde el dashboard se puede abrir y cerrar la tapa, encender y apagar la alarma y cambiar entre modo automático y manual.

![Arquitectura](docs/img/arquitectura.png)

## Integrantes

| Integrante | Usuario GitHub | Módulo |
|---|---|---|
| Francisco Lata | fran0699 | Placa: sensores (HC-SR04, DHT22 y PIR), actuadores (LED RGB, buzzer y servo), reglas automáticas, circuito, capturas y zip de Wokwi |
| José Luna | Josamatsu19 | Placa: Wi-Fi, hora NTP, cliente MQTT, muestreo con `Timer`, interrupción del PIR, guardado local si se cae la conexión y `main.py` |
| Juan Vasquez | java0594 | Gateway en Python, SQLite, validaciones, scripts SQL, consultas de históricos y `requirements.txt` |
| Luis Barnett | Iambarnett | Adafruit IO (dashboard y botones), conexión del gateway con la nube, diagramas, documentación y README |

## Qué hace el sistema

| Función | Cómo lo hace | Dónde |
|---|---|---|
| Medir el llenado | HC-SR04: distancia al fondo convertida a % (contenedor de 100 cm) | `placa/sensores.py` |
| Detectar fuego | DHT22: temperatura en °C | `placa/sensores.py` |
| Detectar presencia | PIR con **interrupción** en los dos flancos: pide una lectura al instante | `placa/sensores.py`, `placa/main.py` |
| Mostrar el llenado | LED RGB: verde < 50 %, amarillo de 50 % a 79 %, rojo desde 80 % (siempre) | `placa/actuadores.py`, `placa/reglas.py` |
| Alarma de fuego | Buzzer encendido si la temperatura supera 60 °C (modo `auto`) | `placa/actuadores.py`, `placa/reglas.py` |
| Tapa automática | Servo: abre con presencia y cierra sin ella (modo `auto`) | `placa/actuadores.py`, `placa/reglas.py` |
| Lectura periódica | `Timer` cada 5 s | `placa/main.py` |
| Comunicación | MQTT con JSON, broker público EMQX; tópicos `/lecturas`, `/eventos`, `/comandos` y `/control` | `placa/conexion_mqtt.py`, `gateway/main.py` |
| Hora real | NTP al conectar el Wi-Fi; cada mensaje lleva `timestamp` UTC | `placa/red.py` |
| Sin conexión | Guarda hasta 50 lecturas en la placa y las reenvía al volver (evento `reconexion`) | `placa/almacenamiento.py` |
| Base de datos | SQLite con tablas `lecturas`, `eventos` y `comandos`, cada una con su timestamp | `gateway/base_datos.py`, `sql/` |
| Históricos | Menú en la terminal para consultar lecturas, eventos y comandos | `gateway/consultas.py`, `sql/consultas_historicos.sql` |
| Dashboard en la nube | Adafruit IO: medidores, gráfica, indicadores y texto | `gateway/nube.py`, [configuración](docs/configuracion_nube.md) |
| Control remoto | Botones de tapa, alarma y modo → gateway (agrega el token) → `/control` → placa | `gateway/nube.py`, `gateway/main.py`, `placa/main.py` |
| Seguridad | Token en cada orden, TLS hacia Adafruit IO y claves fuera del repositorio | `config.py`, `gateway/secretos.py` (no se sube) |

## Estructura del repositorio

| Carpeta / archivo | Contenido |
|---|---|
| `placa/` | Código MicroPython y circuito (`diagram.json`) del proyecto de Wokwi. Incluye `umqttsimple.py`, la librería MQTT oficial de MicroPython copiada sin cambios, porque el firmware de la Pico W no la trae |
| `gateway/` | Programa en Python que corre en la PC: MQTT, validaciones, SQLite y Adafruit IO |
| `gateway/secretos_ejemplo.py` | Plantilla de las claves de Adafruit IO (el archivo real, `secretos.py`, no se sube) |
| `sql/` | Script de creación de tablas y consultas de históricos |
| `docs/contrato.md` | Pines, tópicos, mensajes, reglas, funciones y dueño de cada archivo |
| `docs/arquitectura.md` | Diagrama de arquitectura, componentes y decisiones de diseño |
| `docs/flujo_datos.md` | Diagramas de flujo de datos: lecturas, órdenes y eventos |
| `docs/configuracion_nube.md` | Paso a paso para configurar Adafruit IO |
| `docs/img/` | Diagramas en imagen y capturas del circuito (`circuito_completo.png` y `circuito_funcionando.png`) |
| `docs/wokwi_contenedor.zip` | Proyecto de Wokwi exportado (los mismos archivos de `placa/`) |
| `requirements.txt` | Librerías del gateway |

## Cómo ejecutarlo

### Requisitos

- Python 3.12 o superior. Los comandos usan `py` (Windows); en Mac o Linux, `python3`, o `python` con el entorno virtual activado.
- Una cuenta de Adafruit IO con los 9 feeds y el dashboard: ver [docs/configuracion_nube.md](docs/configuracion_nube.md).
- Navegador con acceso a <https://wokwi.com>.

**Solo una persona a la vez** debe correr la placa y el gateway: todos usamos los mismos tópicos y la misma cuenta de Adafruit IO. Si dos lo corren a la vez, las lecturas se mezclan en el dashboard y cada botón llega a las dos placas.

### 1. Instalar las librerías del gateway

Desde la raíz del proyecto:

```powershell
py -m pip install -r requirements.txt
```

En Mac o Linux, conviene un entorno virtual:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

### 2. Configurar las claves de Adafruit IO

Crear `gateway/secretos.py` con el usuario y la clave (llave amarilla en io.adafruit.com). Detalles en [docs/configuracion_nube.md](docs/configuracion_nube.md#4-obtener-la-clave-y-crear-secretospy).

```powershell
Set-Content -Encoding ascii gateway\secretos.py 'ADAFRUIT_IO_USUARIO = "el_usuario"', 'ADAFRUIT_IO_CLAVE = "aio_la_clave"'
```

Para comprobar solo la nube, sin placa ni gateway: `py -m gateway.prueba_nube`.

### 3. Iniciar el gateway

```powershell
py -m gateway.main
```

Debe mostrar la conexión a EMQX con los tres tópicos suscritos y `Adafruit IO: conectado como <usuario>`. Se deja corriendo.

Después muestra un bloque por cada mensaje: `LECTURA RECIBIDA`, `EVENTO RECIBIDO`, `RESPUESTA DE COMANDO` u `ORDEN DESDE NUBE`, con las fechas en hora de Panamá. Por ejemplo, una lectura:

```text
========== LECTURA RECIBIDA ==========
Dispositivo: contenedor01
Fecha (Panama): 2026-12-01 13:29:36
Llenado: 82 %
Temperatura: 28.4 C
Presencia: Si
Color: rojo
Alarma: Apagada
Tapa: Abierta
Modo: auto

SQLite: Lectura almacenada correctamente.
Adafruit IO: 6 datos aceptados por MQTT.
=============================================
```

### 4. Iniciar la placa en Wokwi

1. Abrir el proyecto en Wokwi: <https://wokwi.com/projects/481809922737819649>
   (o crear un proyecto de Raspberry Pi Pico W con MicroPython y copiar ahí todos los archivos de `placa/`; `umqttsimple.py` va junto a los demás, porque Wokwi no permite carpetas).
2. Presionar **Start Simulation**. La consola debe mostrar la conexión a `Wokwi-GUEST`, la hora NTP y la conexión a EMQX.
3. Para cambiar las lecturas durante la simulación: clic en el HC-SR04 o en el DHT22 y mover los deslizadores; para la presencia, botón **Simulate Motion** del PIR.

### 5. Usar el dashboard

- Los medidores de llenado y temperatura se actualizan cada 15 s; el color, la alarma, la tapa y el modo, en cuanto cambian.
- **Tapa** y **Alarma**: aplican la orden y pasan la placa a modo manual (la regla del color sigue actuando).
- **Modo → Automático**: devuelve el control a las reglas.

### 6. Consultar el histórico

```powershell
py -m gateway.consultas
```

Muestra un menú para ver las lecturas, los eventos y los comandos guardados. También se pueden usar las consultas de `sql/consultas_historicos.sql`.

## Pruebas de integración

| Prueba | Pasos | Resultado esperado |
|---|---|---|
| A. Lecturas | Correr gateway y placa; esperar 1 minuto | Una fila en `lecturas` cada 5 s; en el dashboard, llenado y temperatura cada 15 s |
| B. Color por llenado | Bajar la distancia del HC-SR04 hasta pasar 50 % y luego 80 % | El LED pasa a amarillo y a rojo; eventos `regla_automatica`; el dashboard muestra el color nuevo |
| C. Alarma de fuego | Subir la temperatura del DHT22 sobre 60 °C | Suena el buzzer; evento `regla_automatica`; el indicador de alarma se enciende |
| D. Tapa por presencia | **Simulate Motion** en el PIR | La tapa se abre al instante (lectura pedida por la interrupción) y se cierra cuando el PIR vuelve a bajo; el dashboard lo muestra |
| E. Orden desde la nube | En el dashboard: **Tapa → Abrir**, luego **Modo → Automático** | La tapa se abre y el modo pasa a `manual`; `comandos` registra `ejecutado`; con Automático vuelven las reglas |
| F. Token inválido | Publicar a mano en `/control` con otro `auth_token` (por ejemplo, con MQTTX) | La placa no ejecuta; `comandos` registra `rechazado` / `token invalido` |
| G. Caída de conexión | Cortar la conexión **desde la placa**, dentro de la simulación de Wokwi, y luego restablecerla. No cortar el Internet de la PC: con eso la red simulada no vuelve en la misma simulación | La placa sigue midiendo y aplicando las reglas. Las lecturas de los primeros ~100 s se pierden (QoS 0: la placa aún no detecta la caída); después, la consola de Wokwi muestra `Lectura guardada localmente. Pendientes: N`. Al volver la conexión llegan las lecturas guardadas con su hora original y queda un evento `reconexion` en SQLite |

## Cómo trabajamos

- Antes de programar, lee [docs/contrato.md](docs/contrato.md): pines, tópicos, mensajes, reglas automáticas, funciones y dueño de cada archivo.
- Lo que vale es lo que está en `main`. Wokwi es solo para probar: cada uno usa su copia del proyecto.
- Cada integrante publica su código en su propia rama.
- Todos leemos el código de todos. Cualquier duda, consulta o cambio se atiende en la rama del dueño del archivo.
- Cuando no quede nada por cambiar y todos entendamos todo, fusionamos las ramas a `main`.
- El código se escribe para explicarlo proyectado:
  - Cada archivo empieza con un comentario corto: qué hace y con qué módulo se conecta.
  - Funciones cortas, que quepan en la pantalla, con un docstring que diga qué reciben y qué devuelven.
  - Nombres en español y descriptivos.
  - Pines, umbrales y tópicos solo en `config.py`.
  - Comentarios que explican el porqué, no el qué.
  - Nada "ingenioso": sin lambdas ni comprensiones anidadas.
