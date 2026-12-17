-- TiDB/MySQL. Aplicar DESPUÉS de 009 y ANTES de desplegar recurrentes independientes.
-- Conserva reglas, fechas, importes, notas y los movimientos antiguos vinculados.
USE myplanner_db;

ALTER TABLE finance_subscriptions ADD COLUMN IF NOT EXISTS eliminada TINYINT NOT NULL DEFAULT 0;
ALTER TABLE finance_dues ADD COLUMN IF NOT EXISTS estado VARCHAR(10) NOT NULL DEFAULT 'pending';
ALTER TABLE finance_dues ADD COLUMN IF NOT EXISTS importe_real BIGINT NULL;
ALTER TABLE finance_dues ADD COLUMN IF NOT EXISTS fecha_real DATE NULL;

-- Los DDL anteriores no forman parte de esta transacción de datos.
-- Copia única de confirmaciones anteriores, con su estado y valores reales.
-- Los registros de finance_entries NO se borran: el código deja de mostrarlos
-- y de contarlos cuando están vinculados a un vencimiento de la misma cuenta.
START TRANSACTION;
UPDATE finance_dues d
JOIN finance_subscriptions s ON s.id=d.suscripcion_id
JOIN finance_entries e ON e.id=d.movimiento_id AND e.usuario_id=s.usuario_id AND e.tipo=d.tipo
SET d.estado=e.estado,d.importe_real=e.importe,d.fecha_real=e.fecha,
    d.concepto=e.concepto,d.categoria_financiera_id=e.categoria_financiera_id
WHERE d.importe_real IS NULL AND d.fecha_real IS NULL;
COMMIT;

-- Repetir el script no sobrescribe confirmaciones o correcciones posteriores.
SELECT table_name,column_name,column_type,column_default
FROM information_schema.columns WHERE table_schema=DATABASE()
AND ((table_name='finance_subscriptions' AND column_name='eliminada')
 OR (table_name='finance_dues' AND column_name IN ('estado','importe_real','fecha_real')))
ORDER BY table_name,column_name;
