-- MyPlanner: ejecutar una vez ANTES de desplegar el nuevo código.
-- Selecciona la base de datos de MyPlanner en el editor de TiDB.
-- Este fichero modifica la estructura, sin borrar cuentas ni tareas/eventos.
-- El DDL de TiDB no forma parte de una transacción de datos.

ALTER TABLE usuario ADD COLUMN IF NOT EXISTS email VARCHAR(254)
    CHARACTER SET utf8mb4 COLLATE utf8mb4_bin NULL;
ALTER TABLE usuario ADD COLUMN IF NOT EXISTS nombre VARCHAR(80) NULL;
ALTER TABLE usuario ADD COLUMN IF NOT EXISTS google_sub VARCHAR(255)
    CHARACTER SET utf8mb4 COLLATE utf8mb4_bin NULL;
ALTER TABLE usuario MODIFY COLUMN password VARCHAR(255) NULL;

-- usuario sigue siendo la clave interna estable; nombre es el nombre visible.
UPDATE usuario SET nombre = LEFT(usuario, 80) WHERE nombre IS NULL;
CREATE UNIQUE INDEX IF NOT EXISTS uq_usuario_email ON usuario (email);
CREATE UNIQUE INDEX IF NOT EXISTS uq_usuario_google_sub ON usuario (google_sub);

-- Las cuentas antiguas no tienen email y se retiran con el fichero 002.
SELECT id, usuario, nombre, email, rol FROM usuario ORDER BY id;
