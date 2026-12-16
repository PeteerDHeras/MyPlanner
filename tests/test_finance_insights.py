"""Presupuestos, categorías y comienzo de Finanzas, con datos aislados de usuario."""
import os
import re
import sqlite3
import subprocess
import tempfile
from datetime import date, timedelta
from pathlib import Path
import unittest
from unittest.mock import patch

import app as application
import db
import dev_database
import finance_store as store
import finance_insights as insights
import test_finance as finance_support


class FinanceInsightsTests(unittest.TestCase):
    setUpClass = classmethod(finance_support.FinanceTests.setUpClass.__func__)
    create_account = finance_support.FinanceTests.create_account
    token = finance_support.FinanceTests.token
    post = finance_support.FinanceTests.post
    login = finance_support.FinanceTests.login
    google_http = finance_support.FinanceTests.google_http
    action = finance_support.FinanceTests.action
    subscription = finance_support.FinanceTests.subscription

    def setUp(self):
        finance_support.FinanceTests.setUp(self)
        store.profile(self.user['id'])

    def category(self, name='Alimentación', kind='expense'):
        return self.database.execute('SELECT id FROM finance_categories WHERE usuario_id=? AND nombre=? AND tipo=?', (self.user['id'],name,kind)).fetchone()[0]

    def entry(self, amount, category=None, kind='expense', when='2020-01-03'):
        self.action('entry',tipo=kind,concepto='Movimiento de prueba',importe=amount,fecha=when,categoria_financiera_id=category or '')
        return self.database.execute('SELECT MAX(id) FROM finance_entries WHERE usuario_id=?',(self.user['id'],)).fetchone()[0]

    def test_start_with_available_and_existing_savings_without_double_counting(self):
        self.action('start',disponible='1000',ahorros='500',nombre_ahorro='Colchón inicial',objetivo_ahorro='2000')
        summary = store.overview(self.user['id'],'2020-01')
        self.assertEqual((summary['balance'],summary['reserved'],summary['available']), (150000,50000,100000))
        self.assertEqual((summary['income'],summary['expense']), (0,0))
        self.assertEqual(summary['goals'][0]['nombre'],'Colchón inicial')
        self.assertEqual(summary['goals'][0]['objetivo'],200000)
        self.assertTrue(summary['settings']['configurada'])
        self.action('start',disponible='1000',ahorros='500',status=400)
        self.assertEqual(self.database.execute('SELECT COUNT(*) FROM finance_savings').fetchone()[0],1)

    def test_start_rejects_invalid_savings_and_can_begin_at_zero(self):
        for saved, target in [('-1',''),('100','50'),('1.001','')]:
            self.action('start',disponible='100',ahorros=saved,objetivo_ahorro=target,status=400)
        self.assertFalse(store.profile(self.user['id'])['configurada'])
        self.assertEqual(self.database.execute('SELECT COUNT(*) FROM finance_goals').fetchone()[0],0)
        self.action('start',disponible='0',ahorros='0')
        self.assertEqual(store.overview(self.user['id'],'2020-01')['balance'],0)
        self.assertTrue(store.profile(self.user['id'])['configurada'])

    def test_category_manager_create_edit_archive_restore_and_duplicate_names(self):
        self.action('category',tipo='expense',nombre='Café',color='#aa11cc')
        category = self.category('Café')
        self.action('category',tipo='expense',nombre='cAFÉ',color='#000000',status=400)
        self.action('category',tipo='income',nombre='Café',color='#16a34a')
        item = self.entry('10',category)
        self.action('category',category,tipo='expense',nombre='Cafetería',color='#e11d48')
        self.action('category',category,tipo='income',nombre='Cafetería',color='#e11d48',status=400)
        self.action('archive_category',category)
        self.action('entry',tipo='expense',concepto='Nuevo gasto',importe='5',fecha='2020-01-04',categoria_financiera_id=category,status=400)
        self.action('entry',item,tipo='expense',concepto='Gasto editado',importe='11',fecha='2020-01-03',categoria_financiera_id=category)
        entry = store.overview(self.user['id'],'2020-01')['entries'][0]
        self.assertEqual((entry['categoria_nombre'],entry['categoria_color']),('Cafetería','#e11d48'))
        self.action('restore_category',category)
        self.entry('5',category)
        response = self.client.get('/finanzas/categorias')
        self.assertEqual(response.status_code,200)
        self.assertEqual(next(c for c in response.get_json()['categories'] if c['id']==category)['archivada'],0)
        fragment = self.client.get('/finanzas/categorias?fragment=1').get_data(as_text=True)
        self.assertIn('Cafetería',fragment)
        self.assertNotIn('<html',fragment)

    def test_legacy_labels_migrate_once_without_resurrecting_renamed_categories(self):
        self.database.execute("INSERT INTO finance_entries (usuario_id,tipo,concepto,importe,fecha,categoria) VALUES (?,'expense','Gasto antiguo',1234,'2020-01-01','Mascotas')",(self.user['id'],))
        self.database.execute('UPDATE finance_profiles SET categorias_migradas=0 WHERE usuario_id=?',(self.user['id'],))
        self.database.commit()
        store.profile(self.user['id'])
        category = self.category('Mascotas')
        self.assertEqual(store.overview(self.user['id'],'2020-01')['entries'][0]['categoria_financiera_id'],category)
        self.action('category',category,tipo='expense',nombre='Veterinario',color='#0ea5e9')
        count = self.database.execute('SELECT COUNT(*) FROM finance_categories').fetchone()[0]
        store.profile(self.user['id'])
        self.assertEqual(self.database.execute('SELECT COUNT(*) FROM finance_categories').fetchone()[0],count)
        self.assertEqual(self.database.execute("SELECT COUNT(*) FROM finance_categories WHERE nombre='Mascotas'").fetchone()[0],0)
        self.assertEqual(store.overview(self.user['id'],'2020-01')['balance'],-1234)

    def test_explicit_uncategorized_subscription_is_not_reclassified_later(self):
        subscription = self.subscription(categoria_financiera_id='')
        store.profile(self.user['id'])
        self.assertIsNone(self.database.execute('SELECT categoria_financiera_id FROM finance_subscriptions WHERE id=?',(subscription,)).fetchone()[0])

    def test_categories_enforce_owner_and_income_expense_type(self):
        expense = self.category()
        income = self.category('Nómina','income')
        self.action('entry',tipo='expense',concepto='Tipo incorrecto',importe='5',fecha='2020-01-01',categoria_financiera_id=income,status=400)
        self.action('subscription',nombre='Tipo incorrecto',importe='5',frecuencia='monthly',primera_fecha='2020-01-01',categoria_financiera_id=income,activa='1',status=400)
        self.action('budget',mes='2020-01',categoria_financiera_id=income,limite='100',status=400)
        self.create_account(email='other@example.com')
        self.client.get('/logout')
        self.login(email='other@example.com')
        self.action('archive_category',expense,status=400)
        self.action('entry',tipo='expense',concepto='Ajeno',importe='5',fecha='2020-01-01',categoria_financiera_id=expense,status=400)
        self.action('budget',mes='2020-01',categoria_financiera_id=expense,limite='100',status=400)
        self.assertNotIn(expense,[c['id'] for c in self.client.get('/finanzas/categorias').get_json()['categories']])

    def test_budget_thresholds_are_exact_in_cents(self):
        category = self.category()
        self.action('budget',mes='2020-01',categoria_financiera_id=category,limite='100')
        item = self.entry('79.99',category)
        for amount, status, over in [('79.99','ok',0),('80','near',0),('100','reached',0),('100.01','over',1)]:
            self.action('entry',item,tipo='expense',concepto='Gasto',importe=amount,fecha='2020-01-03',categoria_financiera_id=category)
            summary = store.overview(self.user['id'],'2020-01')
            budget = summary['budgets'][0]
            self.assertEqual((budget['status'],budget['over']),(status,over))
            self.assertEqual(bool(summary['budget_alerts']),status!='ok')
            self.assertLessEqual(budget['bar'],100)
        html = self.client.get('/finanzas?mes=2020-01').get_data(as_text=True)
        self.assertIn('presupuesto superado en 0,01 €',html)

    def test_budgets_are_monthly_upserted_and_keep_archived_history(self):
        category = self.category()
        self.action('budget',mes='2020-01',categoria_financiera_id=category,limite='100')
        self.action('budget',mes='2020-01',categoria_financiera_id=category,limite='120')
        self.action('budget',mes='2020-02',categoria_financiera_id=category,limite='200')
        self.assertEqual(self.database.execute('SELECT COUNT(*) FROM finance_budgets').fetchone()[0],2)
        item = self.entry('30',category)
        budget = store.overview(self.user['id'],'2020-01')['budgets'][0]
        self.assertEqual((budget['spent'],budget['limite']),(3000,12000))
        self.assertEqual(store.overview(self.user['id'],'2020-02')['budgets'][0]['spent'],0)
        self.action('archive_category',category)
        self.action('budget',budget['id'],mes='2020-01',categoria_financiera_id=category,limite='130')
        self.assertEqual(store.overview(self.user['id'],'2020-01')['budgets'][0]['limite'],13000)
        self.action('budget',budget['id'],mes='2020-02',categoria_financiera_id=category,limite='130',status=400)
        self.action('delete_budget',budget['id'])
        self.assertEqual(store.overview(self.user['id'],'2020-01')['budgets'],[])
        self.assertEqual(self.database.execute('SELECT importe FROM finance_entries WHERE id=?',(item,)).fetchone()[0],3000)

    def test_budget_excludes_income_savings_and_pending_bills_until_payment(self):
        self.action('settings',saldo_inicial='1000',color='#e11d48')
        category = self.category('Suscripciones')
        month = date.today().strftime('%Y-%m')
        self.action('budget',mes=month,categoria_financiera_id=category,limite='10')
        self.subscription(primera_fecha=date.today().isoformat())
        store.ensure_calendar(self.user['id'])
        self.action('goal',nombre='Reserva',objetivo='200')
        goal = self.database.execute('SELECT id FROM finance_goals').fetchone()[0]
        self.action('saving',goal,importe='100',direccion='deposit')
        self.entry('100',self.category('Nómina','income'),kind='income',when=date.today().isoformat())
        self.assertEqual(store.overview(self.user['id'],month)['budgets'][0]['spent'],0)
        due = self.database.execute('SELECT id FROM finance_dues WHERE fecha=?',(date.today().isoformat(),)).fetchone()[0]
        self.action('pay',due)
        budget = store.overview(self.user['id'],month)['budgets'][0]
        self.assertEqual((budget['spent'],budget['over']),(1299,299))

    def test_trend_crosses_years_keeps_zero_months_and_owner_isolation(self):
        self.entry('80',self.category(),when='2020-12-10')
        self.entry('20',self.category(),when='2021-01-03')
        self.entry('100',self.category('Nómina','income'),kind='income',when='2021-01-01')
        other = self.create_account(email='other@example.com')
        self.database.execute("INSERT INTO finance_entries (usuario_id,tipo,concepto,importe,fecha) VALUES (?,'income','Ajeno',999999,'2021-01-01')",(other['id'],))
        self.database.commit()
        summary = store.overview(self.user['id'],'2021-01')
        self.assertEqual([b['month'] for b in summary['trend']],['2020-08','2020-09','2020-10','2020-11','2020-12','2021-01'])
        self.assertEqual((summary['trend'][0]['income'],summary['trend'][0]['expense']),(0,0))
        self.assertEqual((summary['trend'][-1]['income'],summary['trend'][-1]['expense'],summary['trend'][-1]['balance']),(10000,2000,8000))
        self.assertEqual(summary['spending'][0]['total'],2000)
        self.assertEqual(summary['spending'][0]['percentage'],100)

    def test_upcoming_payments_respect_windows_and_paid_status(self):
        today = date.today()
        for offset in (-32,-31,0,1,60,61):
            self.subscription(nombre=f'Cuota {offset}',frecuencia='yearly',primera_fecha=(today+timedelta(days=offset)).isoformat())
        store.ensure_calendar(self.user['id'],today-timedelta(days=40),today+timedelta(days=100))
        summary = store.overview(self.user['id'],today.strftime('%Y-%m'))
        self.assertEqual([d['days'] for d in summary['upcoming']],[-31,0,1,60])
        self.assertEqual((summary['upcoming_total'],summary['overdue_total']),(3897,1299))
        self.assertEqual(next(d['when'] for d in summary['upcoming'] if d['days']==0),'Hoy')
        due = next(d for d in summary['upcoming'] if d['days']==1)
        self.action('pay',due['id'])
        self.assertEqual([d['days'] for d in store.overview(self.user['id'],today.strftime('%Y-%m'))['upcoming']],[-31,0,60])

    def test_next_subscription_due_skips_prepaid_occurrence(self):
        subscription = self.subscription(frecuencia='yearly',primera_fecha=date.today().isoformat())
        summary = store.overview(self.user['id'],date.today().strftime('%Y-%m'))
        self.assertEqual(summary['subscriptions'][0]['next_due'],date.today())
        due = next(d for d in summary['upcoming'] if d['suscripcion_id']==subscription)
        self.action('pay',due['id'])
        summary = store.overview(self.user['id'],date.today().strftime('%Y-%m'))
        self.assertGreater(summary['subscriptions'][0]['next_due'],date.today())
        self.action('stop_subscription',subscription)
        self.assertIsNone(store.overview(self.user['id'],date.today().strftime('%Y-%m'))['subscriptions'][0]['next_due'])

    def test_production_endpoints_keep_csrf_and_read_only_preview(self):
        self.assertEqual(self.client.post('/finanzas/accion/category',data={}).status_code,400)
        with patch.dict(os.environ,{'FLASK_ENV':'production','MYPLANNER_DEV':'0'}):
            self.assertEqual(self.client.get('/finanzas/categorias').status_code,200)
            self.assertEqual(self.client.post('/finanzas/accion/category',data={}).status_code,400)
        target = self.create_account(email='other@example.com')
        self.database.execute('UPDATE usuario SET rol=3 WHERE id=?',(self.user['id'],))
        self.database.commit()
        self.post(f'/admin/ver-como/{target["id"]}')
        for action in ('category','budget','start'):
            self.assertEqual(self.client.post('/finanzas/accion/'+action,json={}).status_code,403)

    def test_finance_page_and_chart_scripts_render_with_data(self):
        category = self.category()
        self.entry('120',category)
        self.action('budget',mes='2020-01',categoria_financiera_id=category,limite='100')
        result = self.client.get('/finanzas?mes=2020-01')
        self.assertEqual(result.status_code,200)
        html = result.get_data(as_text=True)
        for text in ('Evolución mensual','Gastos por categoría','Presupuestos','Próximos pagos','Alimentación','120,00 €'):
            self.assertIn(text,html)
        for script in re.findall(r'<script(?:\s[^>]*)?>([\s\S]*?)</script>',html):
            check = subprocess.run(['node','--check'],input=script,text=True,capture_output=True)
            self.assertEqual(check.returncode,0,check.stderr)


class FinanceSchemaMigrationTests(unittest.TestCase):
    def test_local_upgrade_preserves_old_balances_and_free_labels(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/'myplanner.sqlite'
            conn = sqlite3.connect(path)
            conn.executescript((Path(__file__).resolve().parents[1]/'sql/dev_schema.sql').read_text(encoding='utf-8'))
            conn.executescript('''
                INSERT INTO usuario(id,usuario,nombre,email,rol) VALUES(1,'local','Local','local@example.com',1);
                CREATE TABLE finance_profiles(usuario_id INTEGER PRIMARY KEY,saldo_inicial INTEGER DEFAULT 0,gasto_categoria_id INTEGER);
                CREATE TABLE finance_entries(id INTEGER PRIMARY KEY,usuario_id INTEGER,tipo TEXT,concepto TEXT,importe INTEGER,fecha DATE,categoria TEXT DEFAULT '',notas TEXT DEFAULT '');
                CREATE TABLE finance_subscriptions(id INTEGER PRIMARY KEY,usuario_id INTEGER,nombre TEXT,importe INTEGER,frecuencia TEXT,primera_fecha DATE,fecha_fin DATE,calendario INTEGER DEFAULT 1,activa INTEGER DEFAULT 1);
                CREATE TABLE finance_dues(id INTEGER PRIMARY KEY,suscripcion_id INTEGER,fecha DATE,importe INTEGER,concepto TEXT,evento_id INTEGER,movimiento_id INTEGER);
                INSERT INTO finance_profiles(usuario_id,saldo_inicial) VALUES(1,100000);
                INSERT INTO finance_entries(usuario_id,tipo,concepto,importe,fecha,categoria) VALUES(1,'expense','Histórico',2500,'2020-01-01','Salud');
            ''')
            conn.close()
            dev_database.initialize(directory)
            dev_database.initialize(directory)
            with patch.dict(os.environ,{'MYPLANNER_DEV':'1','FLASK_ENV':'development','DEV_DATA_DIR':directory}):
                settings = store.profile(1)
                summary = store.overview(1,'2020-01')
                self.assertEqual(settings['saldo_inicial'],100000)
                self.assertTrue(settings['configurada'])
                self.assertEqual(summary['balance'],97500)
                self.assertEqual(len(summary['entries']),1)
                self.assertEqual(summary['entries'][0]['categoria_nombre'],'Salud')
                self.assertEqual(summary['entries'][0]['importe'],2500)


if __name__ == '__main__':
    unittest.main()
