# Smart Waste IoT — Contenedor de residuos inteligente

Sistema IoT que monitorea y controla un contenedor de residuos urbanos simulado en Wokwi. Proyecto final de Desarrollo de Software VIII, Universidad Tecnológica de Panamá.

La Raspberry Pi Pico W mide qué tan lleno está el contenedor, vigila la temperatura por si hay fuego y detecta cuando alguien se acerca. Según eso, cambia el color de un LED, hace sonar una alarma y abre o cierra la tapa. Envía todo por MQTT a un gateway en Python, que lo guarda en SQLite y lo muestra en un dashboard de Adafruit IO. Desde el dashboard se puede abrir y cerrar la tapa, encender y apagar la alarma y cambiar entre modo automático y manual.

## Integrantes

| Integrante | Usuario GitHub | Módulo |
|---|---|---|
| Francisco Lata | fran0699 | Placa: sensores (HC-SR04, DHT22 y PIR), actuadores (LED RGB, buzzer y servo), reglas automáticas y circuito |
| José Luna | Josamatsu19 | Placa: Wi-Fi, hora NTP, cliente MQTT, muestreo con `Timer`, interrupción del PIR, guardado local si se cae la conexión y `main.py` |
| Juan Vasquez | java0594 | Gateway en Python, SQLite, validaciones, scripts SQL, consultas de históricos y `requirements.txt` |
| Luis Barnett | Iambarnett | Adafruit IO (dashboard y botones), conexión del gateway con la nube, diagramas, documentación y README |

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
