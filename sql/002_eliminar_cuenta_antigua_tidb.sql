-- Ejecutar DESPUÉS de 001, con la aplicación detenida.
-- Borra la cuenta antigua indicada y TODAS sus tareas y eventos.
-- Revisa el nombre y el SELECT de previsualización antes de ejecutar el bloque.
-- Una cuenta nueva con email o Google nunca coincide con este borrado.

SET @usuario_antiguo = 'pdelasheras';

SELECT u.id, u.usuario,
    (SELECT COUNT(*) FROM eventos e WHERE e.creador_evento = u.id) AS eventos_a_borrar,
    (SELECT COUNT(*) FROM tareas t WHERE t.creador_tarea = u.id) AS tareas_a_borrar
FROM usuario u
WHERE u.usuario = @usuario_antiguo AND u.email IS NULL AND u.google_sub IS NULL;

START TRANSACTION;
DELETE FROM eventos WHERE creador_evento IN (
    SELECT id FROM usuario
    WHERE usuario = @usuario_antiguo AND email IS NULL AND google_sub IS NULL
);
DELETE FROM tareas WHERE creador_tarea IN (
    SELECT id FROM usuario
    WHERE usuario = @usuario_antiguo AND email IS NULL AND google_sub IS NULL
);
DELETE FROM usuario
WHERE usuario = @usuario_antiguo AND email IS NULL AND google_sub IS NULL;
COMMIT;

-- Si quedan otras cuentas antiguas, asignarles email real o retirarlas de forma
-- explícita antes de ejecutar las dos últimas sentencias. No usar emails ficticios.
SELECT id, usuario FROM usuario WHERE email IS NULL OR nombre IS NULL;

-- Ejecutar estas restricciones SOLO cuando el SELECT anterior no devuelva filas.
ALTER TABLE usuario MODIFY COLUMN email VARCHAR(254)
    CHARACTER SET utf8mb4 COLLATE utf8mb4_bin NOT NULL;
ALTER TABLE usuario MODIFY COLUMN nombre VARCHAR(80) NOT NULL;
