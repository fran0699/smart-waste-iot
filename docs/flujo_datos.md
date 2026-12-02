# Flujo de datos

Recorrido de cada tipo de mensaje, desde que se genera hasta que se guarda o se ejecuta. Los tópicos completos empiezan con `utp/fisc/ds8/fran0699/contenedor`; aquí se escribe solo el final (`/lecturas`, `/control`…). El formato exacto de cada mensaje está en [contrato.md](contrato.md), sección 4.

## Resumen

![Resumen del flujo de datos](img/flujo_resumen.png)

| # | Mensaje | Origen → destino | Tópico o feed | Dónde queda |
|---|---|---|---|---|
| 1 | Lectura de sensores y estado de los actuadores | Placa → gateway → nube | `/lecturas` → feeds `llenado`, `temperatura`, `estado-*` | Tabla `lecturas` y dashboard |
| 2 | Evento de una regla o reconexión | Placa → gateway | `/eventos` | Tabla `eventos` |
| 3 | Orden del dashboard | Nube → gateway → placa | feeds `control-*` → `/control` | Se ejecuta en la placa |
| 4 | Resultado de la orden | Placa → gateway | `/comandos` | Tabla `comandos` |

<details>
<summary>Código Mermaid del resumen</summary>

```mermaid
flowchart LR
    P["Pico W"] -- "1 /lecturas" --> G["Gateway"]
    P -- "2 /eventos" --> G
    P -- "4 /comandos" --> G
    G -- "3 /control" --> P
    G -- "guarda 1, 2, 4" --> DB[("SQLite")]
    G -- "1 estados al cambiar<br/>sensores cada 15 s" --> A["Adafruit IO"]
    A -- "3 botones" --> G
```

</details>

## 1. Lectura: de los sensores al dashboard

![Flujo de una lectura](img/flujo_lectura.png)

1. **Algo pide una lectura.** El `Timer` lo hace cada 5 s; la interrupción del PIR, en el momento en que su salida sube (alguien se acerca) o baja (5 s después del último movimiento, en Wokwi). Los dos solo piden la lectura; la hace el mismo ciclo de lectura del bucle principal.
2. **La placa lee los sensores** (`leer_sensores()`): llenado en %, temperatura en °C y presencia. Si el HC-SR04 o el DHT22 no responden, ese valor es `null`.
3. **Aplica las reglas** (`aplicar_reglas(lectura, modo)`): el color siempre; la alarma y la tapa, solo en modo `auto`. Cada actuador que cambia se publica como evento `regla_automatica` en `/eventos`.
4. **Publica el JSON** en `/lecturas`, con la hora NTP en `timestamp` y el estado de los actuadores (`color`, `alarma`, `tapa`) y el `modo`.
5. **El gateway lo recibe de EMQX, lo valida y lo guarda** en la tabla `lecturas`, `presencia` incluida.
6. **El gateway llama a `nube.enviar_lectura(lectura)`**:
   - Los estados que cambiaron salen al instante.
   - `llenado` y `temperatura` salen si pasaron 15 s desde el último envío de sensores; un `null` no se envía.
   - `presencia` no va a la nube: en el dashboard se ve a través de la tapa.
7. **El dashboard se actualiza solo**: Adafruit IO avisa al navegador cuando un feed cambia.

<details>
<summary>Código Mermaid</summary>

```mermaid
sequenceDiagram
    autonumber
    participant T as Timer 5 s o PIR
    participant P as Pico W
    participant E as EMQX
    participant G as gateway/main.py
    participant D as SQLite
    participant N as gateway/nube.py
    participant A as Adafruit IO

    T->>P: pide una lectura
    P->>P: leer_sensores() y aplicar_reglas(lectura, modo)
    P->>E: /lecturas {llenado, temperatura, presencia, color, alarma, tapa, modo}
    E->>G: mensaje JSON
    G->>G: valida campos, tipos y rangos
    G->>D: guarda en la tabla lecturas
    G->>N: enviar_lectura(lectura)
    N->>A: estado-color, estado-alarma, estado-tapa, estado-modo (solo los que cambiaron)
    alt pasaron 15 s desde el último envío de sensores
        N->>A: llenado y temperatura (sin los que vienen en null)
    end
    A-->>A: el dashboard se actualiza
```

</details>

## 2. Orden: de un botón del dashboard a la placa

![Flujo de una orden](img/flujo_orden.png)

1. **El usuario presiona el toggle "Tapa"** del dashboard. Adafruit IO escribe `ON` en el feed `control-tapa`.
2. **`nube.py` lo recibe** (está suscrito a los 3 feeds `control-*`) y lo traduce al formato del contrato: `ON` → `("tapa", True)`.
3. **`nube.py` llama a `al_recibir_comando("tapa", True)`**, la función que le pasó el gateway al conectarse.
4. **El gateway valida la orden, agrega el token** y publica en `/control`: `{"auth_token": "CONTENEDOR_DS8_2026", "accion": "tapa", "valor": true}`.
5. **La placa revisa el token y la acción.** Si algo falla, responde `rechazado` con el motivo (`token invalido`, `accion desconocida` o `mensaje no es JSON`).
6. **Si es válida, abre la tapa y pasa a modo `manual`**: las reglas de alarma y tapa dejan de actuar para no deshacer la orden. La regla del color sigue.
7. **La placa publica el resultado** en `/comandos` (sin el token) y el gateway lo guarda en la tabla `comandos`.
8. **En la siguiente lectura**, `estado-tapa` = 1 y `estado-modo` = `manual` confirman el cambio en el dashboard. Como los estados se envían al cambiar, se ve en unos 5 s como máximo.

| Botón | Feed | Valor que manda | Lo que recibe el gateway |
|---|---|---|---|
| Tapa | `control-tapa` | `ON` / `OFF` | `("tapa", True)` abrir / `("tapa", False)` cerrar |
| Alarma | `control-alarma` | `ON` / `OFF` | `("alarma", True)` / `("alarma", False)` |
| Modo | `control-modo` | `auto` / `manual` | `("modo", "auto")` / `("modo", "manual")` |

- Los valores se comparan como texto; nunca se usa `bool("false")`, que daría `True`.
- Si llega un valor que no está en la tabla, `nube.py` lo muestra en la terminal y no llama al gateway.
- El LED no tiene botón: siempre muestra el llenado.
- Las órdenes solo llegan si el gateway está corriendo en ese momento: Adafruit IO no reenvía el último valor de un feed al suscribirse, así que al reconectar no se ejecutan órdenes viejas.

<details>
<summary>Código Mermaid</summary>

```mermaid
sequenceDiagram
    autonumber
    actor U as Usuario
    participant A as Adafruit IO
    participant N as gateway/nube.py
    participant G as gateway/main.py
    participant E as EMQX
    participant P as Pico W
    participant D as SQLite

    U->>A: presiona el toggle Tapa
    A->>N: feed control-tapa = "ON"
    N->>N: traducir_comando() → ("tapa", True)
    N->>G: al_recibir_comando("tapa", True)
    G->>E: /control {auth_token, accion: "tapa", valor: true}
    E->>P: orden
    alt token y acción correctos
        P->>P: abre la tapa y pasa a modo manual
        P->>E: /comandos {resultado: "ejecutado"}
    else token incorrecto, acción desconocida o no es JSON
        P->>E: /comandos {resultado: "rechazado", motivo}
    end
    E->>G: resultado
    G->>D: guarda en la tabla comandos
    Note over P,A: En la siguiente lectura (≤ 5 s): estado-tapa = 1, estado-modo = manual
```

</details>

## 3. Eventos: reglas automáticas y reconexiones

![Flujo de los eventos](img/flujo_eventos.png)

- **Regla automática.** Cada actuador que cambia por una regla genera un texto, por ejemplo `"Llenado 82 %: LED en rojo"`, `"Temperatura 63.5 C mayor que 60.0 C: posible fuego, alarma encendida"` o `"Presencia detectada: tapa abierta"`. La placa lo publica en `/eventos` con `tipo = "regla_automatica"`.
- **Reconexión.** Si se cae el Wi-Fi, la placa guarda las lecturas en `pendientes.json` (hasta 50). Al volver la conexión las reenvía, cada una con la hora en que se midió, y publica un evento `tipo = "reconexion"`, por ejemplo `"Se reenviaron 4 lecturas guardadas"`.
  - Las lecturas van con QoS 0, que no espera confirmación. Mientras la placa no detecta la caída (unos 100 s, hasta que un envío da error), cada lectura se da por enviada y se pierde; desde ese momento se guardan en la flash.
  - En Wokwi el reenvío se ve si la conexión se corta desde la placa, dentro de la simulación. Si la PC pierde Internet, la red simulada no vuelve dentro de la misma simulación y el reenvío no llega a verse.

El gateway guarda los dos tipos en la tabla `eventos`.

<details>
<summary>Código Mermaid</summary>

```mermaid
sequenceDiagram
    autonumber
    participant P as Pico W
    participant L as pendientes.json
    participant E as EMQX
    participant G as Gateway
    participant D as SQLite

    Note over P: Regla automática
    P->>P: aplicar_reglas() pone el LED en rojo
    P->>E: /eventos {tipo: "regla_automatica", detalle: "Llenado 82 %: LED en rojo"}
    E->>G: evento
    G->>D: guarda en la tabla eventos

    Note over P: Se cae el Wi-Fi
    P->>L: guarda cada lectura con su timestamp
    Note over P: Vuelve el Wi-Fi
    L-->>P: lecturas guardadas
    P->>E: /lecturas (una por cada lectura guardada)
    P->>E: /eventos {tipo: "reconexion", detalle: "Se reenviaron N lecturas guardadas"}
    E->>G: lecturas y evento
    G->>D: guarda en lecturas y en eventos
```

</details>

## Presupuesto de datos en Adafruit IO

El plan gratis acepta **30 datos por minuto** y **10 feeds**; usamos 9.

| Qué | Cuándo | Datos por minuto |
|---|---|---|
| Sensores (`llenado`, `temperatura`) | Como máximo cada 15 s | hasta 8 |
| Estados (`color`, `alarma`, `tapa`, `modo`) | Solo cuando cambian | depende del uso; cada vez que alguien se acerca y se aleja son 2 (tapa abierta y cerrada) |
| Clics en los botones del dashboard | Cuando alguien presiona uno | 1 por clic |

En uso normal quedan muy por debajo de 30. Si Adafruit IO limita los envíos, `nube.py` lo muestra en la terminal (`Adafruit IO limitó los envíos: …`).
