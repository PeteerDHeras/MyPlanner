"""Estados reversibles: saldo efectivo, previsiones, permisos y migración sin pérdidas."""
from datetime import date, timedelta
from pathlib import Path
import sqlite3
import tempfile
import unittest

import dev_database
import finance_store as store
import finance_calendar
import test_finance as support


class FinanceStatusTests(unittest.TestCase):
    setUpClass = classmethod(support.FinanceTests.setUpClass.__func__)
    setUp = support.FinanceTests.setUp
    create_account = support.FinanceTests.create_account
    token = support.FinanceTests.token
    post = support.FinanceTests.post
    login = support.FinanceTests.login
    google_http = support.FinanceTests.google_http
    action = support.FinanceTests.action
    subscription = support.FinanceTests.subscription

    def entry(self, kind='expense', amount='30', when='2020-01-15', state='pending'):
        self.action('entry',tipo=kind,concepto='Movimiento '+kind,importe=amount,fecha=when,estado=state)
        return self.database.execute('SELECT MAX(id) FROM finance_entries').fetchone()[0]

    def test_manual_income_and_expense_can_be_reversed_without_losing_data(self):
        self.action('start',disponible='1000',ahorros='0')
        income = self.entry('income','2000')
        expense = self.entry()
        before = store.overview(self.user['id'],'2020-01')
        self.assertEqual((before['available'],before['income'],before['expense']),(100000,0,0))
        self.assertEqual(before['spending'],[])
        self.assertEqual((before['trend'][-1]['forecast_income'],before['trend'][-1]['forecast_expense']),(200000,3000))
        for item in (income,expense):
            self.action('set_status',item,estado='completed')
        self.assertEqual(store.overview(self.user['id'],'2020-01')['available'],297000)
        self.action('set_status',expense,estado='pending')
        self.assertEqual(store.overview(self.user['id'],'2020-01')['available'],300000)
        self.action('set_status',income,estado='pending')
        self.assertEqual(store.overview(self.user['id'],'2020-01')['available'],100000)
        self.assertEqual(self.database.execute('SELECT COUNT(*) FROM finance_entries').fetchone()[0],2)
        self.assertEqual(self.database.execute('SELECT importe,fecha FROM finance_entries WHERE id=?',(expense,)).fetchone(),(3000,date(2020,1,15)))

    def test_recurrent_undo_keeps_link_real_amount_date_and_reconfirmation_is_idempotent(self):
        self.subscription(importe='20',primera_fecha='2030-01-15',fecha_fin='2030-01-15',calendario='')
        store.ensure_calendar(self.user['id'],'2030-01-01','2030-02-01')
        due = self.database.execute('SELECT id FROM finance_dues').fetchone()[0]
        self.action('pay',due,importe='25',fecha='2030-01-16')
        item = self.database.execute('SELECT movimiento_id FROM finance_dues').fetchone()[0]
        self.action('set_status',item,estado='pending')
        self.action('set_status',item,estado='pending')
        self.assertEqual(self.database.execute('SELECT movimiento_id FROM finance_dues').fetchone()[0],item)
        self.assertEqual(self.database.execute('SELECT importe,fecha,estado FROM finance_entries').fetchone(),(2500,date(2030,1,16),'pending'))
        pending = store.overview(self.user['id'],'2030-01',as_of=date(2030,1,31))
        self.assertEqual((pending['expense'],pending['trend'][-1]['forecast_expense']),(0,2500))
        self.action('pay',due,fecha='2030-01-16')
        self.action('pay',due,importe='9999',fecha='2030-02-01')
        completed = store.overview(self.user['id'],'2030-01',as_of=date(2030,1,31))
        self.assertEqual((completed['expense'],completed['trend'][-1]['forecast_expense']),(2500,0))
        self.assertEqual(self.database.execute('SELECT COUNT(*) FROM finance_entries').fetchone()[0],1)

    def test_pending_never_becomes_effective_automatically_and_future_completed_waits_for_date(self):
        future = date.today()+timedelta(days=1)
        item = self.entry('income','100',str(future))
        self.assertEqual(store.overview(self.user['id'],future.strftime('%Y-%m'),as_of=future)['available'],0)
        self.action('set_status',item,estado='completed')
        self.assertEqual(store.overview(self.user['id'],future.strftime('%Y-%m'))['available'],0)
        self.assertEqual(store.overview(self.user['id'],future.strftime('%Y-%m'),as_of=future)['available'],10000)
        self.action('set_status',item,estado='pending')
        self.assertEqual(store.overview(self.user['id'],future.strftime('%Y-%m'),as_of=future)['available'],0)

    def test_pending_link_appears_once_in_calendar_forecast_and_unified_movement_list(self):
        today = date.today()
        self.subscription(importe='20',primera_fecha=str(today),fecha_fin=str(today),calendario='')
        store.ensure_calendar(self.user['id'])
        due = self.database.execute('SELECT id FROM finance_dues').fetchone()[0]
        self.action('pay',due,importe='25',fecha=str(today))
        item = self.database.execute('SELECT movimiento_id FROM finance_dues').fetchone()[0]
        self.action('set_status',item,estado='pending')
        rows = finance_calendar.events(self.user['id'],today,today+timedelta(days=2))
        self.assertEqual(len(rows),1)
        self.assertEqual((rows[0]['extendedProps']['estado'],rows[0]['extendedProps']['importe']),('Pendiente','25,00 €'))
        summary = store.dashboard_summary(self.user['id'])
        self.assertEqual((summary['available'],summary['upcoming_count'],summary['upcoming_total']),(0,1,2500))
        data = store.overview(self.user['id'],today.strftime('%Y-%m'))
        self.assertEqual(len(data['movements']),1)

    def test_pending_does_not_consume_budget_and_edit_without_status_preserves_pending(self):
        store.profile(self.user['id'])
        category = self.database.execute("SELECT id FROM finance_categories WHERE usuario_id=? AND nombre='Alimentación'",(self.user['id'],)).fetchone()[0]
        item = self.entry()
        self.action('entry',item,tipo='expense',concepto='Compra pendiente',importe='45',fecha='2020-01-15',categoria_financiera_id=category)
        self.action('budget',mes='2020-01',categoria_financiera_id=category,limite='50')
        pending = store.overview(self.user['id'],'2020-01')
        self.assertEqual(pending['budgets'][0]['spent'],0)
        self.assertEqual(self.database.execute('SELECT estado FROM finance_entries WHERE id=?',(item,)).fetchone()[0],'pending')
        self.action('set_status',item,estado='completed')
        self.assertEqual(store.overview(self.user['id'],'2020-01')['budgets'][0]['spent'],4500)
        self.action('set_status',item,estado='pending')
        self.assertEqual(store.overview(self.user['id'],'2020-01')['budgets'][0]['spent'],0)

    def test_status_validation_owner_csrf_and_authentication(self):
        item = self.entry()
        self.action('set_status',item,estado='invalid',status=400)
        self.assertEqual(self.client.post(f'/finanzas/accion/set_status/{item}',data={'estado':'completed'}).status_code,400)
        self.create_account(email='other@example.com')
        self.client.get('/logout')
        self.login(email='other@example.com')
        self.action('set_status',item,estado='completed',status=400)
        self.assertEqual(self.database.execute('SELECT estado FROM finance_entries WHERE id=?',(item,)).fetchone()[0],'pending')
        self.client.get('/logout')
        self.assertEqual(self.client.post(f'/finanzas/accion/set_status/{item}').status_code,302)

    def test_read_only_admin_preview_cannot_change_status(self):
        self.database.execute('UPDATE usuario SET rol=3 WHERE id=?',(self.user['id'],))
        self.database.commit()
        target = self.create_account(email='target@example.com')
        store.mutate(target['id'],'entry',dict(tipo='expense',concepto='Gasto privado',importe='10',fecha='2020-01-01'))
        item = self.database.execute('SELECT id FROM finance_entries').fetchone()[0]
        self.post(f'/admin/ver-como/{target["id"]}')
        self.assertEqual(self.client.post(f'/finanzas/accion/set_status/{item}',json={'estado':'pending'}).status_code,403)
        self.assertEqual(self.database.execute('SELECT estado FROM finance_entries').fetchone()[0],'completed')

    def test_movement_view_includes_pending_recurrences_and_clear_status_controls(self):
        self.entry('income','100','2030-01-01','completed')
        self.entry('expense','30','2030-01-01','pending')
        self.subscription(primera_fecha='2030-01-15',fecha_fin='2030-01-15',calendario='')
        html = self.client.get('/finanzas?pestana=movimientos&mes=2030-01').get_data(as_text=True)
        for text in ('Recibido','Pendiente','Volver a pendiente','Filtrar por estado','Buscar movimientos','finance-due-','data-entry-status'):
            self.assertIn(text,html)
        self.assertEqual(html.count('data-movement-state='),3)


class FinanceStatusMigrationTests(unittest.TestCase):
    def test_sqlite_upgrade_preserves_legacy_completed_and_new_pending_on_repeated_start(self):
        root = Path(__file__).resolve().parents[1]
        schema = (root/'sql/dev_finance_schema.sql').read_text(encoding='utf-8')
        old = schema.replace(" estado TEXT NOT NULL DEFAULT 'completed' CHECK(estado IN ('pending','completed')),\n",'')
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/'myplanner.sqlite'
            conn = sqlite3.connect(path)
            conn.executescript((root/'sql/dev_schema.sql').read_text(encoding='utf-8')+old)
            conn.execute("INSERT INTO usuario(id,usuario,nombre,email,rol) VALUES(1,'old','Nombre','old@example.com',1)")
            conn.execute("INSERT INTO finance_entries(id,usuario_id,tipo,concepto,importe,fecha) VALUES(7,1,'expense','Gasto antiguo',1234,'2020-01-01')")
            conn.commit()
            conn.close()
            dev_database.initialize(directory)
            conn = sqlite3.connect(path)
            self.assertEqual(conn.execute('SELECT id,importe,estado FROM finance_entries').fetchone(),(7,1234,'completed'))
            conn.execute("UPDATE finance_entries SET estado='pending' WHERE id=7")
            conn.commit()
            conn.close()
            dev_database.initialize(directory)
            conn = sqlite3.connect(path)
            self.assertEqual(conn.execute('SELECT id,importe,estado FROM finance_entries').fetchone(),(7,1234,'pending'))
            conn.close()


if __name__ == '__main__':
    unittest.main()
