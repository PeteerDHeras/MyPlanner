"""Persistencia de categorías y avatares."""
import re
import secrets
from urllib.parse import urlparse

import mysql.connector
import db

DEFAULT_COLOR = '#5497f0'


def query(sql, params=(), many=False, write=False):
    conn = db.get_connection()
    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute(sql, params)
        result = cursor.fetchall() if many else (None if write else cursor.fetchone())
        if write:
            conn.commit()
        return result
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def categories(user_id):
    rows = query('SELECT * FROM categorias_evento WHERE usuario_id = %s ORDER BY es_default DESC, nombre', (user_id,), many=True)
    if not any(row['es_default'] for row in rows):
        try:
            query('INSERT INTO categorias_evento (usuario_id, nombre, color, es_default) VALUES (%s, %s, %s, 1)', (user_id, 'Sin especificar', DEFAULT_COLOR), write=True)
        except mysql.connector.IntegrityError:
            pass  # Otro request acaba de crear la categoría predeterminada.
        rows = query('SELECT * FROM categorias_evento WHERE usuario_id = %s ORDER BY es_default DESC, nombre', (user_id,), many=True)
    return rows


def category_id(value, owner_id):
    if value in (None, '', '0', 0):
        return None
    try:
        value = int(value)
    except (ValueError, TypeError):
        raise ValueError('Categoría inválida.') from None
    row = query('SELECT * FROM categorias_evento WHERE id = %s AND usuario_id = %s', (value, owner_id))
    if not row:
        raise ValueError('La categoría no pertenece a esta cuenta.')
    return None if row['es_default'] else value


def save_category(user_id, name, color, item_id=None):
    name = ' '.join((name or '').split())
    if not 2 <= len(name) <= 50 or not re.fullmatch(r'#[0-9a-fA-F]{6}', color or ''):
        raise ValueError('Indica un nombre de 2–50 caracteres y un color válido.')
    if item_id is None:
        query('INSERT INTO categorias_evento (usuario_id, nombre, color) VALUES (%s, %s, %s)', (user_id, name, color.lower()), write=True)
    else:
        row = query('SELECT * FROM categorias_evento WHERE id = %s AND usuario_id = %s', (item_id, user_id))
        if not row:
            raise ValueError('Categoría no encontrada.')
        query('UPDATE categorias_evento SET nombre = %s, color = %s WHERE id = %s AND usuario_id = %s',
              ('Sin especificar' if row['es_default'] else name, color.lower(), item_id, user_id), write=True)
    db.invalidate_cache('obtener_eventos')


def delete_category(user_id, item_id):
    conn = db.get_connection()
    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute('SELECT * FROM categorias_evento WHERE id = %s AND usuario_id = %s FOR UPDATE', (item_id, user_id))
        row = cursor.fetchone()
        if not row or row['es_default']:
            raise ValueError('No puedes eliminar esta categoría.')
        cursor.execute('UPDATE eventos SET categoria_id = NULL WHERE categoria_id = %s AND creador_evento = %s', (item_id, user_id))
        cursor.execute('UPDATE series_eventos SET categoria_id = NULL WHERE categoria_id = %s AND usuario_id = %s', (item_id, user_id))
        from finance_store import enabled as finance_enabled
        if finance_enabled():
            cursor.execute('UPDATE finance_profiles SET gasto_categoria_id = NULL WHERE gasto_categoria_id = %s AND usuario_id = %s', (item_id, user_id))
        cursor.execute('DELETE FROM categorias_evento WHERE id = %s AND usuario_id = %s', (item_id, user_id))
        conn.commit()
        db.invalidate_cache('obtener_eventos')
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def google_picture(user_id, url):
    parsed = urlparse(url or '')
    if (parsed.scheme == 'https' and parsed.hostname
            and parsed.hostname.endswith('.googleusercontent.com') and not parsed.username
            and parsed.port in (None, 443) and len(url) <= 2048):
        query('UPDATE usuario SET avatar_google_url = %s WHERE id = %s', (url, user_id), write=True)


def save_avatar(user_id, content):
    query('UPDATE usuario SET avatar_image = %s, avatar_version = %s WHERE id = %s',
          (content, secrets.token_hex(16) if content else None, user_id), write=True)

