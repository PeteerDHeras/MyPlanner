-- TiDB/MySQL. Aplicar DESPUÉS de 007_categorias_presupuestos_finanzas_tidb.sql.
-- Ejecutar las sentencias en orden. Conserva suscripciones, movimientos y saldos.
-- Este esquema no publica código: los cambios llegan a Render con el despliegue.
USE myplanner_db;

-- Las suscripciones y vencimientos anteriores se conservan como gastos.
ALTER TABLE finance_subscriptions ADD COLUMN IF NOT EXISTS tipo VARCHAR(10) NOT NULL DEFAULT 'expense';
ALTER TABLE finance_dues ADD COLUMN IF NOT EXISTS tipo VARCHAR(10) NOT NULL DEFAULT 'expense';
ALTER TABLE finance_profiles ADD COLUMN IF NOT EXISTS ingreso_categoria_id INT NULL;

-- frecuencia ya es VARCHAR(10) en 006: admite weekly, biweekly, monthly,
-- quarterly y yearly. La aplicación valida los valores; no hay que borrar ni
-- recrear estas tablas en TiDB. El cambio de CHECK de SQLite es solo local.

-- Ejecutar la fila sql_pendiente si aparece; no devuelve filas si ya existe la FK.
SELECT 'ALTER TABLE finance_profiles ADD CONSTRAINT fk_finance_profile_ingreso_categoria FOREIGN KEY (ingreso_categoria_id) REFERENCES categorias_evento(id) ON DELETE SET NULL;' AS sql_pendiente
WHERE NOT EXISTS (
    SELECT 1 FROM information_schema.key_column_usage
    WHERE constraint_schema=DATABASE() AND table_name='finance_profiles'
      AND column_name='ingreso_categoria_id' AND referenced_table_name='categorias_evento'
      AND referenced_column_name='id'
);

-- No se insertan nóminas ni gastos de ejemplo. La categoría de calendario
-- «Ingresos» se prepara por usuario al entrar en Finanzas; su color inicial es verde.
SELECT table_name,column_name,column_type,column_default
FROM information_schema.columns
WHERE table_schema=DATABASE()
  AND ((table_name IN ('finance_subscriptions','finance_dues') AND column_name='tipo')
       OR (table_name='finance_profiles' AND column_name='ingreso_categoria_id')
       OR (table_name='finance_subscriptions' AND column_name='frecuencia'))
ORDER BY table_name,column_name;
