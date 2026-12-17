"""Gestor financiero. Todos los importes se guardan en céntimos enteros."""
import calendar
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation

import db
from recurrence import as_date
import finance_insights as insights
from finance_clock import today


def cents(value, signed=False):
    try:
        amount = Decimal(str(value).strip().replace(',', '.'))
        if not amount.is_finite() or amount.as_tuple().exponent < -2 or abs(amount) > Decimal('9999999999.99'):
            raise ValueError()
        result = int(amount * 100)
        if not signed and result <= 0:
            raise ValueError()
        return result
    except (InvalidOperation, ValueError, TypeError):
        raise ValueError('Introduce un importe válido en euros, con un máximo de dos decimales.') from None


def euro(value):
    return f'{Decimal(value) / 100:,.2f}'.replace(',', 'X').replace('.', ',').replace('X', '.') + ' €'


def text(value, maximum=100, required=True):
    value = ' '.join((value or '').split())
    if (required and len(value) < 2) or len(value) > maximum or '<' in value or '>' in value:
        raise ValueError(f'El texto debe tener entre {2 if required else 0} y {maximum} caracteres.')
    return value


def owned(cursor, table, owner, item_id):
    # table procede exclusivamente de las constantes de este módulo.
    cursor.execute(f'SELECT * FROM {table} WHERE id = %s AND usuario_id = %s FOR UPDATE', (item_id, owner))
    row = cursor.fetchone()
    if not row:
        raise ValueError('No se ha encontrado el elemento en tu cuenta.')
    return row


def profile(owner):
    conn = db.get_connection()
    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute('SELECT id FROM usuario WHERE id = %s FOR UPDATE', (owner,))
        cursor.fetchone()
        cursor.execute('SELECT * FROM finance_profiles WHERE usuario_id = %s', (owner,))
        result = cursor.fetchone()
        if not result:
            cursor.execute('SELECT id FROM categorias_evento WHERE usuario_id = %s AND nombre = %s', (owner, 'Gastos'))
            category = cursor.fetchone()
            if not category:
                cursor.execute('INSERT INTO categorias_evento (usuario_id,nombre,color) VALUES (%s,%s,%s)', (owner, 'Gastos', '#e11d48'))
                category = dict(id=cursor.lastrowid)
            cursor.execute('INSERT INTO finance_profiles (usuario_id,gasto_categoria_id) VALUES (%s,%s)', (owner, category['id']))
            result = dict(usuario_id=owner, saldo_inicial=0, gasto_categoria_id=category['id'],configurada=0)
        if not result.get('ingreso_categoria_id'):
            cursor.execute('SELECT id FROM categorias_evento WHERE usuario_id=%s AND nombre=%s',(owner,'Ingresos'))
            income_category = cursor.fetchone()
            if not income_category:
                cursor.execute('INSERT INTO categorias_evento (usuario_id,nombre,color) VALUES (%s,%s,%s)',(owner,'Ingresos','#16a34a'))
                income_category = dict(id=cursor.lastrowid)
            cursor.execute('UPDATE finance_profiles SET ingreso_categoria_id=%s WHERE usuario_id=%s',(income_category['id'],owner))
            result['ingreso_categoria_id'] = income_category['id']
        insights.initialize_categories(cursor, owner)
        conn.commit()
        return result
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def due_dates(subscription, start, end):
    first = as_date(subscription['primera_fecha'])
    until = as_date(subscription['fecha_fin']) if subscription['fecha_fin'] else None
    frequency = subscription['frecuencia']
    if frequency in ('weekly','biweekly'):
        step = 7 if frequency=='weekly' else 14
        current = first+timedelta(days=max(0,((start-first).days+step-1)//step)*step)
        while current < end and (not until or current<=until):
            yield current
            try:
                current += timedelta(days=step)
            except OverflowError:
                break
        return
    step = {'monthly':1,'quarterly':3,'yearly':12}[frequency]
    anchor = (first.year-1)*12+first.month-1
    lower = (start.year-1)*12+start.month-1
    index = anchor+max(0,(lower-anchor)//step)*step
    while True:
        year,month = divmod(index,12)
        if year>=9999:
            break
        due = date(year+1,month+1,min(first.day,calendar.monthrange(year+1,month+1)[1]))
        if due>=end or (until and due>until):
            break
        if due>=first and due>=start:
            yield due
        index += step


def ensure_calendar(owner=None, start=None, end=None):
    start = as_date(start) if start else today() - timedelta(days=31)
    end = as_date(end) if end else today() + timedelta(days=94)
    if end <= start or (end - start).days > 732:
        raise ValueError('Consulta un rango de hasta dos años.')
    conn = db.get_connection()
    changed = False
    try:
        cursor = conn.cursor(dictionary=True)
        sql = '''SELECT s.*,p.gasto_categoria_id,p.ingreso_categoria_id FROM finance_subscriptions s
            JOIN finance_profiles p ON p.usuario_id = s.usuario_id WHERE s.activa = 1'''
        params = ()
        if owner is not None:
            sql += ' AND s.usuario_id = %s'
            params = (owner,)
        cursor.execute(sql + ' ORDER BY s.id FOR UPDATE', params)
        for subscription in cursor.fetchall():
            cursor.execute('SELECT fecha FROM finance_dues WHERE suscripcion_id = %s AND fecha >= %s AND fecha < %s', (subscription['id'], start, end))
            known = {as_date(row['fecha']) for row in cursor.fetchall()}
            for due in due_dates(subscription, start, end):
                if due in known:
                    continue
                event_id = None
                if subscription['calendario']:
                    cursor.execute('''INSERT INTO eventos
                        (nombre,descripcion,fecha_evento,hora_evento,creador_evento,fecha_fin,hora_fin,categoria_id,todo_el_dia)
                        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,1)''',
                        (f'{subscription["nombre"]} · {euro(subscription["importe"])}',
                         'Movimiento recurrente previsto. Confírmalo desde Finanzas.', due, '00:00',
                         subscription['usuario_id'], due, '23:59', subscription['ingreso_categoria_id'] if subscription['tipo']=='income' else subscription['gasto_categoria_id']))
                    event_id = cursor.lastrowid
                    changed = True
                cursor.execute('INSERT INTO finance_dues (suscripcion_id,fecha,importe,concepto,evento_id,categoria_financiera_id,tipo) VALUES (%s,%s,%s,%s,%s,%s,%s)',
                               (subscription['id'], due, subscription['importe'], subscription['nombre'], event_id, subscription['categoria_financiera_id'],subscription['tipo']))
        conn.commit()
        if changed:
            db.invalidate_cache('obtener_eventos')
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def totals(cursor, owner, opening, as_of=None):
    as_of = as_of or today()
    cursor.execute("SELECT COALESCE(SUM(CASE WHEN tipo = 'income' THEN importe ELSE -importe END),0) AS total FROM finance_entries WHERE usuario_id = %s AND estado='completed' AND fecha <= %s", (owner,as_of))
    balance = opening + int(cursor.fetchone()['total'])
    cursor.execute('SELECT COALESCE(SUM(s.importe),0) AS total FROM finance_savings s JOIN finance_goals g ON g.id = s.objetivo_id WHERE g.usuario_id = %s AND s.fecha <= %s', (owner,as_of))
    reserved = int(cursor.fetchone()['total'])
    return dict(balance=balance, reserved=reserved, available=balance-reserved)


def pending_dues(cursor, owner, today, days=60):
    cursor.execute('''SELECT d.*,s.nombre AS suscripcion_nombre,c.nombre AS categoria_nombre,c.color AS categoria_color
        FROM finance_dues d JOIN finance_subscriptions s ON s.id=d.suscripcion_id
        LEFT JOIN finance_categories c ON c.id=d.categoria_financiera_id AND c.usuario_id=s.usuario_id AND c.tipo=d.tipo
        WHERE s.usuario_id=%s AND d.movimiento_id IS NULL AND (s.activa=1 OR d.fecha < %s)
        AND d.fecha >= %s AND d.fecha < %s ORDER BY d.fecha,d.id''',
        (owner,today,today-timedelta(days=31),today+timedelta(days=days+1)))
    rows = cursor.fetchall()
    for row in rows:
        row['scheduled'] = False
    cursor.execute('''SELECT e.id AS entry_id,e.tipo,e.concepto,e.importe,e.fecha,e.estado,e.categoria_financiera_id,
        c.nombre AS categoria_nombre,c.color AS categoria_color FROM finance_entries e
        LEFT JOIN finance_categories c ON c.id=e.categoria_financiera_id AND c.usuario_id=e.usuario_id AND c.tipo=e.tipo
        WHERE e.usuario_id=%s AND (e.estado='pending' OR e.fecha > %s)
        AND e.fecha >= %s AND e.fecha <= %s ORDER BY e.fecha,e.id''',
        (owner,today,today-timedelta(days=31),today+timedelta(days=days)))
    for entry in cursor.fetchall():
        entry.update(scheduled=entry['estado']=='completed',evento_id=None,id=None)
        rows.append(entry)
    rows.sort(key=lambda row:(as_date(row['fecha']),row.get('id') or row.get('entry_id')))
    for due in rows:
        offset = (as_date(due['fecha'])-today).days
        due.update(days=offset,date_label=as_date(due['fecha']).strftime('%d/%m/%Y'),
                   when=f'Venció hace {-offset} días' if offset<0 else 'Hoy' if offset==0 else 'Mañana' if offset==1 else f'En {offset} días')
    return rows


def dashboard_summary(owner):
    """Lectura compacta sin cargar gráficos, movimientos ni presupuestos."""
    ensure_calendar(owner)
    conn = db.get_connection()
    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute('SELECT saldo_inicial,configurada FROM finance_profiles WHERE usuario_id=%s', (owner,))
        settings = cursor.fetchone()
        if not settings or not settings['configurada']:
            return dict(configured=False)
        result = totals(cursor,owner,settings['saldo_inicial'])
        pending = pending_dues(cursor,owner,today(),days=30)
        upcoming = [due for due in pending if due['days']>=0]
        overdue = [due for due in pending if due['days']<0]
        result.update(configured=True,upcoming=upcoming[:3],upcoming_count=len(upcoming),
                      upcoming_total=sum(due['importe'] for due in upcoming if due['tipo']=='expense'),
                      upcoming_expense_count=sum(due['tipo']=='expense' for due in upcoming),
                      upcoming_income_total=sum(due['importe'] for due in upcoming if due['tipo']=='income'),
                      overdue_count=sum(due['tipo']=='expense' for due in overdue),
                      overdue_total=sum(due['importe'] for due in overdue if due['tipo']=='expense'),
                      overdue_income_count=sum(due['tipo']=='income' for due in overdue))
        return result
    finally:
        conn.close()


def overview(owner, month, period=None, as_of=None):
    as_of = as_of or today()
    settings = profile(owner)
    start, end = (period['start'],period['end']) if period else insights.month_bounds(month)
    ensure_calendar(owner)
    ensure_calendar(owner, start, end)
    conn = db.get_connection()
    try:
        cursor = conn.cursor(dictionary=True)
        result = totals(cursor, owner, settings['saldo_inicial'],as_of)
        cursor.execute('''SELECT e.*,c.nombre AS categoria_nombre,c.color AS categoria_color FROM finance_entries e
            LEFT JOIN finance_categories c ON c.id=e.categoria_financiera_id AND c.usuario_id=e.usuario_id AND c.tipo=e.tipo
            WHERE e.usuario_id=%s AND e.fecha >= %s AND e.fecha < %s ORDER BY e.fecha DESC,e.id DESC''', (owner,start,end))
        entries = cursor.fetchall()
        for entry in entries:
            entry['programado'] = as_date(entry['fecha'])>as_of
            entry['pendiente'] = entry['estado']=='pending'
        actual_entries = [entry for entry in entries if not entry['programado'] and not entry['pendiente']]
        cursor.execute('SELECT * FROM finance_subscriptions WHERE usuario_id = %s ORDER BY activa DESC,nombre', (owner,))
        subscriptions = cursor.fetchall()
        cursor.execute('''SELECT d.*,s.activa,m.importe AS importe_real,m.fecha AS fecha_real,m.estado AS estado_real,
            c.nombre AS categoria_nombre,c.color AS categoria_color
            FROM finance_dues d JOIN finance_subscriptions s ON s.id=d.suscripcion_id
            LEFT JOIN finance_entries m ON m.id=d.movimiento_id AND m.usuario_id=s.usuario_id AND m.tipo=d.tipo
            LEFT JOIN finance_categories c ON c.id=d.categoria_financiera_id AND c.usuario_id=s.usuario_id AND c.tipo=d.tipo
            WHERE s.usuario_id=%s AND d.fecha >= %s AND d.fecha < %s ORDER BY d.fecha,d.id''', (owner,start,end))
        dues = cursor.fetchall()
        for due in dues:
            due['scheduled_movement'] = bool(due['estado_real']=='completed' and due['fecha_real'] and as_date(due['fecha_real'])>as_of)
        current_day = today()
        upcoming = pending_dues(cursor,owner,current_day)
        cursor.execute('''SELECT d.suscripcion_id,d.fecha FROM finance_dues d JOIN finance_subscriptions s ON s.id=d.suscripcion_id
            JOIN finance_entries m ON m.id=d.movimiento_id AND m.usuario_id=s.usuario_id AND m.estado='completed'
            WHERE s.usuario_id=%s AND d.fecha >= %s''', (owner,current_day))
        paid = {(row['suscripcion_id'],as_date(row['fecha'])) for row in cursor.fetchall()}
        for subscription in subscriptions:
            next_start = max(current_day,as_date(subscription['primera_fecha']))
            subscription['next_due'] = next((due for due in due_dates(subscription,next_start,next_start+timedelta(days=367))
                                            if (subscription['id'],due) not in paid),None) if subscription['activa'] else None
        subscriptions.sort(key=lambda s: (not s['activa'],s['next_due'] or date.max,s['nombre'].casefold()))
        cursor.execute('''SELECT g.*,COALESCE(SUM(s.importe),0) AS ahorrado FROM finance_goals g
            LEFT JOIN finance_savings s ON s.objetivo_id=g.id WHERE g.usuario_id=%s AND g.archivada=0 GROUP BY g.id ORDER BY g.id''', (owner,))
        goals = cursor.fetchall()
        cursor.execute('SELECT color FROM categorias_evento WHERE id=%s AND usuario_id=%s', (settings['gasto_categoria_id'],owner))
        category = cursor.fetchone()
        if not category:
            cursor.execute('SELECT color FROM categorias_evento WHERE usuario_id=%s AND es_default=1', (owner,))
            category = cursor.fetchone()
        cursor.execute('SELECT color FROM categorias_evento WHERE id=%s AND usuario_id=%s',(settings['ingreso_categoria_id'],owner))
        income_category = cursor.fetchone()
        movements = [dict(e,source='entry') for e in entries]
        for due in dues:
            if due['movimiento_id'] is None and (due['activa'] or as_date(due['fecha'])<as_of):
                movements.append(dict(due,source='due',estado='pending',pendiente=True,programado=as_date(due['fecha'])>as_of))
        movements.sort(key=lambda row:(as_date(row['fecha']),row['id']),reverse=True)
        result.update(entries=entries, movements=movements, subscriptions=subscriptions, dues=dues, goals=goals, settings=settings,
                      expense_color=category['color'] if category else '#5497f0',
                      income_color=income_category['color'] if income_category else '#5497f0',
                      income=sum(e['importe'] for e in actual_entries if e['tipo']=='income'),
                      expense=sum(e['importe'] for e in actual_entries if e['tipo']=='expense'),
                      scheduled_income=sum(e['importe'] for e in entries if e['tipo']=='income' and e['programado'] and not e['pendiente']),
                      scheduled_expense=sum(e['importe'] for e in entries if e['tipo']=='expense' and e['programado'] and not e['pendiente']),
                      as_of=as_of)
        result.update(insights.overview(cursor,owner,start,end,actual_entries,budget_month=month,
                                       selected_trend=bool(period and period['kind']!='mes'),as_of=as_of))
        default_subscription_category = next((c['id'] for c in result['finance_categories'] if c['tipo']=='expense' and c['nombre'].casefold()=='suscripciones' and not c['archivada']),None)
        result.update(upcoming=upcoming,upcoming_total=sum(d['importe'] for d in upcoming if d['days']>=0 and d['tipo']=='expense'),
                      upcoming_income_total=sum(d['importe'] for d in upcoming if d['days']>=0 and d['tipo']=='income'),
                      overdue_total=sum(d['importe'] for d in upcoming if d['days']<0 and d['tipo']=='expense'),
                      overdue_income_total=sum(d['importe'] for d in upcoming if d['days']<0 and d['tipo']=='income'),
                      subscription_category_id=default_subscription_category)
        return result
    finally:
        conn.close()


def change_entry_status(cursor, owner, item_id, state, data=None):
    if state not in ('pending','completed'):
        raise ValueError('Elige Pendiente o Pagado/Recibido.')
    entry = owned(cursor,'finance_entries',owner,item_id)
    if entry['estado']==state:
        return
    data = data or {}
    amount = cents(data['importe']) if state=='completed' and data.get('importe') else entry['importe']
    when = as_date(data['fecha']) if state=='completed' and data.get('fecha') else as_date(entry['fecha'])
    cursor.execute('UPDATE finance_entries SET estado=%s,importe=%s,fecha=%s WHERE id=%s AND usuario_id=%s',
                   (state,amount,when,item_id,owner))


def mutate(owner, action, data, item_id=None):
    settings = profile(owner)
    conn = db.get_connection()
    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute('SELECT * FROM finance_profiles WHERE usuario_id=%s FOR UPDATE', (owner,))
        settings = cursor.fetchone()
        if action in ('category','archive_category','restore_category','budget','delete_budget'):
            insights.mutate(cursor,owner,action,data,item_id)
        elif action == 'start':
            if settings['configurada']:
                raise ValueError('Ya has configurado el inicio. Ajusta tu saldo o tus reservas desde Configuración y Ahorros.')
            available = cents(data.get('disponible','0'),signed=True)
            saved = cents(data.get('ahorros','0'),signed=True)
            if saved < 0:
                raise ValueError('Los ahorros iniciales no pueden ser negativos.')
            opening = cents(Decimal(available+saved)/100,signed=True)
            goal_name = text(data.get('nombre_ahorro') or 'Ahorros iniciales')
            target = cents(data['objetivo_ahorro']) if data.get('objetivo_ahorro') else saved
            if saved and target < saved:
                raise ValueError('La meta de ahorro no puede ser menor que los ahorros iniciales.')
            cursor.execute('UPDATE finance_profiles SET saldo_inicial=%s,configurada=1 WHERE usuario_id=%s', (opening,owner))
            if saved:
                cursor.execute('INSERT INTO finance_goals (usuario_id,nombre,objetivo) VALUES (%s,%s,%s)', (owner,goal_name,target))
                goal_id = cursor.lastrowid
                cursor.execute('INSERT INTO finance_savings (objetivo_id,importe,fecha) VALUES (%s,%s,%s)', (goal_id,saved,today()))
        elif action == 'settings':
            import re
            color = data.get('color', '')
            if not re.fullmatch(r'#[0-9a-fA-F]{6}', color):
                raise ValueError('El color de gastos no es válido.')
            amount = cents(data.get('saldo_inicial'), signed=True)
            category = settings['gasto_categoria_id']
            cursor.execute('SELECT id FROM categorias_evento WHERE id=%s AND usuario_id=%s', (category, owner))
            if not cursor.fetchone():
                cursor.execute('SELECT id FROM categorias_evento WHERE usuario_id=%s AND nombre=%s', (owner, 'Gastos'))
                row = cursor.fetchone()
                if row:
                    category = row['id']
                else:
                    cursor.execute('INSERT INTO categorias_evento (usuario_id,nombre,color) VALUES (%s,%s,%s)', (owner, 'Gastos', color))
                    category = cursor.lastrowid
            cursor.execute('UPDATE categorias_evento SET color=%s WHERE id=%s AND usuario_id=%s', (color,category,owner))
            cursor.execute('UPDATE finance_profiles SET saldo_inicial=%s,gasto_categoria_id=%s,configurada=1 WHERE usuario_id=%s', (amount,category,owner))
            income_color = data.get('color_ingresos')
            if income_color is not None and not re.fullmatch(r'#[0-9a-fA-F]{6}',income_color):
                raise ValueError('El color de ingresos no es válido.')
            income_id = settings['ingreso_categoria_id']
            cursor.execute('SELECT id FROM categorias_evento WHERE id=%s AND usuario_id=%s',(income_id,owner))
            if not cursor.fetchone():
                cursor.execute('SELECT id FROM categorias_evento WHERE nombre=%s AND usuario_id=%s',('Ingresos',owner))
                income = cursor.fetchone()
                if not income:
                    cursor.execute('INSERT INTO categorias_evento (usuario_id,nombre,color) VALUES (%s,%s,%s)',(owner,'Ingresos',income_color or '#16a34a'))
                    income = dict(id=cursor.lastrowid)
                income_id = income['id']
            if income_color:
                cursor.execute('UPDATE categorias_evento SET color=%s WHERE id=%s AND usuario_id=%s',(income_color,income_id,owner))
            cursor.execute('UPDATE finance_profiles SET ingreso_categoria_id=%s WHERE usuario_id=%s',(income_id,owner))
        elif action == 'entry':
            row = owned(cursor, 'finance_entries', owner, item_id) if item_id else None
            kind = data.get('tipo')
            if kind not in ('income','expense'):
                raise ValueError('Elige ingreso o gasto.')
            if row:
                cursor.execute('SELECT tipo FROM finance_dues WHERE movimiento_id=%s', (item_id,))
                linked = cursor.fetchone()
                if linked and kind != linked['tipo']:
                    raise ValueError('El movimiento debe conservar el tipo de la recurrencia confirmada.')
            category = insights.resolve_category(cursor,owner,kind,data.get('categoria_financiera_id'),
                       existing=row['categoria_financiera_id'] if row else None,legacy=data.get('categoria',''))
            state = data.get('estado',row['estado'] if row else 'completed')
            if state not in ('pending','completed'):
                raise ValueError('Elige Pendiente o Pagado/Recibido.')
            values = (kind,text(data.get('concepto')),cents(data.get('importe')),as_date(data.get('fecha')),
                      category['nombre'] if category else '',text(data.get('notas'),500,False),category['id'] if category else None,state)
            if item_id:
                cursor.execute('UPDATE finance_entries SET tipo=%s,concepto=%s,importe=%s,fecha=%s,categoria=%s,notas=%s,categoria_financiera_id=%s,estado=%s WHERE id=%s AND usuario_id=%s', (*values,item_id,owner))
            else:
                cursor.execute('INSERT INTO finance_entries (tipo,concepto,importe,fecha,categoria,notas,categoria_financiera_id,estado,usuario_id) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)', (*values,owner))
        elif action == 'set_status':
            change_entry_status(cursor,owner,item_id,data.get('estado'),data)
        elif action == 'delete_entry':
            owned(cursor, 'finance_entries', owner, item_id)
            cursor.execute('UPDATE finance_dues SET movimiento_id=NULL WHERE movimiento_id=%s', (item_id,))
            cursor.execute('DELETE FROM finance_entries WHERE id=%s AND usuario_id=%s', (item_id,owner))
        elif action == 'subscription':
            old = owned(cursor, 'finance_subscriptions', owner, item_id) if item_id else None
            kind = data.get('tipo',old['tipo'] if old else 'expense')
            if kind not in ('income','expense') or (old and kind!=old['tipo']):
                raise ValueError('Elige ingreso o gasto. El tipo de una recurrencia existente no puede cambiarse.')
            frequency = data.get('frecuencia')
            if frequency not in ('weekly','biweekly','monthly','quarterly','yearly'):
                raise ValueError('Elige una frecuencia válida.')
            first = as_date(data.get('primera_fecha'))
            until = as_date(data['fecha_fin']) if data.get('fecha_fin') else None
            if until and until < first:
                raise ValueError('El final de la suscripción debe ser posterior al inicio.')
            fallback = next((c['id'] for c in insights.categories(cursor,owner) if c['tipo']==kind and c['nombre'].casefold()==('nómina' if kind=='income' else 'suscripciones') and not c['archivada']),None)
            category = insights.resolve_category(cursor,owner,kind,data.get('categoria_financiera_id', old['categoria_financiera_id'] if old else fallback),
                       existing=old['categoria_financiera_id'] if old else None)
            values = (text(data.get('nombre')),cents(data.get('importe')),frequency,first,until,
                      int(bool(data.get('calendario'))),int(bool(data.get('activa'))),category['id'] if category else None,kind)
            if old:
                # Mantener pagos e histórico; regenerar únicamente avisos futuros pendientes.
                clear_pending(cursor, item_id)
                cursor.execute('UPDATE finance_subscriptions SET nombre=%s,importe=%s,frecuencia=%s,primera_fecha=%s,fecha_fin=%s,calendario=%s,activa=%s,categoria_financiera_id=%s,tipo=%s WHERE id=%s AND usuario_id=%s', (*values,item_id,owner))
            else:
                cursor.execute('INSERT INTO finance_subscriptions (nombre,importe,frecuencia,primera_fecha,fecha_fin,calendario,activa,categoria_financiera_id,tipo,usuario_id) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)', (*values,owner))
        elif action == 'stop_subscription':
            owned(cursor, 'finance_subscriptions', owner, item_id)
            clear_pending(cursor, item_id)
            cursor.execute('UPDATE finance_subscriptions SET activa=0 WHERE id=%s AND usuario_id=%s', (item_id,owner))
        elif action == 'pay':
            cursor.execute('SELECT d.* FROM finance_dues d JOIN finance_subscriptions s ON s.id=d.suscripcion_id WHERE d.id=%s AND s.usuario_id=%s FOR UPDATE', (item_id,owner))
            due = cursor.fetchone()
            if not due:
                raise ValueError('No se ha encontrado el vencimiento en tu cuenta.')
            if due['movimiento_id']:
                change_entry_status(cursor,owner,due['movimiento_id'],'completed',dict(data,fecha=data.get('fecha') or today().isoformat()))
            else:
                category = insights.resolve_category(cursor,owner,due['tipo'],due['categoria_financiera_id'],existing=due['categoria_financiera_id'])
                amount = cents(data['importe']) if data.get('importe') else due['importe']
                when = as_date(data['fecha']) if data.get('fecha') else today()
                cursor.execute("INSERT INTO finance_entries (usuario_id,tipo,concepto,importe,fecha,categoria,notas,categoria_financiera_id) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
                               (owner,due['tipo'],due['concepto'],amount,when,category['nombre'] if category else '',f'Vencimiento del {due["fecha"]}',category['id'] if category else None))
                entry_id = cursor.lastrowid
                cursor.execute('UPDATE finance_dues SET movimiento_id=%s WHERE id=%s', (entry_id,item_id))
        elif action == 'goal':
            values = (text(data.get('nombre')),cents(data.get('objetivo')))
            if item_id:
                owned(cursor, 'finance_goals', owner, item_id)
                cursor.execute('UPDATE finance_goals SET nombre=%s,objetivo=%s WHERE id=%s AND usuario_id=%s', (*values,item_id,owner))
            else:
                cursor.execute('INSERT INTO finance_goals (nombre,objetivo,usuario_id) VALUES (%s,%s,%s)', (*values,owner))
        elif action == 'saving':
            goal = owned(cursor, 'finance_goals', owner, item_id)
            if goal['archivada']:
                raise ValueError('El objetivo está archivado.')
            cursor.execute('SELECT COALESCE(SUM(importe),0) AS total FROM finance_savings WHERE objetivo_id=%s', (item_id,))
            saved = int(cursor.fetchone()['total'])
            amount = cents(data.get('importe'))
            if data.get('direccion') == 'withdraw':
                if amount > saved:
                    raise ValueError('No puedes retirar más de lo reservado en este objetivo.')
                amount = -amount
            elif data.get('direccion') == 'deposit':
                if amount > totals(cursor,owner,settings['saldo_inicial'])['available']:
                    raise ValueError('No hay suficiente saldo disponible para reservar ese importe.')
            else:
                raise ValueError('Elige aportar o retirar.')
            cursor.execute('INSERT INTO finance_savings (objetivo_id,importe,fecha) VALUES (%s,%s,%s)', (item_id,amount,today()))
        elif action == 'archive_goal':
            owned(cursor, 'finance_goals', owner, item_id)
            cursor.execute('SELECT COALESCE(SUM(importe),0) AS total FROM finance_savings WHERE objetivo_id=%s', (item_id,))
            if cursor.fetchone()['total']:
                raise ValueError('Retira el importe reservado antes de archivar el objetivo.')
            cursor.execute('UPDATE finance_goals SET archivada=1 WHERE id=%s AND usuario_id=%s', (item_id,owner))
        elif action == 'set_saving':
            goal = owned(cursor,'finance_goals',owner,item_id)
            if goal['archivada']:
                raise ValueError('El objetivo está archivado.')
            amount = cents(data.get('ahorro_actual'),signed=True)
            if amount<0:
                raise ValueError('El ahorro actual no puede ser negativo.')
            cursor.execute('SELECT COALESCE(SUM(importe),0) AS total FROM finance_savings WHERE objetivo_id=%s',(item_id,))
            previous = int(cursor.fetchone()['total'])
            difference = amount-previous
            if difference>0 and difference>totals(cursor,owner,settings['saldo_inicial'])['available']:
                raise ValueError('El ahorro supera tu saldo disponible. Revisa primero el saldo inicial en Configuración.')
            if difference:
                cursor.execute('INSERT INTO finance_savings (objetivo_id,importe,fecha) VALUES (%s,%s,%s)',(item_id,difference,today()))
        else:
            raise ValueError('Acción no válida.')
        if action in ('entry','goal','subscription','saving','set_saving'):
            cursor.execute('UPDATE finance_profiles SET configurada=1 WHERE usuario_id=%s', (owner,))
        conn.commit()
        db.invalidate_cache('obtener_eventos')
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def clear_pending(cursor, subscription_id):
    cursor.execute('SELECT id,evento_id FROM finance_dues WHERE suscripcion_id=%s AND fecha >= %s AND movimiento_id IS NULL', (subscription_id,today()))
    for due in cursor.fetchall():
        cursor.execute('DELETE FROM finance_dues WHERE id=%s', (due['id'],))
        if due['evento_id']:
            cursor.execute('DELETE FROM eventos WHERE id=%s', (due['evento_id'],))
