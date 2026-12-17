"""Finanzas: céntimos exactos, pagos, reservas y aislamiento entre cuentas."""
import os
from datetime import date
import unittest
from unittest.mock import patch

import app as application
import db
import finance_store as store
import feature_store
import test_auth as auth_support


class FinanceTests(unittest.TestCase):
    setUpClass = classmethod(auth_support.AccountTests.setUpClass.__func__)
    create_account = auth_support.AccountTests.create_account
    token = auth_support.AccountTests.token
    post = auth_support.AccountTests.post
    login = auth_support.AccountTests.login
    google_http = auth_support.AccountTests.google_http

    def setUp(self):
        auth_support.AccountTests.setUp(self)
        self.dev = patch.dict(os.environ, {'MYPLANNER_DEV':'1', 'FLASK_ENV':'development'})
        self.dev.start()
        self.addCleanup(self.dev.stop)
        db._cache.clear()
        db._cache_timestamps.clear()
        self.user = self.create_account()
        self.login()

    def action(self, action, item_id=None, status=200, **data):
        token = self.token()
        path = '/finanzas/accion/' + action + (f'/{item_id}' if item_id else '')
        result = self.client.post(path, data=dict(csrf_token=token, **data), headers={'Accept':'application/json'})
        self.assertEqual(result.status_code, status, result.get_data(as_text=True))
        return result

    def subscription(self, **changes):
        values = dict(nombre='Suscripción de prueba', importe='12.99', frecuencia='monthly', primera_fecha='2030-01-31', activa='1', calendario='1')
        values.update(changes)
        self.action('subscription', **values)
        return self.database.execute('SELECT MAX(id) FROM finance_subscriptions').fetchone()[0]

    def test_feature_is_available_in_production_and_requires_login(self):
        with patch.dict(os.environ, {'FLASK_ENV':'production','MYPLANNER_DEV':'0'}):
            self.assertEqual(self.client.get('/finanzas').status_code, 200)
            self.action('entry',tipo='income',concepto='Ingreso de producción',importe='10',fecha='2020-01-01')
            html = self.client.get('/dashboard').get_data(as_text=True)
            self.assertIn('href="/finanzas"', html)
            self.assertNotIn('Próximamente', html)
            self.assertEqual(store.overview(self.user['id'],'2020-01')['balance'],1000)
            self.client.get('/logout')
            self.assertEqual(self.client.get('/finanzas').status_code,302)
            self.assertEqual(self.client.post('/finanzas/accion/settings').status_code,302)

    def test_money_uses_exact_cents_and_rejects_invalid_values(self):
        self.assertEqual(store.cents('0.29'), 29)
        self.assertEqual(store.cents('10,10'), 1010)
        self.assertEqual(store.cents('-12.30', signed=True), -1230)
        self.assertEqual(store.euro(123456), '1.234,56 €')
        for value in ('NaN','Infinity','1.005','-1','0','invalid','1e99'):
            with self.subTest(value=value), self.assertRaises(ValueError):
                store.cents(value)

    def test_entry_create_edit_delete_and_monthly_balance(self):
        self.action('settings', saldo_inicial='1000', color='#e11d48')
        self.action('entry', tipo='income', concepto='Ingreso de prueba', importe='200', fecha='2020-01-02')
        self.action('entry', tipo='expense', concepto='Gasto de prueba', importe='70.23', fecha='2020-01-03')
        summary = store.overview(self.user['id'], '2020-01')
        self.assertEqual((summary['balance'],summary['income'],summary['expense']), (112977,20000,7023))
        item = self.database.execute("SELECT id FROM finance_entries WHERE tipo='expense'").fetchone()[0]
        self.action('entry', item, tipo='expense', concepto='Gasto corregido', importe='80.20', fecha='2020-01-03')
        self.assertEqual(store.overview(self.user['id'], '2020-01')['balance'],111980)
        self.action('delete_entry', item)
        self.assertEqual(store.overview(self.user['id'], '2020-01')['balance'],120000)

    def test_entries_and_goals_are_owned_by_the_authenticated_user(self):
        self.action('entry', tipo='income', concepto='Privado', importe='100', fecha='2030-01-01')
        item = self.database.execute('SELECT id FROM finance_entries').fetchone()[0]
        self.action('goal', nombre='Objetivo privado', objetivo='500')
        goal = self.database.execute('SELECT id FROM finance_goals').fetchone()[0]
        subscription = self.subscription()
        store.ensure_calendar(self.user['id'], '2030-01-01', '2030-02-01')
        due = self.database.execute('SELECT id FROM finance_dues').fetchone()[0]
        self.create_account(email='other@example.com')
        self.client.get('/logout')
        self.login(email='other@example.com')
        self.action('delete_entry', item, status=400)
        self.action('saving', goal, importe='10', direccion='deposit', status=400)
        self.action('goal', goal, nombre='Intrusión', objetivo='1', status=400)
        self.action('stop_subscription', subscription, status=400)
        self.action('pay', due, status=400)
        summary = store.overview(db.obtener_usuario_por_email('other@example.com')['id'], '2030-01')
        self.assertEqual(summary['entries'], [])
        self.assertEqual(self.database.execute('SELECT COUNT(*) FROM finance_entries').fetchone()[0],1)

    def test_subscription_generates_month_end_calendar_not_expenses(self):
        self.action('settings', saldo_inicial='0', color='#9333ea')
        self.subscription()
        response = self.client.get('/api/eventos?start=2030-01-01&end=2030-04-01')
        self.assertEqual(response.status_code,200)
        events = response.get_json()
        self.assertEqual([e['start'] for e in events], ['2030-01-31','2030-02-28','2030-03-31'])
        self.assertTrue(all(e['backgroundColor']=='#9333ea' and e['allDay'] for e in events))
        self.client.get('/api/eventos?start=2030-01-01&end=2030-04-01')
        self.assertEqual(self.database.execute('SELECT COUNT(*) FROM finance_dues').fetchone()[0],3)
        self.assertEqual(self.database.execute('SELECT COUNT(*) FROM finance_entries').fetchone()[0],0)
        default = next(c for c in feature_store.categories(self.user['id']) if c['es_default'])
        feature_store.save_category(self.user['id'], 'Sin especificar', '#16a34a', default['id'])
        category = store.profile(self.user['id'])['gasto_categoria_id']
        feature_store.delete_category(self.user['id'], category)
        future = self.client.get('/api/eventos?start=2030-04-01&end=2030-05-01').get_json()
        self.assertEqual(future[0]['backgroundColor'], '#16a34a')
        self.assertEqual(store.overview(self.user['id'],'2030-04')['expense_color'], '#16a34a')

    def test_annual_subscription_preserves_leap_day_anchor(self):
        subscription = dict(primera_fecha='2032-02-29', fecha_fin=None, frecuencia='yearly')
        self.assertEqual(list(store.due_dates(subscription,date(2033,1,1),date(2034,1,1))), [date(2033,2,28)])
        self.assertEqual(list(store.due_dates(subscription,date(2036,1,1),date(2037,1,1))), [date(2036,2,29)])

    def test_confirm_payment_is_idempotent_and_pending_reopens_due_without_a_movement(self):
        self.subscription()
        store.ensure_calendar(self.user['id'], '2030-01-01','2030-02-01')
        due = self.database.execute('SELECT id FROM finance_dues').fetchone()[0]
        self.action('pay',due)
        self.action('pay',due)
        self.assertEqual(self.database.execute('SELECT COUNT(*) FROM finance_entries').fetchone()[0],0)
        self.assertEqual(self.database.execute('SELECT estado FROM finance_dues WHERE id=?',(due,)).fetchone()[0],'completed')
        self.assertEqual(store.overview(self.user['id'],'2030-01')['balance'],-1299)
        self.action('set_due_status',due,estado='pending')
        self.assertEqual(store.overview(self.user['id'],'2030-01')['balance'],0)

    def test_pause_subscription_removes_only_future_unpaid_reminders(self):
        subscription = self.subscription()
        store.ensure_calendar(self.user['id'],'2030-01-01','2030-04-01')
        due = self.database.execute('SELECT id FROM finance_dues ORDER BY fecha').fetchone()[0]
        self.action('pay',due)
        self.action('stop_subscription',subscription)
        store.ensure_calendar(self.user['id'],'2030-01-01','2030-04-01')
        self.assertEqual(self.database.execute('SELECT COUNT(*) FROM finance_dues').fetchone()[0],1)
        self.assertEqual(self.database.execute('SELECT COUNT(*) FROM eventos').fetchone()[0],1)
        self.assertEqual(self.database.execute('SELECT COUNT(*) FROM finance_entries').fetchone()[0],0)

    def test_edit_subscription_preserves_paid_history(self):
        subscription = self.subscription()
        store.ensure_calendar(self.user['id'],'2030-01-01','2030-04-01')
        due = self.database.execute('SELECT id FROM finance_dues ORDER BY fecha').fetchone()[0]
        self.action('pay',due)
        self.action('subscription',subscription,nombre='Suscripción modificada',importe='20.00',frecuencia='monthly',primera_fecha='2030-01-31',activa='1',calendario='1')
        store.ensure_calendar(self.user['id'],'2030-01-01','2030-04-01')
        rows = self.database.execute('SELECT importe,estado FROM finance_dues ORDER BY fecha').fetchall()
        self.assertEqual([row[0] for row in rows],[1299,2000,2000])
        self.assertEqual(rows[0][1],'completed')

    def test_savings_reserve_balance_without_counting_as_expense(self):
        self.action('settings',saldo_inicial='1000',color='#e11d48')
        self.action('goal',nombre='Viaje',objetivo='500')
        goal = self.database.execute('SELECT id FROM finance_goals').fetchone()[0]
        self.action('saving',goal,importe='150',direccion='deposit')
        summary = store.overview(self.user['id'],'2030-01')
        self.assertEqual((summary['balance'],summary['reserved'],summary['available'],summary['expense']), (100000,15000,85000,0))
        self.action('saving',goal,importe='20',direccion='withdraw')
        self.action('saving',goal,importe='200',direccion='withdraw',status=400)
        self.action('saving',goal,importe='900',direccion='deposit',status=400)
        self.action('archive_goal',goal,status=400)
        self.action('saving',goal,importe='130',direccion='withdraw')
        self.action('archive_goal',goal)
        self.assertEqual(store.overview(self.user['id'],'2030-01')['goals'],[])

    def test_csrf_and_read_only_preview_protect_financial_mutations(self):
        self.assertEqual(self.client.post('/finanzas/accion/settings',data={}).status_code,400)
        target = self.create_account(email='other@example.com')
        self.database.execute('UPDATE usuario SET rol=3 WHERE id=?',(self.user['id'],))
        self.database.commit()
        self.post(f'/admin/ver-como/{target["id"]}')
        self.assertEqual(self.client.post('/finanzas/accion/entry',json={}).status_code,403)

    def test_subscription_without_calendar_and_finite_end(self):
        self.subscription(calendario='',fecha_fin='2030-02-28')
        store.ensure_calendar(self.user['id'],'2030-01-01','2030-04-01')
        self.assertEqual(self.database.execute('SELECT COUNT(*) FROM finance_dues').fetchone()[0],2)
        self.assertEqual(self.database.execute('SELECT COUNT(*) FROM eventos').fetchone()[0],0)


if __name__ == '__main__':
    unittest.main()
