"""Ingresos/gastos previstos, confirmación y corrección de ahorros sin duplicar saldo."""
from datetime import date
from contextlib import closing
from pathlib import Path
import sqlite3
import tempfile
import re
import unittest

import dev_database
import finance_store as store
import test_finance as support


class RecurringFrequencyTests(unittest.TestCase):
    def test_weekly_fortnightly_quarterly_keep_anchor_and_inclusive_end(self):
        for frequency,expected in [
            ('weekly',['2030-01-31','2030-02-07','2030-02-14','2030-02-21','2030-02-28']),
            ('biweekly',['2030-01-31','2030-02-14','2030-02-28']),
            ('quarterly',['2030-01-31','2030-04-30','2030-07-31','2030-10-31'])]:
            until = '2030-10-31' if frequency=='quarterly' else '2030-02-28'
            rule = dict(primera_fecha='2030-01-31',fecha_fin=until,frecuencia=frequency)
            with self.subTest(frequency=frequency):
                self.assertEqual([str(d) for d in store.due_dates(rule,date(2030,1,1),date(2031,1,1))],expected)
                self.assertEqual([str(d) for d in store.due_dates(rule,date(2030,2,1),date(2031,1,1))],expected[1:])


class RecurringFinanceTests(unittest.TestCase):
    setUpClass = classmethod(support.FinanceTests.setUpClass.__func__)
    create_account = support.FinanceTests.create_account
    token = support.FinanceTests.token
    post = support.FinanceTests.post
    login = support.FinanceTests.login
    google_http = support.FinanceTests.google_http
    action = support.FinanceTests.action
    subscription = support.FinanceTests.subscription

    def setUp(self):
        support.FinanceTests.setUp(self)
        store.profile(self.user['id'])

    def category(self, name):
        return self.database.execute('SELECT id FROM finance_categories WHERE usuario_id=? AND nombre=?',(self.user['id'],name)).fetchone()[0]

    def due(self, rule):
        store.ensure_calendar(self.user['id'],'2030-01-01','2030-04-01')
        return self.database.execute('SELECT id FROM finance_dues WHERE suscripcion_id=? ORDER BY fecha',(rule,)).fetchone()[0]

    def test_salary_is_pending_until_received_idempotent_and_reopened_without_a_movement(self):
        rule = self.subscription(tipo='income',nombre='Nómina',importe='2100',categoria_financiera_id=self.category('Nómina'))
        due = self.due(rule)
        self.assertEqual(store.overview(self.user['id'],'2030-01',as_of=date(2030,1,31))['balance'],0)
        self.action('pay',due,fecha='2030-01-31')
        self.action('pay',due,importe='9999',fecha='2030-02-01')
        row = self.database.execute('SELECT tipo,importe_real,estado FROM finance_dues WHERE id=?',(due,)).fetchone()
        self.assertEqual(row,('income',210000,'completed'))
        self.assertEqual(self.database.execute('SELECT COUNT(*) FROM finance_entries').fetchone()[0],0)
        summary = store.overview(self.user['id'],'2030-01',as_of=date(2030,1,31))
        self.assertEqual((summary['income'],summary['expense'],summary['balance']),(210000,0,210000))
        self.action('set_due_status',due,estado='invalid',status=400)
        self.action('set_due_status',due,estado='pending')
        self.assertIsNone(self.database.execute('SELECT movimiento_id FROM finance_dues WHERE id=?',(due,)).fetchone()[0])
        self.assertEqual(store.overview(self.user['id'],'2030-01',as_of=date(2030,1,31))['balance'],0)

    def test_weekly_variable_expense_uses_real_amount_date_and_month_budget(self):
        category = self.category('Transporte')
        rule = self.subscription(nombre='Gasolina',importe='40',frecuencia='weekly',primera_fecha='2030-01-01',fecha_fin='2030-01-15',categoria_financiera_id=category)
        due = self.due(rule)
        self.action('budget',mes='2030-02',limite='100',categoria_financiera_id=category)
        self.action('pay',due,importe='36.45',fecha='2030-02-01')
        summary = store.overview(self.user['id'],'2030-02',as_of=date(2030,2,28))
        self.assertEqual((summary['expense'],summary['budgets'][0]['spent']),(3645,3645))
        self.assertEqual(self.database.execute('SELECT importe FROM finance_dues WHERE id=?',(due,)).fetchone()[0],4000)
        paid = next(d for d in store.overview(self.user['id'],'2030-01')['dues'] if d['id']==due)
        self.assertEqual((paid['importe_real'],str(paid['fecha_real'])),(3645,'2030-02-01'))
        self.assertEqual(self.database.execute('SELECT COUNT(*) FROM finance_dues WHERE suscripcion_id=?',(rule,)).fetchone()[0],3)

    def test_forecast_splits_income_expense_and_calendar_colors_without_changing_balance(self):
        self.action('settings',saldo_inicial='100',color='#e11d48',color_ingresos='#16a34a')
        when = date.today().isoformat()
        self.subscription(tipo='income',nombre='Nómina futura',importe='2100',primera_fecha=when,frecuencia='yearly')
        self.subscription(nombre='Cuota',importe='45',primera_fecha=when,frecuencia='yearly')
        summary = store.overview(self.user['id'],date.today().strftime('%Y-%m'))
        self.assertEqual((summary['balance'],summary['income'],summary['expense']),(10000,0,0))
        self.assertEqual((summary['upcoming_total'],summary['upcoming_income_total']),(4500,210000))
        dashboard = store.dashboard_summary(self.user['id'])
        self.assertEqual((dashboard['upcoming_total'],dashboard['upcoming_income_total'],dashboard['upcoming_expense_count']),(4500,210000,1))
        colors = {r[0]:r[1] for r in self.database.execute('SELECT e.nombre,c.color FROM eventos e LEFT JOIN categorias_evento c ON c.id=e.categoria_id WHERE e.fecha_evento=?',(when,))}
        self.assertEqual(colors['Nómina futura · 2.100,00 €'],'#16a34a')
        self.assertEqual(colors['Cuota · 45,00 €'],'#e11d48')

    def test_income_category_owner_and_due_owner_are_checked(self):
        self.action('subscription',nombre='Tipo incorrecto',tipo='income',importe='2000',frecuencia='monthly',primera_fecha='2030-01-01',categoria_financiera_id=self.category('Transporte'),status=400)
        rule = self.subscription(tipo='income',nombre='Nómina privada')
        due = self.due(rule)
        category = self.category('Nómina')
        self.create_account(email='other@example.com')
        self.client.get('/logout')
        self.login(email='other@example.com')
        self.action('pay',due,status=400)
        self.action('subscription',rule,tipo='income',nombre='Intrusión',importe='1',frecuencia='weekly',primera_fecha='2030-01-01',status=400)
        self.action('subscription',tipo='income',nombre='Categoría ajena',importe='1',frecuencia='weekly',primera_fecha='2030-01-01',categoria_financiera_id=category,status=400)

    def test_edit_pause_income_preserves_confirmed_history_and_type(self):
        rule = self.subscription(tipo='income',nombre='Nómina',importe='2000')
        due = self.due(rule)
        self.action('pay',due,fecha='2030-01-31')
        self.action('subscription',rule,tipo='expense',nombre='No cambiar tipo',importe='2000',frecuencia='monthly',primera_fecha='2030-01-31',status=400)
        self.action('subscription',rule,tipo='income',nombre='Nómina actualizada',importe='2200',frecuencia='monthly',primera_fecha='2030-01-31',activa='1',calendario='1')
        self.due(rule)
        rows = self.database.execute('SELECT tipo,importe,movimiento_id FROM finance_dues ORDER BY fecha').fetchall()
        self.assertEqual([(r[0],r[1]) for r in rows],[('income',200000),('income',220000),('income',220000)])
        self.action('stop_subscription',rule)
        self.assertEqual(self.database.execute('SELECT COUNT(*) FROM finance_dues').fetchone()[0],1)
        self.assertEqual(self.database.execute('SELECT tipo,importe_real,estado FROM finance_dues').fetchone(),('income',200000,'completed'))
        self.assertEqual(self.database.execute('SELECT COUNT(*) FROM finance_entries').fetchone()[0],0)

    def test_invalid_confirmation_does_not_change_due_or_balance(self):
        due = self.due(self.subscription(tipo='income'))
        for values in (dict(importe='0'),dict(importe='1.001'),dict(importe='-1'),dict(fecha='2030-02-30')):
            self.action('pay',due,status=400,**values)
        self.assertEqual(self.database.execute('SELECT COUNT(*) FROM finance_entries').fetchone()[0],0)
        self.assertIsNone(self.database.execute('SELECT movimiento_id FROM finance_dues WHERE id=?',(due,)).fetchone()[0])

    def test_zero_start_and_recurring_ui_keep_optional_initial_data(self):
        html = self.client.get('/finanzas').get_data(as_text=True)
        self.assertIn('Empezar desde cero',html)
        self.action('start',disponible='0',ahorros='0')
        self.assertEqual(self.database.execute('SELECT COUNT(*) FROM finance_goals').fetchone()[0],0)
        when = date.today().isoformat()
        self.subscription(tipo='income',nombre='Nómina',primera_fecha=when,frecuencia='biweekly')
        html = self.client.get('/finanzas?pestana=suscripciones').get_data(as_text=True)
        for value in ('Recurrentes','Ingreso recurrente','Gasto recurrente','Marcar recibido','Ajustar importe o fecha','Cada dos semanas','Ingreso previsto'):
            self.assertIn(value,html)
        for kind in ('income','expense'):
            form = re.search(r'<dialog id="finance-recurring-'+kind+r'".*?</dialog>',html,re.S).group()
            self.assertIn('name="tipo" value="'+kind+'"',form)
            self.assertNotIn('<select name="tipo">',form)
        self.assertIn('Ingresos previstos en 30 días',self.client.get('/dashboard').get_data(as_text=True))

    def test_correct_savings_directly_without_income_expense_or_total_change(self):
        self.action('start',disponible='200',ahorros='1200')
        goal = self.database.execute('SELECT id FROM finance_goals').fetchone()[0]
        self.action('set_saving',goal,ahorro_actual='1000')
        summary = store.overview(self.user['id'],'2030-01')
        self.assertEqual((summary['balance'],summary['reserved'],summary['available']),(140000,100000,40000))
        self.action('set_saving',goal,ahorro_actual='1000')
        self.assertEqual(self.database.execute('SELECT COUNT(*) FROM finance_savings').fetchone()[0],2)
        self.action('set_saving',goal,ahorro_actual='0')
        self.assertEqual(store.overview(self.user['id'],'2030-01')['reserved'],0)
        self.assertEqual(self.database.execute('SELECT COUNT(*) FROM finance_entries').fetchone()[0],0)
        html = self.client.get('/finanzas?pestana=ahorros').get_data(as_text=True)
        self.assertIn('Corregir importe ahorrado',html)
        self.assertIn('Gestionar mis ahorros',html)

    def test_savings_correction_enforces_owner_limits_and_read_only_preview(self):
        self.action('start',disponible='200',ahorros='1200')
        goal = self.database.execute('SELECT id FROM finance_goals').fetchone()[0]
        self.action('set_saving',goal,ahorro_actual='1400.01',status=400)
        self.action('set_saving',goal,ahorro_actual='-1',status=400)
        self.create_account(email='other@example.com')
        self.client.get('/logout')
        self.login(email='other@example.com')
        self.action('set_saving',goal,ahorro_actual='0',status=400)
        self.database.execute('UPDATE usuario SET rol=3 WHERE email=?',('other@example.com',))
        self.database.commit()
        self.post(f'/admin/ver-como/{self.user["id"]}')
        self.assertEqual(self.client.post(f'/finanzas/accion/set_saving/{goal}',json={}).status_code,403)
        self.assertEqual(self.client.post('/finanzas/accion/subscription',json={'tipo':'income'}).status_code,403)


class RecurringFinanceMigrationTests(unittest.TestCase):
    def test_upgrade_preserves_old_subscription_due_payment_and_allows_new_frequencies(self):
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as directory:
            conn = sqlite3.connect(Path(directory)/'myplanner.sqlite')
            conn.executescript((root/'sql/dev_schema.sql').read_text(encoding='utf-8'))
            schema = (root/'sql/dev_finance_schema.sql').read_text(encoding='utf-8')
            schema = schema.replace("'weekly','biweekly','monthly','quarterly','yearly'","'monthly','yearly'")
            schema = schema.replace(" tipo TEXT NOT NULL DEFAULT 'expense' CHECK(tipo IN ('income','expense')),\n",'')
            schema = schema.replace(' ingreso_categoria_id INTEGER REFERENCES categorias_evento(id) ON DELETE SET NULL,\n','')
            conn.executescript(schema)
            conn.executescript('''
                INSERT INTO usuario(id,usuario,nombre,email,rol) VALUES(1,'local','Local','local@example.com',1);
                INSERT INTO finance_profiles(usuario_id,saldo_inicial,configurada) VALUES(1,100000,1);
                INSERT INTO finance_subscriptions(id,usuario_id,nombre,importe,frecuencia,primera_fecha) VALUES(8,1,'Cuota antigua',3500,'monthly','2030-01-31');
                INSERT INTO finance_entries(id,usuario_id,tipo,concepto,importe,fecha) VALUES(9,1,'expense','Pago antiguo',3500,'2030-01-31');
                INSERT INTO finance_dues(id,suscripcion_id,fecha,importe,concepto,movimiento_id) VALUES(10,8,'2030-01-31',3500,'Cuota antigua',9);
            ''')
            conn.close()
            dev_database.initialize(directory)
            dev_database.initialize(directory)
            with closing(sqlite3.connect(Path(directory)/'myplanner.sqlite')) as check:
                check.execute('PRAGMA foreign_keys=ON')
                self.assertEqual(check.execute('SELECT id,tipo,importe FROM finance_subscriptions').fetchone(),(8,'expense',3500))
                self.assertEqual(check.execute('SELECT id,suscripcion_id,tipo,movimiento_id FROM finance_dues').fetchone(),(10,8,'expense',9))
                self.assertEqual(check.execute('SELECT saldo_inicial FROM finance_profiles').fetchone()[0],100000)
                check.execute("INSERT INTO finance_subscriptions(usuario_id,nombre,importe,tipo,frecuencia,primera_fecha) VALUES(1,'Nómina',200000,'income','biweekly','2030-02-01')")
                self.assertEqual(check.execute('PRAGMA foreign_key_check').fetchall(),[])


if __name__ == '__main__':
    unittest.main()
