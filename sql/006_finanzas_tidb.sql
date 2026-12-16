-- FINANZAS: versión para TiDB/MySQL. NO usar dev_finance_schema.sql en TiDB.
-- Preparar el esquema no publica código: Finanzas llega a Render con el despliegue.
-- Requisito: las tablas usuario, eventos y categorias_evento de MyPlanner ya existen.
-- Ejecutar las sentencias de una en una. No borra tablas, cuentas ni movimientos.
-- CREATE TABLE IF NOT EXISTS conserva las tablas que pudieran haberse creado antes.
-- Los importes son céntimos enteros BIGINT, para conservar el rango admitido por la app.
USE myplanner_db;

CREATE TABLE IF NOT EXISTS finance_profiles (
    usuario_id INT NOT NULL PRIMARY KEY,
    saldo_inicial BIGINT NOT NULL DEFAULT 0,
    gasto_categoria_id INT NULL,
    CONSTRAINT fk_finance_profile_usuario FOREIGN KEY (usuario_id) REFERENCES usuario(id) ON DELETE CASCADE,
    CONSTRAINT fk_finance_profile_categoria FOREIGN KEY (gasto_categoria_id) REFERENCES categorias_evento(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS finance_entries (
    id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    usuario_id INT NOT NULL,
    tipo VARCHAR(10) NOT NULL,
    concepto VARCHAR(100) NOT NULL,
    importe BIGINT NOT NULL,
    fecha DATE NOT NULL,
    categoria VARCHAR(50) NOT NULL DEFAULT '',
    notas VARCHAR(500) NOT NULL DEFAULT '',
    KEY ix_finance_entries_owner_date (usuario_id, fecha),
    CONSTRAINT fk_finance_entry_usuario FOREIGN KEY (usuario_id) REFERENCES usuario(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS finance_subscriptions (
    id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    usuario_id INT NOT NULL,
    nombre VARCHAR(100) NOT NULL,
    importe BIGINT NOT NULL,
    frecuencia VARCHAR(10) NOT NULL,
    primera_fecha DATE NOT NULL,
    fecha_fin DATE NULL,
    calendario TINYINT NOT NULL DEFAULT 1,
    activa TINYINT NOT NULL DEFAULT 1,
    KEY ix_finance_subscription_usuario (usuario_id),
    CONSTRAINT fk_finance_subscription_usuario FOREIGN KEY (usuario_id) REFERENCES usuario(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS finance_dues (
    id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    suscripcion_id INT NOT NULL,
    fecha DATE NOT NULL,
    importe BIGINT NOT NULL,
    concepto VARCHAR(100) NOT NULL,
    evento_id INT NULL,
    movimiento_id INT NULL,
    UNIQUE KEY uq_finance_due_subscription_date (suscripcion_id, fecha),
    CONSTRAINT fk_finance_due_subscription FOREIGN KEY (suscripcion_id) REFERENCES finance_subscriptions(id) ON DELETE CASCADE,
    CONSTRAINT fk_finance_due_evento FOREIGN KEY (evento_id) REFERENCES eventos(id) ON DELETE SET NULL,
    CONSTRAINT fk_finance_due_movimiento FOREIGN KEY (movimiento_id) REFERENCES finance_entries(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS finance_goals (
    id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    usuario_id INT NOT NULL,
    nombre VARCHAR(100) NOT NULL,
    objetivo BIGINT NOT NULL,
    archivada TINYINT NOT NULL DEFAULT 0,
    KEY ix_finance_goal_usuario (usuario_id),
    CONSTRAINT fk_finance_goal_usuario FOREIGN KEY (usuario_id) REFERENCES usuario(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS finance_savings (
    id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    objetivo_id INT NOT NULL,
    importe BIGINT NOT NULL,
    fecha DATE NOT NULL,
    KEY ix_finance_saving_objetivo (objetivo_id),
    CONSTRAINT fk_finance_saving_objetivo FOREIGN KEY (objetivo_id) REFERENCES finance_goals(id) ON DELETE CASCADE
);

-- Compatibilidad con tablas que pudieran haberse creado al ejecutar el script SQLite.
-- Ampliar estos enteros conserva sus valores. Los tipos y valores se validan también en la app.
ALTER TABLE finance_profiles MODIFY COLUMN saldo_inicial BIGINT NOT NULL DEFAULT 0;
ALTER TABLE finance_entries MODIFY COLUMN importe BIGINT NOT NULL;
ALTER TABLE finance_subscriptions MODIFY COLUMN importe BIGINT NOT NULL;
ALTER TABLE finance_dues MODIFY COLUMN importe BIGINT NOT NULL;
ALTER TABLE finance_goals MODIFY COLUMN objetivo BIGINT NOT NULL;
ALTER TABLE finance_savings MODIFY COLUMN importe BIGINT NOT NULL;

CREATE INDEX IF NOT EXISTS ix_finance_entries_owner_date ON finance_entries (usuario_id, fecha);
CREATE INDEX IF NOT EXISTS ix_finance_subscription_usuario ON finance_subscriptions (usuario_id);
CREATE INDEX IF NOT EXISTS ix_finance_goal_usuario ON finance_goals (usuario_id);
CREATE INDEX IF NOT EXISTS ix_finance_saving_objetivo ON finance_savings (objetivo_id);
CREATE UNIQUE INDEX IF NOT EXISTS uq_finance_due_subscription_date ON finance_dues (suscripcion_id, fecha);

-- COMPROBACIÓN: deben aparecer estas seis tablas.
SELECT table_name
FROM information_schema.tables
WHERE table_schema = DATABASE()
  AND table_name IN ('finance_profiles', 'finance_entries', 'finance_subscriptions',
                     'finance_dues', 'finance_goals', 'finance_savings')
ORDER BY table_name;

-- REPARACIÓN OPCIONAL DE RELACIONES AUSENTES:
-- CREATE TABLE IF NOT EXISTS no cambia relaciones de una tabla que ya existía.
-- Esta consulta solo GENERA el SQL de las claves foráneas que falten.
-- Si devuelve filas en sql_pendiente, copiar y ejecutar cada sentencia resultante.
-- Si no devuelve filas, las nueve relaciones ya están definidas.
-- Si al añadir una relación aparece un error por datos existentes, conservar los
-- datos y revisar el error; no borrar tablas ni desactivar FOREIGN_KEY_CHECKS.
SELECT CONCAT(
    'ALTER TABLE `', r.tabla, '` ADD CONSTRAINT `', r.nombre,
    '` FOREIGN KEY (`', r.columna, '`) REFERENCES `', r.padre,
    '` (`id`) ON DELETE ', r.borrado, ';'
) AS sql_pendiente
FROM (
    SELECT 'finance_profiles' AS tabla, 'usuario_id' AS columna,
           'usuario' AS padre, 'CASCADE' AS borrado, 'fk_finance_profile_usuario' AS nombre
    UNION ALL SELECT 'finance_profiles', 'gasto_categoria_id', 'categorias_evento', 'SET NULL', 'fk_finance_profile_categoria'
    UNION ALL SELECT 'finance_entries', 'usuario_id', 'usuario', 'CASCADE', 'fk_finance_entry_usuario'
    UNION ALL SELECT 'finance_subscriptions', 'usuario_id', 'usuario', 'CASCADE', 'fk_finance_subscription_usuario'
    UNION ALL SELECT 'finance_dues', 'suscripcion_id', 'finance_subscriptions', 'CASCADE', 'fk_finance_due_subscription'
    UNION ALL SELECT 'finance_dues', 'evento_id', 'eventos', 'SET NULL', 'fk_finance_due_evento'
    UNION ALL SELECT 'finance_dues', 'movimiento_id', 'finance_entries', 'SET NULL', 'fk_finance_due_movimiento'
    UNION ALL SELECT 'finance_goals', 'usuario_id', 'usuario', 'CASCADE', 'fk_finance_goal_usuario'
    UNION ALL SELECT 'finance_savings', 'objetivo_id', 'finance_goals', 'CASCADE', 'fk_finance_saving_objetivo'
) AS r
WHERE NOT EXISTS (
    SELECT 1 FROM information_schema.key_column_usage k
    WHERE k.constraint_schema = DATABASE()
      AND k.table_name = r.tabla
      AND k.column_name = r.columna
      AND k.referenced_table_name = r.padre
      AND k.referenced_column_name = 'id'
);

-- DIAGNÓSTICO FINAL (lectura): permite revisar los tipos y las relaciones reales.
SELECT table_name, column_name, column_type, is_nullable, column_default
FROM information_schema.columns
WHERE table_schema = DATABASE()
  AND table_name IN ('finance_profiles', 'finance_entries', 'finance_subscriptions',
                     'finance_dues', 'finance_goals', 'finance_savings')
ORDER BY table_name, ordinal_position;
