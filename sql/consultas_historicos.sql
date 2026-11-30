-- consultas_historicos.sql
-- Consultas de historicos del Smart Waste IoT.


-- 1. Consultar historico de lecturas

SELECT
    id,
    dispositivo,
    fecha,
    llenado,
    temperatura,
    presencia,
    color,
    alarma,
    tapa,
    modo
FROM lecturas
ORDER BY fecha DESC, id DESC;


-- 2. Consultar historico de eventos

SELECT
    id,
    dispositivo,
    fecha,
    tipo,
    detalle
FROM eventos
ORDER BY fecha DESC, id DESC;


-- 3. Consultar historico de comandos

SELECT
    id,
    dispositivo,
    fecha,
    accion,
    valor,
    resultado,
    motivo
FROM comandos
ORDER BY fecha DESC, id DESC;