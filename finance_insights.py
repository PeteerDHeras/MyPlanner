"""Categorías, presupuestos y series de datos para los gráficos financieros."""
from datetime import date, timedelta
import re

from recurrence import as_date
from finance_clock import today
import finance_records as records

DEFAULT_CATEGORIES = (
    ('income', 'Nómina', '#16a34a'), ('income', 'Otros ingresos', '#0d9488'),
    ('expense', 'Alimentación', '#f59e0b'), ('expense', 'Transporte', '#0ea5e9'),
    ('expense', 'Ocio', '#8b5cf6'), ('expense', 'Suscripciones', '#e11d48'),
    ('expense', 'Otros gastos', '#64748b'),
)


def month_bounds(value):
    if not isinstance(value, str) or not re.fullmatch(r'\d{4}-(0[1-9]|1[0-2])', value):
        raise ValueError('Selecciona un mes válido.')
    try:
        start = date.fromisoformat(value + '-01')
        end = shift_month(start, 1)
        return start, end
    except ValueError:
        raise ValueError('Selecciona un mes válido.') from None


def shift_month(value, offset):
    index = (value.year - 1) * 12 + value.month - 1 + offset
    if index < 0:
        raise ValueError('Mes fuera de rango.')
    year, month = divmod(index, 12)
    return date(year + 1, month + 1, 1)


def categories(cursor, owner):
    cursor.execute('SELECT * FROM finance_categories WHERE usuario_id=%s ORDER BY tipo,nombre,id', (owner,))
    return cursor.fetchall()


def initialize_categories(cursor, owner):
    """Migra las etiquetas libres sin perder movimientos ni recrear categorías renombradas."""
    cursor.execute('SELECT categorias_migradas FROM finance_profiles WHERE usuario_id=%s', (owner,))
    if cursor.fetchone()['categorias_migradas']:
        return
    rows = categories(cursor, owner)
    if not rows:
        for kind, name, color in DEFAULT_CATEGORIES:
            cursor.execute('INSERT INTO finance_categories (usuario_id,tipo,nombre,color) VALUES (%s,%s,%s,%s)', (owner,kind,name,color))
        rows = categories(cursor, owner)
    lookup = {(row['tipo'], row['nombre'].casefold()): row for row in rows}
    cursor.execute("SELECT id,tipo,categoria FROM finance_entries WHERE usuario_id=%s AND categoria_financiera_id IS NULL AND TRIM(categoria) <> ''", (owner,))
    for entry in cursor.fetchall():
        name = ' '.join(entry['categoria'].split())
        key = (entry['tipo'], name.casefold())
        if key not in lookup:
            cursor.execute('INSERT INTO finance_categories (usuario_id,tipo,nombre,color) VALUES (%s,%s,%s,%s)', (owner,entry['tipo'],name,'#64748b'))
            lookup[key] = dict(id=cursor.lastrowid)
        cursor.execute('UPDATE finance_entries SET categoria_financiera_id=%s WHERE id=%s AND usuario_id=%s', (lookup[key]['id'],entry['id'],owner))
    subscription_category = lookup.get(('expense','suscripciones'))
    if subscription_category:
        cursor.execute('UPDATE finance_subscriptions SET categoria_financiera_id=%s WHERE usuario_id=%s AND categoria_financiera_id IS NULL', (subscription_category['id'],owner))
        cursor.execute('''UPDATE finance_dues SET categoria_financiera_id=%s
            WHERE categoria_financiera_id IS NULL AND suscripcion_id IN
            (SELECT id FROM finance_subscriptions WHERE usuario_id=%s AND categoria_financiera_id=%s)''',
            (subscription_category['id'],owner,subscription_category['id']))
    cursor.execute('UPDATE finance_profiles SET categorias_migradas=1 WHERE usuario_id=%s', (owner,))


def resolve_category(cursor, owner, kind, value, existing=None, legacy=''):
    from finance_store import text
    if value is None and existing:
        value = existing
    if value is None and legacy:
        name = text(legacy, 50)
        row = next((c for c in categories(cursor, owner) if c['tipo']==kind and c['nombre'].casefold()==name.casefold()), None)
        if not row:
            cursor.execute('INSERT INTO finance_categories (usuario_id,tipo,nombre,color) VALUES (%s,%s,%s,%s)', (owner,kind,name,'#64748b'))
            value = cursor.lastrowid
        else:
            value = row['id']
    if value in (None, ''):
        return None
    if isinstance(value, bool):
        raise ValueError('La categoría financiera no es válida.')
    try:
        value = int(value)
    except (ValueError,TypeError):
        raise ValueError('La categoría financiera no es válida.') from None
    row = next((c for c in categories(cursor, owner) if c['id']==value and c['tipo']==kind), None)
    if not row or (row['archivada'] and value != existing):
        raise ValueError('Elige una categoría activa de tu cuenta y del tipo correcto.')
    return row


def mutate(cursor, owner, action, data, item_id):
    from finance_store import cents, owned, text
    if action == 'category':
        old = owned(cursor, 'finance_categories', owner, item_id) if item_id else None
        kind = data.get('tipo')
        if kind not in ('income','expense') or (old and old['tipo']!=kind):
            raise ValueError('El tipo de categoría no es válido o no puede cambiarse.')
        name = text(data.get('nombre'), 50)
        color = data.get('color','')
        if not re.fullmatch(r'#[0-9a-fA-F]{6}', color):
            raise ValueError('Elige un color válido.')
        if any(c['id']!=item_id and c['tipo']==kind and c['nombre'].casefold()==name.casefold() for c in categories(cursor, owner)):
            raise ValueError('Ya existe una categoría de ese tipo con ese nombre.')
        if old:
            cursor.execute('UPDATE finance_categories SET nombre=%s,color=%s WHERE id=%s AND usuario_id=%s', (name,color.lower(),item_id,owner))
        else:
            cursor.execute('INSERT INTO finance_categories (usuario_id,tipo,nombre,color) VALUES (%s,%s,%s,%s)', (owner,kind,name,color.lower()))
    elif action in ('archive_category','restore_category'):
        owned(cursor, 'finance_categories', owner, item_id)
        cursor.execute('UPDATE finance_categories SET archivada=%s WHERE id=%s AND usuario_id=%s', (int(action=='archive_category'),item_id,owner))
    elif action == 'budget':
        old = owned(cursor, 'finance_budgets', owner, item_id) if item_id else None
        category = resolve_category(cursor,owner,'expense',data.get('categoria_financiera_id'),existing=old['categoria_financiera_id'] if old else None)
        if not category:
            raise ValueError('Selecciona una categoría de gasto para el presupuesto.')
        start, _ = month_bounds(data.get('mes'))
        if old and as_date(old['mes']) != start:
            raise ValueError('Este presupuesto corresponde a otro mes.')
        if old and old['categoria_financiera_id'] != category['id']:
            raise ValueError('La categoría de un presupuesto existente no puede cambiarse.')
        amount = cents(data.get('limite'))
        cursor.execute('SELECT id FROM finance_budgets WHERE usuario_id=%s AND categoria_financiera_id=%s AND mes=%s', (owner,category['id'],start))
        row = cursor.fetchone()
        if row:
            cursor.execute('UPDATE finance_budgets SET limite=%s WHERE id=%s AND usuario_id=%s', (amount,row['id'],owner))
        else:
            cursor.execute('INSERT INTO finance_budgets (usuario_id,categoria_financiera_id,mes,limite) VALUES (%s,%s,%s,%s)', (owner,category['id'],start,amount))
    elif action == 'delete_budget':
        owned(cursor, 'finance_budgets', owner, item_id)
        cursor.execute('DELETE FROM finance_budgets WHERE id=%s AND usuario_id=%s', (item_id,owner))
    else:
        raise ValueError('Acción financiera no válida.')


def monthly_trend(cursor, owner, start, end, selected=False, as_of=None):
    """Combina registros y previsiones sin crear vencimientos ni movimientos."""
    from finance_store import due_dates

    as_of = as_of or today()
    first = start.replace(day=1)
    for _ in range(0 if selected else 5):
        try:
            first = shift_month(first,-1)
        except ValueError:
            break
    lower = start if selected else first
    buckets = {}
    current = first
    names = ['ene','feb','mar','abr','may','jun','jul','ago','sep','oct','nov','dic']
    while current < end:
        key = current.strftime('%Y-%m')
        buckets[key] = dict(month=key,label=f'{names[current.month-1]} {current.year}',
                            income=0,expense=0,forecast_income=0,forecast_expense=0)
        current = shift_month(current,1)

    def add(when, kind, amount, forecast=False):
        key = as_date(when).strftime('%Y-%m')
        buckets[key][('forecast_' if forecast else '')+kind] += amount

    # Un movimiento confirmado sustituye al vencimiento, con su importe y fecha reales.
    # Los registros futuros son previsiones hasta su fecha efectiva.
    cursor.execute(f'SELECT fecha,tipo,importe,estado FROM ({records.SQL}) r WHERE usuario_id=%s AND fecha >= %s AND fecha < %s', (owner,lower,end))
    for entry in cursor.fetchall():
        add(entry['fecha'],entry['tipo'],entry['importe'],entry['estado']=='pending' or as_date(entry['fecha'])>as_of)

    cursor.execute('SELECT * FROM finance_subscriptions WHERE usuario_id=%s', (owner,))
    rules = {row['id']:row for row in cursor.fetchall()}
    cursor.execute('''SELECT d.* FROM finance_dues d
        JOIN finance_subscriptions s ON s.id=d.suscripcion_id
        WHERE s.usuario_id=%s AND ((d.fecha >= %s AND d.fecha < %s)
          OR (d.fecha_real >= %s AND d.fecha_real < %s))''', (owner,lower,end,lower,end))
    known = set()
    for due in cursor.fetchall():
        when = as_date(due['fecha'])
        known.add((due['suscripcion_id'],when))
        # La pausa conserva el histórico pendiente, pero no proyecta el futuro.
        rule = rules[due['suscripcion_id']]
        effective = as_date(due['fecha_real']) if due['fecha_real'] else when
        if due['estado']=='pending' and not rule['eliminada'] and (rule['activa'] or effective<as_of) and lower<=effective<end:
            add(effective,due['tipo'],due['importe_real'] if due['importe_real'] is not None else due['importe'],True)
    # Completar meses que aún no tienen vencimientos guardados, sin materializarlos
    # ni crear avisos en la agenda al abrir el gráfico.
    for rule in rules.values():
        if rule['activa'] and not rule['eliminada']:
            for when in due_dates(rule,lower,end):
                if (rule['id'],when) not in known:
                    add(when,rule['tipo'],rule['importe'],True)

    trend = list(buckets.values())
    for row in trend:
        row.update(balance=row['income']-row['expense'],
                   projected_income=row['income']+row['forecast_income'],
                   projected_expense=row['expense']+row['forecast_expense'])
        row['projected_balance'] = row['projected_income']-row['projected_expense']
    maximum = max((max(row['projected_income'],row['projected_expense']) for row in trend),default=0)
    for row in trend:
        for kind in ('income','expense'):
            total = row['projected_'+kind]
            row[kind+'_height'] = max(1,total*100/maximum) if total else 0
            row[kind+'_forecast_share'] = row['forecast_'+kind]*100/total if total else 0
    return dict(trend=trend,has_trend=bool(maximum),
                has_forecast=any(row['forecast_income'] or row['forecast_expense'] for row in trend))


def overview(cursor, owner, start, end, entries, budget_month=None, selected_trend=False, as_of=None):
    as_of = as_of or today()
    rows = categories(cursor, owner)
    grouped = {}
    for entry in entries:
        if entry['tipo'] != 'expense':
            continue
        key = entry['categoria_financiera_id']
        group = grouped.setdefault(key, dict(id=key,nombre=entry['categoria_nombre'] or 'Sin categoría',color=entry['categoria_color'] or '#94a3b8',total=0))
        group['total'] += entry['importe']
    spending = sorted(grouped.values(), key=lambda row: (-row['total'],row['nombre']))
    total = sum(row['total'] for row in spending)
    for row in spending:
        row['percentage'] = round(row['total'] * 100 / total) if total else 0
    budget_start,budget_end = month_bounds(budget_month) if budget_month else (start,end)
    cursor.execute(f'''SELECT categoria_financiera_id,SUM(importe) AS total FROM ({records.SQL}) r
        WHERE usuario_id=%s AND tipo='expense' AND estado='completed' AND fecha >= %s AND fecha < %s GROUP BY categoria_financiera_id''',
        (owner,budget_start,min(budget_end,as_of+timedelta(days=1))))
    budget_spent = {row['categoria_financiera_id']:int(row['total']) for row in cursor.fetchall()}
    cursor.execute('''SELECT b.*,c.nombre,c.color,c.archivada FROM finance_budgets b
        JOIN finance_categories c ON c.id=b.categoria_financiera_id AND c.usuario_id=b.usuario_id AND c.tipo='expense'
        WHERE b.usuario_id=%s AND b.mes=%s ORDER BY c.nombre''', (owner,budget_start))
    budgets = cursor.fetchall()
    for budget in budgets:
        spent = budget_spent.get(budget['categoria_financiera_id'],0)
        budget.update(spent=spent,remaining=max(0,budget['limite']-spent),over=max(0,spent-budget['limite']),
                      percentage=spent*100//budget['limite'],bar=min(100,spent*100//budget['limite']),
                      status='over' if spent>budget['limite'] else 'reached' if spent==budget['limite'] else 'near' if spent*100>=budget['limite']*80 else 'ok')
    return dict(finance_categories=rows,spending=spending,budgets=budgets,
                budget_alerts=[b for b in budgets if b['status']!='ok'],
                **monthly_trend(cursor,owner,start,end,selected=selected_trend,as_of=as_of))
