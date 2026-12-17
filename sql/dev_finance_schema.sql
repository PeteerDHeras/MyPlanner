-- Prototipo de Finanzas: SOLO SQLite de desarrollo. NO ejecutar en TiDB.
CREATE TABLE IF NOT EXISTS finance_categories (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 usuario_id INTEGER NOT NULL REFERENCES usuario(id) ON DELETE CASCADE,
 tipo TEXT NOT NULL CHECK(tipo IN ('income','expense')),
 nombre TEXT COLLATE NOCASE NOT NULL, color TEXT NOT NULL,
 archivada INTEGER NOT NULL DEFAULT 0,
 UNIQUE(usuario_id,tipo,nombre)
);
CREATE TABLE IF NOT EXISTS finance_profiles (
 usuario_id INTEGER PRIMARY KEY REFERENCES usuario(id) ON DELETE CASCADE,
 saldo_inicial INTEGER NOT NULL DEFAULT 0,
 categorias_migradas INTEGER NOT NULL DEFAULT 0,
 configurada INTEGER NOT NULL DEFAULT 0,
 ingreso_categoria_id INTEGER REFERENCES categorias_evento(id) ON DELETE SET NULL,
 gasto_categoria_id INTEGER REFERENCES categorias_evento(id) ON DELETE SET NULL
);
CREATE TABLE IF NOT EXISTS finance_entries (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 usuario_id INTEGER NOT NULL REFERENCES usuario(id) ON DELETE CASCADE,
 tipo TEXT NOT NULL CHECK(tipo IN ('income','expense')),
 concepto TEXT NOT NULL, importe INTEGER NOT NULL CHECK(importe > 0),
 fecha DATE NOT NULL, categoria TEXT NOT NULL DEFAULT '', notas TEXT NOT NULL DEFAULT '',
 estado TEXT NOT NULL DEFAULT 'completed' CHECK(estado IN ('pending','completed')),
 categoria_financiera_id INTEGER REFERENCES finance_categories(id) ON DELETE SET NULL
);
CREATE INDEX IF NOT EXISTS ix_finance_entries_owner_date ON finance_entries(usuario_id,fecha);
CREATE TABLE IF NOT EXISTS finance_subscriptions (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 usuario_id INTEGER NOT NULL REFERENCES usuario(id) ON DELETE CASCADE,
 nombre TEXT NOT NULL, importe INTEGER NOT NULL CHECK(importe > 0),
 tipo TEXT NOT NULL DEFAULT 'expense' CHECK(tipo IN ('income','expense')),
 frecuencia TEXT NOT NULL CHECK(frecuencia IN ('weekly','biweekly','monthly','quarterly','yearly')),
 primera_fecha DATE NOT NULL, fecha_fin DATE,
 calendario INTEGER NOT NULL DEFAULT 1, activa INTEGER NOT NULL DEFAULT 1,
 eliminada INTEGER NOT NULL DEFAULT 0,
 categoria_financiera_id INTEGER REFERENCES finance_categories(id) ON DELETE SET NULL
);
CREATE TABLE IF NOT EXISTS finance_dues (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 suscripcion_id INTEGER NOT NULL REFERENCES finance_subscriptions(id) ON DELETE CASCADE,
 fecha DATE NOT NULL, importe INTEGER NOT NULL, concepto TEXT NOT NULL,
 tipo TEXT NOT NULL DEFAULT 'expense' CHECK(tipo IN ('income','expense')),
 evento_id INTEGER REFERENCES eventos(id) ON DELETE SET NULL,
 movimiento_id INTEGER REFERENCES finance_entries(id) ON DELETE SET NULL,
 estado TEXT NOT NULL DEFAULT 'pending' CHECK(estado IN ('pending','completed')),
 importe_real INTEGER, fecha_real DATE,
 categoria_financiera_id INTEGER REFERENCES finance_categories(id) ON DELETE SET NULL,
 UNIQUE(suscripcion_id,fecha)
);
CREATE TABLE IF NOT EXISTS finance_goals (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 usuario_id INTEGER NOT NULL REFERENCES usuario(id) ON DELETE CASCADE,
 nombre TEXT NOT NULL, objetivo INTEGER NOT NULL CHECK(objetivo > 0), archivada INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS finance_savings (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 objetivo_id INTEGER NOT NULL REFERENCES finance_goals(id) ON DELETE CASCADE,
 importe INTEGER NOT NULL CHECK(importe != 0), fecha DATE NOT NULL
);
CREATE TABLE IF NOT EXISTS finance_budgets (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 usuario_id INTEGER NOT NULL REFERENCES usuario(id) ON DELETE CASCADE,
 categoria_financiera_id INTEGER NOT NULL REFERENCES finance_categories(id),
 mes DATE NOT NULL, limite INTEGER NOT NULL CHECK(limite > 0),
 UNIQUE(usuario_id,categoria_financiera_id,mes)
);
