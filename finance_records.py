"""Lectura contable común: movimientos manuales y vencimientos confirmados, sin duplicados."""

MANUAL_FILTER = '''NOT EXISTS (SELECT 1 FROM finance_dues legacy
    JOIN finance_subscriptions ls ON ls.id=legacy.suscripcion_id
    WHERE legacy.movimiento_id=e.id AND ls.usuario_id=e.usuario_id)'''

# Los antiguos movimientos vinculados se conservan como respaldo de la migración,
# pero el vencimiento es ahora la única fuente contable de esos cobros/pagos.
SQL = f'''SELECT e.id,e.usuario_id,e.tipo,e.concepto,e.importe,e.fecha,
    e.categoria_financiera_id,e.estado,'entry' AS source
    FROM finance_entries e WHERE {MANUAL_FILTER}
    UNION ALL
    SELECT d.id,s.usuario_id,d.tipo,d.concepto,COALESCE(d.importe_real,d.importe),
    COALESCE(d.fecha_real,d.fecha),d.categoria_financiera_id,d.estado,'due' AS source
    FROM finance_dues d JOIN finance_subscriptions s ON s.id=d.suscripcion_id
    WHERE d.estado='completed' '''


def rows(cursor, owner, start, end):
    cursor.execute(f'''SELECT r.*,c.nombre AS categoria_nombre,c.color AS categoria_color
        FROM ({SQL}) r LEFT JOIN finance_categories c
        ON c.id=r.categoria_financiera_id AND c.usuario_id=r.usuario_id AND c.tipo=r.tipo
        WHERE r.usuario_id=%s AND r.fecha >= %s AND r.fecha < %s''',(owner,start,end))
    return cursor.fetchall()
