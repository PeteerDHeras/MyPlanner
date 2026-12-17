"""Adaptador SQLite exclusivo del entorno local; producción sigue usando TiDB."""
import os
import sqlite3
from datetime import date, datetime
from pathlib import Path
import mysql.connector

sqlite3.register_adapter(date, lambda value: value.isoformat())
sqlite3.register_adapter(datetime, lambda value: value.isoformat(' '))
sqlite3.register_converter('DATE', lambda value: date.fromisoformat(value.decode()))
sqlite3.register_converter('TIMESTAMP', lambda value: datetime.fromisoformat(value.decode()))


class Cursor:
    def __init__(self, connection, dictionary=False):
        self.connection = connection
        self.cursor = connection.cursor()
        self.dictionary = dictionary

    def execute(self, sql, params=()):
        if ' FOR UPDATE' in sql and not self.connection.in_transaction:
            self.connection.execute('BEGIN IMMEDIATE')
        try:
            self.cursor.execute(sql.replace('%s', '?').replace(' FOR UPDATE', ''), params)
        except sqlite3.IntegrityError as exc:
            raise mysql.connector.IntegrityError(str(exc)) from exc
        return self

    @property
    def lastrowid(self):
        return self.cursor.lastrowid

    @property
    def rowcount(self):
        return self.cursor.rowcount

    def _row(self, row):
        return dict(zip([c[0] for c in self.cursor.description], row)) if row is not None and self.dictionary else row

    def fetchone(self):
        return self._row(self.cursor.fetchone())

    def fetchall(self):
        return [self._row(row) for row in self.cursor.fetchall()]

    def close(self):
        self.cursor.close()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()


class Connection:
    def __init__(self, path):
        self.connection = sqlite3.connect(path, detect_types=sqlite3.PARSE_DECLTYPES, timeout=15)
        self.connection.execute('PRAGMA foreign_keys=ON')
        self.cursors = []

    def cursor(self, dictionary=False):
        cursor = Cursor(self.connection, dictionary)
        self.cursors.append(cursor)
        return cursor

    def commit(self):
        self.connection.commit()

    def rollback(self):
        self.connection.rollback()

    def close(self):
        for cursor in self.cursors:
            cursor.close()
        self.cursors.clear()
        self.connection.close()


def get_connection():
    return Connection(Path(os.environ['DEV_DATA_DIR']) / 'myplanner.sqlite')


def initialize(data_dir):
    path = Path(data_dir)
    path.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path / 'myplanner.sqlite')
    try:
        connection.executescript((Path(__file__).parent / 'sql/dev_schema.sql').read_text(encoding='utf-8'))
        finance_schema = (Path(__file__).parent / 'sql/dev_finance_schema.sql').read_text(encoding='utf-8')
        connection.executescript(finance_schema)
        entry_columns = {row[1] for row in connection.execute('PRAGMA table_info(finance_entries)')}
        if 'estado' not in entry_columns:
            connection.execute("ALTER TABLE finance_entries ADD COLUMN estado TEXT NOT NULL DEFAULT 'completed' CHECK(estado IN ('pending','completed'))")
        profile_columns = {row[1] for row in connection.execute('PRAGMA table_info(finance_profiles)')}
        if 'ingreso_categoria_id' not in profile_columns:
            connection.execute('ALTER TABLE finance_profiles ADD COLUMN ingreso_categoria_id INTEGER REFERENCES categorias_evento(id) ON DELETE SET NULL')
        if 'categorias_migradas' not in profile_columns:
            connection.execute('ALTER TABLE finance_profiles ADD COLUMN categorias_migradas INTEGER NOT NULL DEFAULT 0')
        if 'configurada' not in profile_columns:
            connection.execute('ALTER TABLE finance_profiles ADD COLUMN configurada INTEGER NOT NULL DEFAULT 0')
            connection.execute('''UPDATE finance_profiles SET configurada=1 WHERE saldo_inicial != 0
                OR EXISTS (SELECT 1 FROM finance_entries WHERE usuario_id=finance_profiles.usuario_id)
                OR EXISTS (SELECT 1 FROM finance_goals WHERE usuario_id=finance_profiles.usuario_id)
                OR EXISTS (SELECT 1 FROM finance_subscriptions WHERE usuario_id=finance_profiles.usuario_id)''')
        for table in ('finance_entries', 'finance_subscriptions', 'finance_dues'):
            finance_columns = {row[1] for row in connection.execute(f'PRAGMA table_info({table})')}
            if 'categoria_financiera_id' not in finance_columns:
                connection.execute(f'ALTER TABLE {table} ADD COLUMN categoria_financiera_id INTEGER REFERENCES finance_categories(id) ON DELETE SET NULL')
        for table in ('finance_subscriptions','finance_dues'):
            if 'tipo' not in {row[1] for row in connection.execute(f'PRAGMA table_info({table})')}:
                connection.execute(f"ALTER TABLE {table} ADD COLUMN tipo TEXT NOT NULL DEFAULT 'expense' CHECK(tipo IN ('income','expense'))")
        if 'eliminada' not in {row[1] for row in connection.execute('PRAGMA table_info(finance_subscriptions)')}:
            connection.execute('ALTER TABLE finance_subscriptions ADD COLUMN eliminada INTEGER NOT NULL DEFAULT 0')
        due_columns = {row[1] for row in connection.execute('PRAGMA table_info(finance_dues)')}
        for column, definition in (('estado',"TEXT NOT NULL DEFAULT 'pending' CHECK(estado IN ('pending','completed'))"),
                                   ('importe_real','INTEGER'),('fecha_real','DATE')):
            if column not in due_columns:
                connection.execute(f'ALTER TABLE finance_dues ADD COLUMN {column} {definition}')
        # Copiar confirmaciones antiguas una sola vez. No borrar movimientos ni
        # volver a sobrescribir el estado elegido después por el usuario.
        connection.execute('''UPDATE finance_dues SET
            estado=(SELECT e.estado FROM finance_entries e WHERE e.id=finance_dues.movimiento_id),
            importe_real=(SELECT e.importe FROM finance_entries e WHERE e.id=finance_dues.movimiento_id),
            fecha_real=(SELECT e.fecha FROM finance_entries e WHERE e.id=finance_dues.movimiento_id),
            concepto=(SELECT e.concepto FROM finance_entries e WHERE e.id=finance_dues.movimiento_id),
            categoria_financiera_id=(SELECT e.categoria_financiera_id FROM finance_entries e WHERE e.id=finance_dues.movimiento_id)
            WHERE movimiento_id IS NOT NULL AND importe_real IS NULL AND fecha_real IS NULL
            AND EXISTS (SELECT 1 FROM finance_entries e JOIN finance_subscriptions s
                ON s.id=finance_dues.suscripcion_id
                WHERE e.id=finance_dues.movimiento_id AND e.usuario_id=s.usuario_id AND e.tipo=finance_dues.tipo)''')
        subscription_sql = connection.execute("SELECT sql FROM sqlite_master WHERE name='finance_subscriptions'").fetchone()[0]
        if "'weekly'" not in subscription_sql:
            # SQLite no permite ampliar un CHECK: copiar y sustituir dentro de un savepoint.
            # Esta conexión de inicialización no activa foreign_keys; los adaptadores de uso sí.
            connection.execute('SAVEPOINT recurring_finance_upgrade')
            try:
                definition = finance_schema.split('CREATE TABLE IF NOT EXISTS finance_subscriptions (',1)[1].split(');',1)[0]
                connection.execute('CREATE TABLE finance_subscriptions_upgrade ('+definition+');')
                names = ','.join(row[1] for row in connection.execute('PRAGMA table_info(finance_subscriptions)'))
                connection.execute(f'INSERT INTO finance_subscriptions_upgrade ({names}) SELECT {names} FROM finance_subscriptions')
                connection.execute('DROP TABLE finance_subscriptions')
                connection.execute('ALTER TABLE finance_subscriptions_upgrade RENAME TO finance_subscriptions')
                if connection.execute('PRAGMA foreign_key_check').fetchall():
                    raise ValueError('La actualización de recurrencias ha encontrado relaciones inválidas.')
                connection.execute('RELEASE recurring_finance_upgrade')
            except Exception:
                connection.execute('ROLLBACK TO recurring_finance_upgrade')
                connection.execute('RELEASE recurring_finance_upgrade')
                raise
        columns = {row[1] for row in connection.execute('PRAGMA table_info(eventos)')}
        if 'todo_el_dia' not in columns:
            connection.execute('ALTER TABLE eventos ADD COLUMN todo_el_dia INTEGER NOT NULL DEFAULT 0')
        if 'serie_id' not in columns:
            connection.execute('ALTER TABLE eventos ADD COLUMN serie_id INTEGER')
        if 'fecha_serie' not in columns:
            connection.execute('ALTER TABLE eventos ADD COLUMN fecha_serie DATE')
        connection.execute('CREATE UNIQUE INDEX IF NOT EXISTS uq_evento_serie_fecha ON eventos (serie_id, fecha_serie)')
        connection.commit()
    finally:
        connection.close()
