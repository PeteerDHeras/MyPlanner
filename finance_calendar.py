"""Calendario financiero: movimientos propios y vencimientos, sin eventos de agenda."""
import re

import db
import finance_store as store
import finance_records as records
from finance_clock import today
from recurrence import as_date


def text_color(color):
    red,green,blue = (int(color[index:index+2],16) for index in (1,3,5))
    return '#172033' if red*299+green*587+blue*114>155000 else '#ffffff'


def events(owner, start, end, kind='all'):
    start,end = as_date(start),as_date(end)
    if kind not in ('all','income','expense') or end<=start or (end-start).days>732:
        raise ValueError('Selecciona un tipo válido y un rango de hasta dos años.')
    store.profile(owner)
    store.ensure_calendar(owner,start,end)
    conn = db.get_connection()
    current_day = today()
    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute(f'''SELECT e.id,e.tipo,e.concepto,e.importe,e.fecha,e.estado,
            c.nombre AS categoria,c.color FROM finance_entries e
            LEFT JOIN finance_categories c ON c.id=e.categoria_financiera_id AND c.usuario_id=e.usuario_id AND c.tipo=e.tipo
            WHERE e.usuario_id=%s AND e.fecha >= %s AND e.fecha < %s AND {records.MANUAL_FILTER} ORDER BY e.fecha,e.id''',(owner,start,end))
        entries = cursor.fetchall()
        cursor.execute('''SELECT d.id,d.tipo,d.concepto,d.estado,
            COALESCE(d.importe_real,d.importe) AS importe,COALESCE(d.fecha_real,d.fecha) AS fecha,
            c.nombre AS categoria,c.color
            FROM finance_dues d JOIN finance_subscriptions s ON s.id=d.suscripcion_id
            LEFT JOIN finance_categories c ON c.id=d.categoria_financiera_id AND c.usuario_id=s.usuario_id AND c.tipo=d.tipo
            WHERE s.usuario_id=%s AND COALESCE(d.fecha_real,d.fecha) >= %s AND COALESCE(d.fecha_real,d.fecha) < %s
            AND (d.estado='completed' OR (s.eliminada=0 AND (s.activa=1 OR COALESCE(d.fecha_real,d.fecha) < %s)))
            ORDER BY fecha,d.id''',(owner,start,end,current_day))
        pending = cursor.fetchall()
    finally:
        conn.close()
    result = []
    for source,rows in [('entry',entries),('due',pending)]:
        for row in rows:
            if kind!='all' and row['tipo']!=kind:
                continue
            color = row['color'] or ('#16a34a' if row['tipo']=='income' else '#e11d48')
            if not re.fullmatch(r'#[0-9a-fA-F]{6}',color):
                color = '#64748b'
            when = as_date(row['fecha'])
            state = 'Pendiente' if row['estado']=='pending' else 'Programado' if when>current_day else 'Recibido' if row['tipo']=='income' else 'Pagado'
            result.append(dict(id=f'{source}_{row["id"]}',title=f'{"+" if row["tipo"]=="income" else "−"}{store.euro(row["importe"])} · {row["concepto"]}',
                start=when.isoformat(),allDay=True,backgroundColor=color,borderColor=color,textColor=text_color(color),
                extendedProps=dict(source=source,itemId=row['id'],tipo=row['tipo'],concepto=row['concepto'],
                    importe=store.euro(row['importe']),fecha=when.strftime('%d/%m/%Y'),month=when.strftime('%Y-%m'),
                    categoria=row['categoria'] or 'Sin categoría',estado=state)))
    return result
