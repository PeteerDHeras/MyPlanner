-- Ejecutar las sentencias de una en una en la base de MyPlanner de TiDB,
-- ANTES de desplegar esta versión. No borra datos existentes.
ALTER TABLE usuario ADD COLUMN IF NOT EXISTS avatar_google_url VARCHAR(2048) NULL;
ALTER TABLE usuario ADD COLUMN IF NOT EXISTS avatar_image MEDIUMBLOB NULL;
ALTER TABLE usuario ADD COLUMN IF NOT EXISTS avatar_version CHAR(32) NULL;

CREATE TABLE IF NOT EXISTS categorias_evento (
    id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    usuario_id INT NOT NULL,
    nombre VARCHAR(50) NOT NULL,
    color CHAR(7) NOT NULL DEFAULT '#5497f0',
    es_default TINYINT NULL DEFAULT NULL,
    UNIQUE KEY uq_categoria_nombre (usuario_id, nombre),
    UNIQUE KEY uq_categoria_default (usuario_id, es_default),
    CONSTRAINT fk_categoria_usuario FOREIGN KEY (usuario_id) REFERENCES usuario(id) ON DELETE CASCADE
);
ALTER TABLE eventos ADD COLUMN IF NOT EXISTS categoria_id INT NULL;
CREATE INDEX IF NOT EXISTS ix_evento_categoria ON eventos (categoria_id);

ALTER TABLE eventos ADD COLUMN IF NOT EXISTS todo_el_dia TINYINT NOT NULL DEFAULT 0;
