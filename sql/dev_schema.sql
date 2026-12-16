-- Solo SQLite local. NO ejecutar este fichero en TiDB.
CREATE TABLE IF NOT EXISTS usuario (
 id INTEGER PRIMARY KEY AUTOINCREMENT, usuario TEXT UNIQUE NOT NULL,
 nombre TEXT NOT NULL, email TEXT UNIQUE NOT NULL, google_sub TEXT UNIQUE,
 password TEXT, rol INTEGER NOT NULL DEFAULT 1,
 avatar_google_url TEXT, avatar_image BLOB, avatar_version TEXT
);
CREATE TABLE IF NOT EXISTS categorias_evento (
 id INTEGER PRIMARY KEY AUTOINCREMENT, usuario_id INTEGER NOT NULL REFERENCES usuario(id) ON DELETE CASCADE,
 nombre TEXT NOT NULL, color TEXT NOT NULL DEFAULT '#5497f0', es_default INTEGER,
 UNIQUE(usuario_id,nombre), UNIQUE(usuario_id,es_default)
);
CREATE TABLE IF NOT EXISTS eventos (
 id INTEGER PRIMARY KEY AUTOINCREMENT, nombre TEXT NOT NULL, descripcion TEXT,
 fecha_evento DATE NOT NULL, hora_evento TEXT, creador_evento INTEGER NOT NULL REFERENCES usuario(id) ON DELETE CASCADE,
 fecha_fin DATE, hora_fin TEXT, fecha_creacion TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
 categoria_id INTEGER, todo_el_dia INTEGER NOT NULL DEFAULT 0,
 serie_id INTEGER, fecha_serie DATE, UNIQUE(serie_id, fecha_serie)
);

CREATE TABLE IF NOT EXISTS series_eventos (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 usuario_id INTEGER NOT NULL REFERENCES usuario(id) ON DELETE CASCADE,
 nombre TEXT NOT NULL, descripcion TEXT, fecha_inicio DATE NOT NULL,
 dias_semana TEXT NOT NULL, repetir_hasta DATE,
 hora_evento TEXT NOT NULL, hora_fin TEXT, duracion_dias INTEGER NOT NULL DEFAULT 0,
 categoria_id INTEGER, todo_el_dia INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS series_omisiones (
 serie_id INTEGER NOT NULL REFERENCES series_eventos(id) ON DELETE CASCADE,
 fecha DATE NOT NULL, PRIMARY KEY (serie_id, fecha)
);
CREATE TABLE IF NOT EXISTS tareas (
 id INTEGER PRIMARY KEY AUTOINCREMENT, nombre TEXT NOT NULL, descripcion TEXT,
 fecha_limite DATE NOT NULL, hora_evento TEXT, prioridad INTEGER NOT NULL DEFAULT 1,
 creador_tarea INTEGER NOT NULL REFERENCES usuario(id) ON DELETE CASCADE, estado INTEGER NOT NULL DEFAULT 0,
 fecha_creacion TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
