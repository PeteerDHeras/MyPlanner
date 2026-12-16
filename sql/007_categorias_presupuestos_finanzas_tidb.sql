-- TiDB/MySQL. Aplicar DESPUÉS de 006_finanzas_tidb.sql, una sentencia cada vez.
-- Conserva los movimientos y sus importes. Este script no activa Finanzas en Render.
USE myplanner_db;

CREATE TABLE IF NOT EXISTS finance_categories (
    id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    usuario_id INT NOT NULL,
    tipo VARCHAR(10) NOT NULL,
    nombre VARCHAR(50) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NOT NULL,
    color CHAR(7) NOT NULL,
    archivada TINYINT NOT NULL DEFAULT 0,
    UNIQUE KEY uq_finance_category_name (usuario_id,tipo,nombre),
    CONSTRAINT fk_finance_category_usuario FOREIGN KEY (usuario_id) REFERENCES usuario(id) ON DELETE CASCADE
);

ALTER TABLE finance_entries ADD COLUMN IF NOT EXISTS categoria_financiera_id INT NULL;
ALTER TABLE finance_subscriptions ADD COLUMN IF NOT EXISTS categoria_financiera_id INT NULL;
ALTER TABLE finance_dues ADD COLUMN IF NOT EXISTS categoria_financiera_id INT NULL;
ALTER TABLE finance_profiles ADD COLUMN IF NOT EXISTS categorias_migradas TINYINT NOT NULL DEFAULT 0;
ALTER TABLE finance_profiles ADD COLUMN IF NOT EXISTS configurada TINYINT NOT NULL DEFAULT 0;

CREATE TABLE IF NOT EXISTS finance_budgets (
    id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    usuario_id INT NOT NULL,
    categoria_financiera_id INT NOT NULL,
    mes DATE NOT NULL,
    limite BIGINT NOT NULL,
    UNIQUE KEY uq_finance_budget_month (usuario_id,categoria_financiera_id,mes),
    CONSTRAINT fk_finance_budget_usuario FOREIGN KEY (usuario_id) REFERENCES usuario(id) ON DELETE CASCADE,
    CONSTRAINT fk_finance_budget_categoria FOREIGN KEY (categoria_financiera_id) REFERENCES finance_categories(id)
);

-- Los siguientes cambios de DATOS forman una transacción independiente de los DDL.
-- Solo se migran perfiles pendientes: repetir el script no restaura categorías
-- renombradas/archivadas ni reclasifica movimientos elegidos después por el usuario.
START TRANSACTION;

INSERT INTO finance_categories (usuario_id,tipo,nombre,color)
SELECT p.usuario_id,d.tipo,d.nombre,d.color
FROM finance_profiles p
JOIN (
    SELECT 'income' AS tipo,'Nómina' AS nombre,'#16a34a' AS color
    UNION ALL SELECT 'income','Otros ingresos','#0d9488'
    UNION ALL SELECT 'expense','Alimentación','#f59e0b'
    UNION ALL SELECT 'expense','Transporte','#0ea5e9'
    UNION ALL SELECT 'expense','Ocio','#8b5cf6'
    UNION ALL SELECT 'expense','Suscripciones','#e11d48'
    UNION ALL SELECT 'expense','Otros gastos','#64748b'
) d ON 1=1
LEFT JOIN finance_categories c ON c.usuario_id=p.usuario_id AND c.tipo=d.tipo AND c.nombre=d.nombre
WHERE p.categorias_migradas=0 AND c.id IS NULL;

-- Convertir las etiquetas libres antiguas en categorías, conservando el texto original.
INSERT INTO finance_categories (usuario_id,tipo,nombre,color)
SELECT e.usuario_id,e.tipo,MIN(TRIM(e.categoria)),'#64748b'
FROM finance_entries e
JOIN finance_profiles p ON p.usuario_id=e.usuario_id AND p.categorias_migradas=0
LEFT JOIN finance_categories c ON c.usuario_id=e.usuario_id AND c.tipo=e.tipo AND c.nombre=TRIM(e.categoria)
WHERE e.categoria_financiera_id IS NULL AND TRIM(e.categoria) <> '' AND c.id IS NULL
GROUP BY e.usuario_id,e.tipo,LOWER(TRIM(e.categoria));

UPDATE finance_entries e
JOIN finance_profiles p ON p.usuario_id=e.usuario_id AND p.categorias_migradas=0
JOIN finance_categories c ON c.usuario_id=e.usuario_id AND c.tipo=e.tipo AND c.nombre=TRIM(e.categoria)
SET e.categoria_financiera_id=c.id
WHERE e.categoria_financiera_id IS NULL AND TRIM(e.categoria) <> '';

UPDATE finance_subscriptions s
JOIN finance_profiles p ON p.usuario_id=s.usuario_id AND p.categorias_migradas=0
JOIN finance_categories c ON c.usuario_id=s.usuario_id AND c.tipo='expense' AND c.nombre='Suscripciones'
SET s.categoria_financiera_id=c.id
WHERE s.categoria_financiera_id IS NULL;

UPDATE finance_dues d
JOIN finance_subscriptions s ON s.id=d.suscripcion_id
JOIN finance_profiles p ON p.usuario_id=s.usuario_id AND p.categorias_migradas=0
SET d.categoria_financiera_id=s.categoria_financiera_id
WHERE d.categoria_financiera_id IS NULL;

-- Los perfiles que ya tenían datos no vuelven a presentar el inicio como nuevos.
UPDATE finance_profiles p
SET p.configurada=1
WHERE p.configurada=0 AND (
    p.saldo_inicial <> 0
    OR EXISTS (SELECT 1 FROM finance_entries e WHERE e.usuario_id=p.usuario_id)
    OR EXISTS (SELECT 1 FROM finance_goals g WHERE g.usuario_id=p.usuario_id)
    OR EXISTS (SELECT 1 FROM finance_subscriptions s WHERE s.usuario_id=p.usuario_id)
);

UPDATE finance_profiles SET categorias_migradas=1 WHERE categorias_migradas=0;
COMMIT;

-- Copiar y ejecutar las filas que aparezcan en sql_pendiente. No devuelve filas
-- para relaciones ya existentes. No es necesario borrar ninguna tabla.
SELECT CONCAT('ALTER TABLE `',r.tabla,'` ADD CONSTRAINT `',r.nombre,
              '` FOREIGN KEY (`',r.columna,'`) REFERENCES `',r.padre,'` (`id`)',r.borrado,';') AS sql_pendiente
FROM (
    SELECT 'finance_entries' AS tabla,'categoria_financiera_id' AS columna,
           'finance_categories' AS padre,' ON DELETE SET NULL' AS borrado,'fk_finance_entry_categoria' AS nombre
    UNION ALL SELECT 'finance_subscriptions','categoria_financiera_id','finance_categories',' ON DELETE SET NULL','fk_finance_subscription_categoria'
    UNION ALL SELECT 'finance_dues','categoria_financiera_id','finance_categories',' ON DELETE SET NULL','fk_finance_due_categoria'
    UNION ALL SELECT 'finance_categories','usuario_id','usuario',' ON DELETE CASCADE','fk_finance_category_usuario'
    UNION ALL SELECT 'finance_budgets','usuario_id','usuario',' ON DELETE CASCADE','fk_finance_budget_usuario'
    UNION ALL SELECT 'finance_budgets','categoria_financiera_id','finance_categories','','fk_finance_budget_categoria'
) r
WHERE NOT EXISTS (
    SELECT 1 FROM information_schema.key_column_usage k
    WHERE k.constraint_schema=DATABASE() AND k.table_name=r.tabla
      AND k.column_name=r.columna AND k.referenced_table_name=r.padre AND k.referenced_column_name='id'
);

-- Comprobación de estructura; la migración no activa el módulo en Render.
SELECT table_name,column_name,column_type
FROM information_schema.columns
WHERE table_schema=DATABASE()
  AND (table_name IN ('finance_categories','finance_budgets')
       OR (table_name='finance_profiles' AND column_name IN ('configurada','categorias_migradas'))
       OR (table_name IN ('finance_entries','finance_subscriptions','finance_dues') AND column_name='categoria_financiera_id'))
ORDER BY table_name,ordinal_position;
