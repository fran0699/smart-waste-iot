# Configuración de la nube (Adafruit IO)

Pasos para dejar listo el dashboard y conectar el gateway. Se hace una sola vez y toma unos 20 minutos.

## 1. Crear la cuenta

1. Entrar a <https://io.adafruit.com> y crear una cuenta gratis nueva, solo para este proyecto.
2. El plan gratis alcanza: 10 feeds, 5 dashboards, 30 datos por minuto y 30 días de historial. Usamos 9 feeds y 1 dashboard.

Va en una cuenta propia porque cada cuenta gratis tiene solo 10 feeds.

## 2. Crear los feeds

Un feed es una serie de valores con su fecha y hora. En **Feeds → New Feed**, crear estos nueve con el nombre exacto (en minúsculas y con guiones):

| Feed | Quién escribe | Qué guarda | Valores |
|---|---|---|---|
| `llenado` | Gateway | Qué tan lleno está el contenedor | 0 a 100 % |
| `temperatura` | Gateway | Temperatura del DHT22 | número en °C, ej. `28.4` |
| `estado-color` | Gateway | Color que muestra el LED | `verde` / `amarillo` / `rojo` |
| `estado-alarma` | Gateway | Estado real del buzzer | `1` sonando, `0` apagado |
| `estado-tapa` | Gateway | Estado real de la tapa | `1` abierta, `0` cerrada |
| `estado-modo` | Gateway | Modo de la placa | `auto` / `manual` |
| `control-tapa` | Botón del dashboard | Orden para la tapa | `ON` abrir / `OFF` cerrar |
| `control-alarma` | Botón del dashboard | Orden para la alarma | `ON` / `OFF` |
| `control-modo` | Botón del dashboard | Orden de modo | `auto` / `manual` |

Estos nombres están en `gateway/config.py` (`FEED_...`). Si se cambia uno en Adafruit IO, hay que cambiarlo también ahí. Para confirmar la clave (*key*) de un feed: abrir el feed → **Feed Info**.

`presencia` no tiene feed: se guarda en SQLite y en el dashboard se ve a través de la tapa (contrato, sección 6).

> **Por qué hay feeds de estado y de control por separado:** si el botón y el estado fueran el mismo feed, cada vez que el gateway publica el estado lo recibiría de vuelta como si fuera una orden, y la placa pasaría a modo manual sola. Además, así el indicador muestra lo que la placa hizo y no lo que el botón pidió.

**Atajo (Mac o Linux):** con `gateway/secretos.py` ya creado (paso 4), este comando revisa qué feeds hay y crea los que faltan:

```bash
python - <<'EOF'
import json
import urllib.request
from gateway import config, secretos

URL = "https://io.adafruit.com/api/v2/" + secretos.ADAFRUIT_IO_USUARIO + "/feeds"
CABECERAS = {"X-AIO-Key": secretos.ADAFRUIT_IO_CLAVE, "Content-Type": "application/json"}

def pedir(datos=None):
    cuerpo = None if datos is None else json.dumps(datos).encode()
    solicitud = urllib.request.Request(URL, data=cuerpo, headers=CABECERAS)
    with urllib.request.urlopen(solicitud) as respuesta:
        return json.load(respuesta)

NECESARIOS = [
    config.FEED_LLENADO, config.FEED_TEMPERATURA,
    config.FEED_ESTADO_COLOR, config.FEED_ESTADO_ALARMA, config.FEED_ESTADO_TAPA, config.FEED_ESTADO_MODO,
    config.FEED_CONTROL_TAPA, config.FEED_CONTROL_ALARMA, config.FEED_CONTROL_MODO,
]
existentes = [feed["key"] for feed in pedir()]
for nombre in NECESARIOS:
    if nombre in existentes:
        print("ya existe:", nombre)
    else:
        pedir({"feed": {"name": nombre, "key": nombre}})
        print("CREADO:   ", nombre)
print("Total de feeds en la cuenta:", len(pedir()), "(deben ser 9)")
EOF
```

## 3. Crear el dashboard

1. **Dashboards → New Dashboard**. Nombre: `Contenedor`. Descripción: `Proyecto final - DS8`.
2. Abrir el dashboard, ícono del engranaje → **Create New Block**. Por cada bloque: elegir el tipo, marcar el feed, **Next step**, llenar la configuración y **Create block**.

### Bloques de monitoreo (solo muestran datos)

| Bloque | Tipo | Feed | Configuración |
|---|---|---|---|
| Llenado | Gauge | `llenado` | Min 0, Max 100, Label `%`. High Warning `80` |
| Temperatura | Gauge | `temperatura` | Min 0, Max 80, Label `°C`. High Warning `60` |
| Historial | Line Chart | `llenado` y `temperatura` | Show History: 1 hour. Y-Axis Min 0, Max 100 |
| Color del LED | Text | `estado-color` | Font size grande |
| Alarma | Indicator | `estado-alarma` | Condición `=` `1`. On Color rojo, Off Color gris |
| Tapa abierta | Indicator | `estado-tapa` | Condición `=` `1`. On Color verde, Off Color gris |

En los dos indicadores, apagado es **gris**. Encendido, la alarma va en **rojo** porque avisa de un peligro (posible fuego); la tapa abierta va en **verde** porque es su funcionamiento normal.
| Modo actual | Text | `estado-modo` | Font size grande |

Los avisos de los medidores (80 % y 60 °C) son los mismos umbrales de `placa/config.py`: el medidor cambia de color cuando el LED se pone rojo o cuando suena la alarma de fuego.

### Bloques de control (envían órdenes)

| Bloque | Tipo | Feed | Button On Text / Value | Button Off Text / Value |
|---|---|---|---|---|
| Tapa | Toggle | `control-tapa` | `Abrir` / `ON` | `Cerrar` / `OFF` |
| Alarma | Toggle | `control-alarma` | `Encender` / `ON` | `Apagar` / `OFF` |
| Modo | Toggle | `control-modo` | `Automático` / `auto` | `Manual` / `manual` |

Los **Value** deben ser exactamente esos: son los que `nube.py` sabe traducir. Los **Text** son solo lo que se ve en el botón.

3. Ordenar los bloques arrastrándolos (sugerencia: medidores arriba, gráfica al medio, indicadores y botones abajo) y presionar **Save Layout**.
4. Opcional, para que el profesor lo vea sin cuenta: en el engranaje, abrir la privacidad del dashboard y marcarlo como público. Los visitantes solo ven los datos.

El LED no tiene botón: siempre muestra el llenado (contrato, sección 4).

## 4. Obtener la clave y crear `secretos.py`

1. En Adafruit IO, presionar el ícono de la **llave amarilla** (arriba a la derecha). Aparecen el **Username** y la **Active Key** (empieza con `aio_`).
2. Crear `gateway/secretos.py` desde la raíz del proyecto, con el usuario y la clave reales:

   Windows (PowerShell):
   ```powershell
   Set-Content -Encoding ascii gateway\secretos.py 'ADAFRUIT_IO_USUARIO = "el_usuario"', 'ADAFRUIT_IO_CLAVE = "aio_la_clave"'
   ```

   Mac o Linux:
   ```bash
   printf 'ADAFRUIT_IO_USUARIO = "el_usuario"\nADAFRUIT_IO_CLAVE = "aio_la_clave"\n' > gateway/secretos.py
   ```

   (o copiar `gateway/secretos_ejemplo.py` como `secretos.py` y editar los dos valores).

3. Comprobar que Git **no** lo vea: `git check-ignore -v gateway/secretos.py` debe responder con la línea de `.gitignore`.

La clave se pasa a los compañeros solo por mensaje privado, nunca en el repositorio ni en el chat del grupo. Si se filtra, en la ventana de la llave se presiona **Regenerate Key** y cada uno actualiza su `secretos.py`.

## 5. Probar la nube sin la placa ni el gateway

```powershell
py -m pip install -r requirements.txt
py -m gateway.prueba_nube
```
(en Mac o Linux: `python -m pip install -r requirements.txt` y `python -m gateway.prueba_nube`, con el entorno virtual activado).

Resultado esperado:

```text
Adafruit IO: conectando a io.adafruit.com:8883
Adafruit IO: conectado como el_usuario
Adafruit IO: escuchando los botones control-tapa, control-alarma, control-modo
Lectura 1 | llenado 5 % | temperatura 30.1 | tapa cerrada | Adafruit IO: 6 datos
Lectura 2 | llenado 10 % | temperatura 27.2 | tapa cerrada | Adafruit IO: 0 datos
Lectura 3 | llenado 15 % | temperatura 27.6 | tapa abierta | Adafruit IO: 1 datos
Lectura 4 | llenado 20 % | temperatura 31.6 | tapa abierta | Adafruit IO: 2 datos
```

- La primera lectura manda los 6 datos (2 sensores y 4 estados).
- Después, los estados salen solo cuando cambian (la tapa en la lectura 3) y los sensores cada 15 s (lectura 4).
- Al presionar un botón del dashboard, la terminal muestra la orden traducida, en el mismo formato que el gateway:

  ```text
  ========= ORDEN DESDE NUBE =========
  Accion: tapa
  Valor: True
  (el gateway la publicaría en /control con el token)
  ```

Las órdenes solo llegan mientras el programa corre: un botón presionado antes de iniciarlo no se ejecuta después.

## 6. Cómo lo usa el gateway

`gateway/main.py` (Juan) solo necesita dos llamadas, definidas en `docs/contrato.md`, sección 6:

```python
from gateway import nube

def al_recibir_comando(accion, valor):
    """nube.py la llama cuando alguien presiona un botón del dashboard."""
    mostrar_orden_control(accion, valor)          # bloque ORDEN DESDE NUBE
    return publicar_orden_control(cliente_emqx, accion, valor)

nube.conectar(al_recibir_comando)   # una vez, al arrancar

# ...y dentro del manejo de cada mensaje válido de /lecturas, después de guardarlo:
nube.enviar_lectura(datos)

# ...y al cerrar el gateway (Ctrl+C):
nube.desconectar()
```

Respuestas a lo que había que coordinar:

| Tema | Cómo queda |
|---|---|
| Qué devuelve `conectar()` | Nada. No bloquea: abre su propio hilo (`loop_start`) y reconecta solo si se cae Internet. Lanza `RuntimeError` con la solución si falta `secretos.py` o tiene la clave de ejemplo. |
| Qué devuelve `enviar_lectura()` | Cuántos datos publicó: 0 si no tocaba enviar nada o si no hay conexión. Nunca lanza error por falta de red, así que no detiene el guardado en SQLite. No modifica el diccionario. |
| Cómo saber si la nube está conectada | `nube.hay_conexion()` devuelve `True` o `False`. Además, `nube.py` muestra en la terminal cada desconexión, rechazo de clave, error o límite de Adafruit IO. |
| Quién muestra qué en la consola | El gateway muestra un bloque por mensaje (`LECTURA RECIBIDA`, `EVENTO RECIBIDO`, `RESPUESTA DE COMANDO`, `ORDEN DESDE NUBE`) y, con el número que devuelve `enviar_lectura()`, cuántos datos salieron a Adafruit IO. `nube.py` solo muestra conexión, desconexión y errores, siempre con el prefijo `Adafruit IO:`. |
| Cómo cerrar el cliente de Adafruit IO | `nube.desconectar()`, por ejemplo en el `finally` del `Ctrl+C`. |
| Sensores en `None` | No se publican: un `None` no es un cero. Si los dos vienen en `None`, no cuenta como envío y el siguiente valor válido sale de inmediato. |
| Órdenes viejas al reconectar | No pasan: Adafruit IO no reenvía el último valor de un feed al suscribirse (solo con `/get`, que `nube.py` no usa). |
| EMQX disponible antes de aceptar órdenes | Llamar a `nube.conectar()` después de conectar el cliente de EMQX. Si aun así llega una orden sin conexión con EMQX, la función del gateway puede ignorarla y mostrarlo; un error dentro de ella no detiene a `nube.py`. |
| Archivo de credenciales | `gateway/secretos.py` (en `.gitignore`); la plantilla es `gateway/secretos_ejemplo.py`. |

Más detalles:
- `al_recibir_comando` se ejecuta en el hilo de `nube.py`. Publicar con paho desde otro hilo es seguro.
- Recibe siempre los tipos del contrato: `bool` para `tapa` y `alarma`, `str` (`"auto"`/`"manual"`) para `modo`.
- `nube.py` no agrega librerías: usa `paho-mqtt`, que ya está en `requirements.txt`.

## 7. Problemas comunes

| Mensaje en la terminal | Causa | Solución |
|---|---|---|
| `Falta gateway/secretos.py` | No se creó el archivo | Paso 4 |
| `gateway/secretos.py todavía tiene la clave de ejemplo` | Se copió pero no se editó | Escribir la Active Key real |
| `Adafruit IO: conexión rechazada (Bad user name or password)` | Usuario o clave mal escritos, o la clave se regeneró | Copiarlos otra vez desde la llave amarilla |
| `Adafruit IO: límite de envíos alcanzado: …` | Más de 30 datos por minuto (otro programa usa la misma cuenta, o muchos clics) | Esperar un minuto; que solo una persona corra el gateway a la vez |
| `Adafruit IO: error reportado: …` | Un feed no existe o tiene otro nombre | Revisar los nombres del paso 2 contra `gateway/config.py` |
| `Adafruit IO: valor no reconocido en control-modo -> ON (se ignora)` | El toggle de modo quedó con los valores por defecto | Editar el bloque: On Value `auto`, Off Value `manual` |
| `CERTIFICATE_VERIFY_FAILED` o se queda en `Adafruit IO: conectando…` | La red bloquea el puerto 8883 o inspecciona TLS | Probar con otra red; solo para probar, cambiar `ADAFRUIT_PUERTO` a `1883` en `gateway/config.py` |
