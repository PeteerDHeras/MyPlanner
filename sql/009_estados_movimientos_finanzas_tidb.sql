-- TiDB/MySQL. Aplicar DESPUÉS de 008, ANTES de desplegar los estados financieros.
-- Conserva IDs, importes, fechas, vínculos con recurrentes y todos los datos.
-- Los movimientos existentes conservan su tratamiento como confirmados.
-- DDL: ejecutar de forma independiente, no dentro de una transacción de datos.
USE myplanner_db;

ALTER TABLE finance_entries
    ADD COLUMN IF NOT EXISTS estado VARCHAR(10) NOT NULL DEFAULT 'completed';

-- Valores de aplicación: pending = pendiente; completed = recibido/pagado según tipo.
-- Solo completed con fecha de hoy o anterior cuenta en el saldo efectivo.
-- Cambiar a pending conserva el registro y lo retira del saldo y gasto realizado.
SELECT column_name,column_type,is_nullable,column_default
FROM information_schema.columns
WHERE table_schema=DATABASE() AND table_name='finance_entries' AND column_name='estado';
