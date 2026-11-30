-- Crea las tablas de SQLite del proyecto Smart Waste IoT.
-- Almacena lecturas, eventos y resultados de comandos MQTT.

CREATE TABLE IF NOT EXISTS lecturas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    dispositivo TEXT NOT NULL,
    fecha TEXT NOT NULL,
    llenado INTEGER,
    temperatura REAL,
    presencia INTEGER NOT NULL,
    color TEXT NOT NULL,
    alarma INTEGER NOT NULL,
    tapa INTEGER NOT NULL,
    modo TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS eventos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    dispositivo TEXT NOT NULL,
    fecha TEXT NOT NULL,
    tipo TEXT NOT NULL,
    detalle TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS comandos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    dispositivo TEXT NOT NULL,
    fecha TEXT NOT NULL,
    accion TEXT NOT NULL,
    valor TEXT NOT NULL,
    resultado TEXT NOT NULL,
    motivo TEXT NOT NULL
);