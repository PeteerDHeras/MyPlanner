-- Ejecutar en la base de MyPlanner de TiDB ANTES de desplegar esta versión.
-- Conserva eventos y cuentas existentes. Las series sin fin se generan por rangos.
CREATE TABLE IF NOT EXISTS series_eventos (
    id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    usuario_id INT NOT NULL,
    nombre VARCHAR(100) NOT NULL,
    descripcion TEXT NULL,
    fecha_inicio DATE NOT NULL,
    dias_semana VARCHAR(13) NOT NULL,
    repetir_hasta DATE NULL,
    hora_evento TIME NOT NULL,
    hora_fin TIME NULL,
    duracion_dias INT NOT NULL DEFAULT 0,
    categoria_id INT NULL,
    todo_el_dia TINYINT NOT NULL DEFAULT 0,
    KEY ix_serie_usuario (usuario_id),
    CONSTRAINT fk_serie_usuario FOREIGN KEY (usuario_id) REFERENCES usuario(id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS series_omisiones (
    serie_id INT NOT NULL,
    fecha DATE NOT NULL,
    PRIMARY KEY (serie_id, fecha),
    CONSTRAINT fk_omision_serie FOREIGN KEY (serie_id) REFERENCES series_eventos(id) ON DELETE CASCADE
);
ALTER TABLE eventos ADD COLUMN IF NOT EXISTS serie_id INT NULL;
ALTER TABLE eventos ADD COLUMN IF NOT EXISTS fecha_serie DATE NULL;
CREATE UNIQUE INDEX IF NOT EXISTS uq_evento_serie_fecha ON eventos (serie_id, fecha_serie);
