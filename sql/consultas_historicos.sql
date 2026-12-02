
-- consultas_historicos.sql
-- Consultas de historicos del Smart Waste IoT.
-- Las fechas se almacenan en UTC y se muestran
-- en hora de Panama (UTC-5).


-- 1. Consultar historico de lecturas

SELECT
    id,
    dispositivo,
    datetime(fecha, '-5 hours') AS fecha_panama,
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
    datetime(fecha, '-5 hours') AS fecha_panama,
    tipo,
    detalle
FROM eventos
ORDER BY fecha DESC, id DESC;


-- 3. Consultar historico de comandos

SELECT
    id,
    dispositivo,
    datetime(fecha, '-5 hours') AS fecha_panama,
    accion,
    valor,
    resultado,
    motivo
FROM comandos
ORDER BY fecha DESC, id DESC;
