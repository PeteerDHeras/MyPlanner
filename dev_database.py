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
        columns = {row[1] for row in connection.execute('PRAGMA table_info(eventos)')}
        if 'todo_el_dia' not in columns:
            connection.execute('ALTER TABLE eventos ADD COLUMN todo_el_dia INTEGER NOT NULL DEFAULT 0')
        connection.commit()
    finally:
        connection.close()
