r"""Datos ficticios y retirables. Solo abre .dev/myplanner.sqlite, nunca TiDB.

Desde la raíz: .\venv\Scripts\python.exe scripts/demo_finanzas.py --email dev@example.com
Añadir --remove para retirar únicamente los registros identificados en el manifiesto local.
"""
import argparse
import json
from pathlib import Path
import sqlite3
import sys
from datetime import date, timedelta

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from finance_store import due_dates, euro
from finance_insights import shift_month


def remove_demo(conn, manifest):
    owner = manifest['owner']
    with conn:
        for subscription in manifest['subscriptions']:
            dues = conn.execute('SELECT evento_id,movimiento_id FROM finance_dues WHERE suscripcion_id=?', (subscription,)).fetchall()
            conn.execute('DELETE FROM finance_subscriptions WHERE id=? AND usuario_id=?', (subscription,owner))
            for due in dues:
                conn.execute('DELETE FROM eventos WHERE id=? AND creador_evento=?', (due['evento_id'],owner))
                conn.execute('DELETE FROM finance_entries WHERE id=? AND usuario_id=?', (due['movimiento_id'],owner))
        for key,table in [('entries','finance_entries'),('budgets','finance_budgets'),('goals','finance_goals')]:
            for item in manifest[key]:
                conn.execute(f'DELETE FROM {table} WHERE id=? AND usuario_id=?', (item,owner))
        for category in manifest['categories']:
            # Si se ha reutilizado una categoría demo para otros datos, conservarla.
            used = any(conn.execute(f'SELECT 1 FROM {table} WHERE categoria_financiera_id=? LIMIT 1', (category,)).fetchone()
                       for table in ('finance_entries','finance_budgets','finance_subscriptions','finance_dues'))
            if not used:
                conn.execute('DELETE FROM finance_categories WHERE id=? AND usuario_id=?',(category,owner))


def seed(conn, owner, today):
    manifest = dict(owner=owner,date=today.isoformat(),categories=[],entries=[],subscriptions=[],budgets=[],goals=[])
    month = today.replace(day=1)
    names = [('salary','income','Nómina','#16a34a'),('extra','income','Otros ingresos','#0d9488'),
             ('food','expense','Alimentación','#f59e0b'),('transport','expense','Transporte','#0ea5e9'),
             ('leisure','expense','Ocio','#8b5cf6'),('subscription','expense','Suscripciones','#e11d48'),
             ('home','expense','Hogar','#64748b')]
    categories = {}

    def entry(kind, name, amount, when, category):
        cursor = conn.execute('''INSERT INTO finance_entries
            (usuario_id,tipo,concepto,importe,fecha,categoria,notas,categoria_financiera_id)
            VALUES (?,?,?,?,?,?,?,?)''',
            (owner,kind,'Demo · '+name,amount,when.isoformat(),'Demo · '+categories[category][1],
             'Dato ficticio de demostración. No corresponde a un movimiento real.',categories[category][0]))
        manifest['entries'].append(cursor.lastrowid)
        return cursor.lastrowid

    with conn:
        for key,kind,name,color in names:
            cursor = conn.execute('INSERT INTO finance_categories (usuario_id,tipo,nombre,color) VALUES (?,?,?,?)',
                                  (owner,kind,'Demo · '+name,color))
            categories[key] = (cursor.lastrowid,name)
            manifest['categories'].append(cursor.lastrowid)
        # Cinco meses anteriores con ingresos y gastos variados, sin reservas duplicadas.
        for offset in range(5,0,-1):
            first = shift_month(month,-offset)
            entry('income','Nómina '+first.strftime('%m/%Y'),220000+(5-offset)*2500,first,'salary')
            for category,name,amount,day in [('home','Alquiler y suministros',105000,2),
                    ('food','Compras del mes',38000+offset*2100,10),
                    ('transport','Transporte del mes',12000+offset*700,12),
                    ('leisure','Ocio del mes',18000+offset*1300,18),
                    ('subscription','Servicios del mes',8900,22)]:
                entry('expense',name+' '+first.strftime('%m/%Y'),amount,first.replace(day=day),category)
        entry('income','Nómina del mes',230000,month,'salary')
        entry('income','Venta de segunda mano',12000,min(today,month+timedelta(days=7)),'extra')
        expenses = [('home','Alquiler',95000,1),('food','Supermercado',8640,3),
                    ('food','Compra semanal',7420,8),('food','Mercado',5690,14),
                    ('transport','Abono transporte',4200,2),('transport','Gasolina',2800,11),
                    ('leisure','Cena con amigos',3490,5),('leisure','Cine y merienda',2995,9),('leisure','Partido de pádel',2000,13)]
        for category,name,amount,day in expenses:
            entry('expense',name,amount,min(today,month.replace(day=day)),category)
        for category,limit in [('food',20000),('leisure',10000),('transport',15000),('subscription',9000),('home',110000)]:
            cursor = conn.execute('INSERT INTO finance_budgets (usuario_id,categoria_financiera_id,mes,limite) VALUES (?,?,?,?)',
                                  (owner,categories[category][0],month.isoformat(),limit))
            manifest['budgets'].append(cursor.lastrowid)
        profile = conn.execute('SELECT * FROM finance_profiles WHERE usuario_id=?',(owner,)).fetchone()
        if not profile or not profile['configurada']:
            raise SystemExit('Configura primero el punto de partida en Finanzas; la demo conserva ese saldo.')
        # Dos pagos ya confirmados, uno vencido y tres próximos; fin acotado a tres meses.
        subscriptions = [('Internet',3590,-9,'monthly',True),('Música',1099,-6,'monthly',True),
                         ('Gimnasio',2990,0,'monthly',False),('Series',1299,1,'monthly',False),
                         ('Seguro anual',24000,12,'yearly',False),('Almacenamiento',299,-3,'monthly',False)]
        for name,amount,offset,frequency,paid in subscriptions:
            first = today+timedelta(days=offset)
            until = shift_month(month,3)-timedelta(days=1)
            cursor = conn.execute('''INSERT INTO finance_subscriptions
                (usuario_id,nombre,importe,frecuencia,primera_fecha,fecha_fin,calendario,activa,categoria_financiera_id)
                VALUES (?,?,?,?,?,?,1,1,?)''',
                (owner,'Demo · '+name,amount,frequency,first.isoformat(),until.isoformat(),categories['subscription'][0]))
            sub_id = cursor.lastrowid
            manifest['subscriptions'].append(sub_id)
            sub = dict(primera_fecha=first,fecha_fin=until,frecuencia=frequency)
            for due in due_dates(sub,today-timedelta(days=31),until+timedelta(days=1)):
                event = conn.execute('''INSERT INTO eventos
                    (nombre,descripcion,fecha_evento,hora_evento,creador_evento,fecha_fin,hora_fin,categoria_id,todo_el_dia)
                    VALUES (?,?,?,'00:00',?,?,'23:59',?,1)''',
                    ('Demo · '+name+' · '+euro(amount),'Aviso ficticio de una suscripción demo.',due.isoformat(),owner,due.isoformat(),profile['gasto_categoria_id']))
                movement = entry('expense',name+' (pagado)',amount,today,'subscription') if paid and due==first else None
                conn.execute('''INSERT INTO finance_dues
                    (suscripcion_id,fecha,importe,concepto,evento_id,movimiento_id,categoria_financiera_id) VALUES (?,?,?,?,?,?,?)''',
                    (sub_id,due.isoformat(),amount,'Demo · '+name,event.lastrowid,movement,categories['subscription'][0]))
        for name,target,saved in [('Vacaciones',150000,25000),('Fondo de imprevistos',100000,15000)]:
            cursor = conn.execute('INSERT INTO finance_goals (usuario_id,nombre,objetivo) VALUES (?,?,?)',(owner,'Demo · '+name,target))
            manifest['goals'].append(cursor.lastrowid)
            conn.execute('INSERT INTO finance_savings (objetivo_id,importe,fecha) VALUES (?,?,?)',(cursor.lastrowid,saved,today.isoformat()))
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--email',required=True)
    parser.add_argument('--remove',action='store_true')
    args = parser.parse_args()
    path = ROOT/'.dev/myplanner.sqlite'
    if not path.is_file():
        raise SystemExit('No existe SQLite local. Arranca dev.py primero.')
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute('PRAGMA foreign_keys=ON')
    user = conn.execute('SELECT id FROM usuario WHERE email=? COLLATE NOCASE',(args.email,)).fetchone()
    if not user:
        raise SystemExit('La cuenta no existe en SQLite local.')
    manifest_path = ROOT/'.dev'/f'finance-demo-{user["id"]}.json'
    if args.remove:
        if not manifest_path.exists():
            raise SystemExit('No hay manifiesto de demo para esta cuenta.')
        manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
        if manifest['owner'] != user['id']:
            raise SystemExit('El manifiesto no corresponde a esta cuenta.')
        remove_demo(conn,manifest)
        manifest_path.unlink()
        print('Retirada únicamente la demo de SQLite local.')
    elif manifest_path.exists():
        print('La demo ya está cargada. No se han duplicado registros.')
    else:
        # Copia previa local para revisión; la retirada usa IDs y no restaura toda la base.
        backup_path = ROOT/'.dev'/f'before-finance-demo-{user["id"]}.sqlite'
        if not backup_path.exists():
            with sqlite3.connect(backup_path) as backup:
                conn.backup(backup)
        manifest = seed(conn,user['id'],date.today())
        manifest_path.write_text(json.dumps(manifest,indent=2),encoding='utf-8')
        print({key:len(manifest[key]) for key in ('entries','categories','subscriptions','budgets','goals')})
        print('Demo creada solo en SQLite local para',args.email)
    conn.close()


if __name__ == '__main__':
    main()
