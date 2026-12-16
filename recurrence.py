"""Series semanales: sesiones persistentes por rango y omisiones individuales."""
from datetime import date, timedelta

import db
from utils import normalizar_hora


def as_date(value):
    return value if isinstance(value, date) else date.fromisoformat(str(value))


def parse_rule(rule, start):
    if not isinstance(rule, dict) or rule.get('frecuencia') != 'semanal':
        raise ValueError('La repetición debe ser semanal.')
    days = rule.get('dias')
    if not isinstance(days, list) or not days or len(days) > 7:
        raise ValueError('Selecciona al menos un día de la semana.')
    if any(type(day) is not int or day not in range(7) for day in days):
        raise ValueError('Los días de repetición no son válidos.')
    until = rule.get('hasta') or None
    try:
        until = as_date(until) if until else None
    except (ValueError, TypeError):
        raise ValueError('La fecha de fin de repetición no es válida.') from None
    days = sorted(set(days))
    first = start + timedelta(days=min((day - start.weekday()) % 7 for day in days))
    if until and until < first:
        raise ValueError('La repetición debe incluir al menos una sesión antes de finalizar.')
    return days, until, first


def duration(fields):
    days = (as_date(fields.get('fecha_fin') or fields['fecha_evento']) - as_date(fields['fecha_evento'])).days
    if not 0 <= days <= 6:
        raise ValueError('Cada sesión repetida debe durar menos de una semana.')
    return days


def insert_series(cursor, owner, fields, days, until):
    cursor.execute('''INSERT INTO series_eventos
        (usuario_id,nombre,descripcion,fecha_inicio,dias_semana,repetir_hasta,hora_evento,hora_fin,duracion_dias,categoria_id,todo_el_dia)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)''',
        (owner, fields['nombre'], fields.get('descripcion'), fields['fecha_evento'],
         ','.join(map(str, days)), until, fields['hora_evento'], fields.get('hora_fin'),
         duration(fields), fields.get('categoria_id'), int(fields.get('todo_el_dia', False))))
    series_id = cursor.lastrowid
    cursor.execute('SELECT * FROM series_eventos WHERE id = %s', (series_id,))
    return cursor.fetchone()


def materialize(cursor, series, start, end):
    start = max(start - timedelta(days=series['duracion_dias']), as_date(series['fecha_inicio']))
    until = as_date(series['repetir_hasta']) if series['repetir_hasta'] else None
    if until:
        end = min(end, until + timedelta(days=1))
    if start >= end:
        return []
    cursor.execute('SELECT fecha_serie FROM eventos WHERE serie_id = %s AND fecha_serie >= %s AND fecha_serie < %s', (series['id'], start, end))
    known = {as_date(row['fecha_serie']) for row in cursor.fetchall()}
    cursor.execute('SELECT fecha FROM series_omisiones WHERE serie_id = %s AND fecha >= %s AND fecha < %s', (series['id'], start, end))
    known.update(as_date(row['fecha']) for row in cursor.fetchall())
    days = {int(day) for day in series['dias_semana'].split(',')}
    ids = []
    current = start
    while current < end:
        if current.weekday() in days and current not in known:
            finish = current + timedelta(days=series['duracion_dias'])
            cursor.execute('''INSERT INTO eventos
                (nombre,descripcion,fecha_evento,hora_evento,creador_evento,fecha_fin,hora_fin,categoria_id,todo_el_dia,serie_id,fecha_serie)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)''',
                (series['nombre'], series['descripcion'], current, normalizar_hora(series['hora_evento']),
                 series['usuario_id'], finish, normalizar_hora(series['hora_fin']) or None,
                 series['categoria_id'], series['todo_el_dia'], series['id'], current))
            ids.append(cursor.lastrowid)
        current += timedelta(days=1)
    return ids


def ensure_occurrences(owner=None, start=None, end=None):
    """Genera solo el rango consultado; no duplica ni restaura sesiones eliminadas."""
    start = as_date(start) if start else date.today() - timedelta(days=31)
    end = as_date(end) if end else date.today() + timedelta(days=94)
    if end <= start or (end - start).days > 732:
        raise ValueError('Consulta un rango de calendario de hasta dos años.')
    conn = db.get_connection()
    try:
        cursor = conn.cursor(dictionary=True)
        sql = 'SELECT * FROM series_eventos'
        params = ()
        if owner is not None:
            sql += ' WHERE usuario_id = %s'
            params = (owner,)
        cursor.execute(sql + ' ORDER BY id FOR UPDATE', params)
        inserted = []
        for series in cursor.fetchall():
            inserted.extend(materialize(cursor, series, start, end))
        conn.commit()
        if inserted:
            db.invalidate_cache('obtener_eventos')
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def create_series(owner, fields, rule):
    days, until, first = parse_rule(rule, as_date(fields['fecha_evento']))
    duration(fields)
    conn = db.get_connection()
    try:
        cursor = conn.cursor(dictionary=True)
        series = insert_series(cursor, owner, fields, days, until)
        ids = materialize(cursor, series, first, first + timedelta(days=85))
        conn.commit()
        db.invalidate_cache('obtener_eventos')
        return ids[0]
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def checked_scope(scope):
    if scope not in ('one', 'future'):
        raise ValueError('Elige solo esta sesión o esta y las siguientes.')
    return scope


def update_future(event_id, fields):
    """Divide la serie: el historial se conserva y los cambios empiezan aquí."""
    duration(fields)
    conn = db.get_connection()
    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute('SELECT * FROM eventos WHERE id = %s', (event_id,))
        event = cursor.fetchone()
        if not event or not event['serie_id']:
            raise ValueError('El evento no pertenece a una serie.')
        cursor.execute('SELECT * FROM series_eventos WHERE id = %s FOR UPDATE', (event['serie_id'],))
        series = cursor.fetchone()
        cursor.execute('SELECT serie_id FROM eventos WHERE id = %s FOR UPDATE', (event_id,))
        current = cursor.fetchone()
        if not current or current['serie_id'] != series['id']:
            raise ValueError('La serie ha cambiado. Recarga el calendario e inténtalo de nuevo.')
        anchor = as_date(event['fecha_serie'])
        shift = as_date(fields['fecha_evento']) - anchor
        days = sorted({(int(day) + shift.days) % 7 for day in series['dias_semana'].split(',')})
        until = as_date(series['repetir_hasta']) + shift if series['repetir_hasta'] else None
        new_series = insert_series(cursor, series['usuario_id'], fields, days, until)
        cursor.execute('UPDATE series_eventos SET repetir_hasta = %s WHERE id = %s', (anchor - timedelta(days=1), series['id']))
        # Mantener el ID de la sesión editada para que el cliente pueda recuperarla.
        cursor.execute('''UPDATE eventos SET nombre=%s,descripcion=%s,fecha_evento=%s,hora_evento=%s,
            fecha_fin=%s,hora_fin=%s,categoria_id=%s,todo_el_dia=%s,serie_id=%s,fecha_serie=%s WHERE id=%s''',
            (fields['nombre'], fields.get('descripcion'), fields['fecha_evento'], fields['hora_evento'],
             fields.get('fecha_fin'), fields.get('hora_fin'), fields.get('categoria_id'), int(fields.get('todo_el_dia', False)),
             new_series['id'], fields['fecha_evento'], event_id))
        cursor.execute('DELETE FROM eventos WHERE serie_id = %s AND fecha_serie >= %s', (series['id'], anchor))
        # Una sesión omitida individualmente sigue omitida tras cambiar el horario de la serie.
        cursor.execute('SELECT fecha FROM series_omisiones WHERE serie_id = %s AND fecha >= %s', (series['id'], anchor))
        for omission in cursor.fetchall():
            cursor.execute('INSERT INTO series_omisiones (serie_id,fecha) VALUES (%s,%s)', (new_series['id'], as_date(omission['fecha']) + shift))
        first = as_date(fields['fecha_evento'])
        materialize(cursor, new_series, first, first + timedelta(days=85))
        conn.commit()
        db.invalidate_cache('obtener_eventos')
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def delete_event(event_id, scope='one'):
    checked_scope(scope)
    conn = db.get_connection()
    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute('SELECT * FROM eventos WHERE id = %s', (event_id,))
        event = cursor.fetchone()
        if not event:
            raise ValueError('Evento no encontrado.')
        if event['serie_id']:
            cursor.execute('SELECT id FROM series_eventos WHERE id = %s FOR UPDATE', (event['serie_id'],))
            cursor.fetchone()
            cursor.execute('SELECT serie_id FROM eventos WHERE id = %s FOR UPDATE', (event_id,))
            current = cursor.fetchone()
            if not current or current['serie_id'] != event['serie_id']:
                raise ValueError('La serie ha cambiado. Recarga el calendario e inténtalo de nuevo.')
            if scope == 'future':
                cursor.execute('UPDATE series_eventos SET repetir_hasta = %s WHERE id = %s', (as_date(event['fecha_serie']) - timedelta(days=1), event['serie_id']))
                cursor.execute('DELETE FROM eventos WHERE serie_id = %s AND fecha_serie >= %s', (event['serie_id'], event['fecha_serie']))
            else:
                cursor.execute('INSERT INTO series_omisiones (serie_id,fecha) VALUES (%s,%s)', (event['serie_id'], event['fecha_serie']))
                cursor.execute('DELETE FROM eventos WHERE id = %s', (event_id,))
        elif scope == 'future':
            raise ValueError('El evento no pertenece a una serie.')
        else:
            cursor.execute('DELETE FROM eventos WHERE id = %s', (event_id,))
        conn.commit()
        db.invalidate_cache('obtener_eventos')
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
