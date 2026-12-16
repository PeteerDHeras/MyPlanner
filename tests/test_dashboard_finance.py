"""Resumen financiero del panel: cifras, vencimientos, propietario y solo dev."""
import os
from datetime import date, timedelta
import unittest
from unittest.mock import patch

import finance_store as store
import test_finance as finance_support


class DashboardFinanceTests(unittest.TestCase):
    setUpClass = classmethod(finance_support.FinanceTests.setUpClass.__func__)
    setUp = finance_support.FinanceTests.setUp
    create_account = finance_support.FinanceTests.create_account
    token = finance_support.FinanceTests.token
    post = finance_support.FinanceTests.post
    login = finance_support.FinanceTests.login
    google_http = finance_support.FinanceTests.google_http
    action = finance_support.FinanceTests.action
    subscription = finance_support.FinanceTests.subscription

    def test_empty_account_has_setup_link_and_summary_precedes_calendar(self):
        page = self.client.get('/dashboard')
        self.assertEqual(page.status_code,200)
        html = page.get_data(as_text=True)
        self.assertIn('Configurar mi punto de partida',html)
        self.assertIn('/finanzas#finance-start',html)
        self.assertLess(html.index('dashboard-finance-title'),html.index('id="calendar"'))
        self.assertIn('Resumen semanal',html)
        self.assertEqual(self.database.execute('SELECT COUNT(*) FROM finance_profiles').fetchone()[0],0)
        self.action('start',disponible='0',ahorros='0')
        html = self.client.get('/dashboard').get_data(as_text=True)
        self.assertNotIn('Configurar mi punto de partida',html)
        self.assertIn('No tienes pagos pendientes en los próximos 30 días.',html)

    def test_summary_separates_savings_pending_and_overdue_and_uses_30_day_window(self):
        self.action('start',disponible='1200',ahorros='500')
        self.action('entry',tipo='expense',concepto='Gasto registrado',importe='100',fecha=date.today().isoformat())
        today = date.today()
        for offset in (-32,-31,0,1,7,30,31):
            due_date = (today+timedelta(days=offset)).isoformat()
            self.subscription(nombre=f'Pago {offset}',importe='10',primera_fecha=due_date,fecha_fin=due_date)
        paid_date = (today+timedelta(days=2)).isoformat()
        paid = self.subscription(nombre='Ya pagado',importe='5',primera_fecha=paid_date,fecha_fin=paid_date)
        store.ensure_calendar(self.user['id'])
        due_id = self.database.execute('SELECT id FROM finance_dues WHERE suscripcion_id=?',(paid,)).fetchone()[0]
        self.action('pay',due_id)
        summary = store.dashboard_summary(self.user['id'])
        self.assertEqual((summary['balance'],summary['reserved'],summary['available']),(159500,50000,109500))
        self.assertEqual((summary['upcoming_count'],summary['upcoming_total']),(4,4000))
        self.assertEqual((summary['overdue_count'],summary['overdue_total']),(1,1000))
        self.assertEqual([due['days'] for due in summary['upcoming']],[0,1,7])
        html = self.client.get('/dashboard').get_data(as_text=True)
        self.assertIn('1.095,00 €',html)
        self.assertIn('Ver los 4 pagos pendientes',html)
        self.assertIn('1 pago vencido',html)
        self.assertNotIn('Ya pagado',html)
        # Repetir la consulta no crea vencimientos duplicados.
        count = self.database.execute('SELECT COUNT(*) FROM finance_dues').fetchone()[0]
        store.dashboard_summary(self.user['id'])
        self.assertEqual(self.database.execute('SELECT COUNT(*) FROM finance_dues').fetchone()[0],count)

    def test_summary_is_absent_and_never_queried_outside_local_dev(self):
        for flags in ({'MYPLANNER_DEV':'0','FLASK_ENV':'development'},
                      {'MYPLANNER_DEV':'1','FLASK_ENV':'production'}):
            with self.subTest(flags=flags),patch.dict(os.environ,flags):
                with patch.object(store,'ensure_calendar') as ensure:
                    self.assertIsNone(store.dashboard_summary(self.user['id']))
                    ensure.assert_not_called()
                with patch.object(store,'dashboard_summary') as summary:
                    page = self.client.get('/dashboard')
                    self.assertEqual(page.status_code,200)
                    self.assertNotIn('dashboard-finance-title',page.get_data(as_text=True))
                    summary.assert_not_called()

    def test_view_as_summary_uses_target_money_and_keeps_writes_blocked(self):
        self.action('start',disponible='9999',ahorros='0')
        self.database.execute('UPDATE usuario SET rol=3 WHERE id=?',(self.user['id'],))
        self.database.commit()
        target = self.create_account(email='target@example.com',nombre='Cuenta consultada')
        store.mutate(target['id'],'start',dict(disponible='250',ahorros='50'))
        due_date = (date.today()+timedelta(days=1)).isoformat()
        store.mutate(target['id'],'subscription',dict(nombre='Pago del usuario',importe='20',
                     frecuencia='monthly',primera_fecha=due_date,fecha_fin=due_date,activa='1'))
        self.assertEqual(self.post(f'/admin/ver-como/{target["id"]}').status_code,302)
        html = self.client.get('/dashboard').get_data(as_text=True)
        self.assertIn('250,00 €',html)
        self.assertIn('50,00 €',html)
        self.assertIn('Pago del usuario',html)
        self.assertNotIn('9.999,00 €',html)
        self.assertEqual(self.client.post('/finanzas/accion/start',json={}).status_code,403)


if __name__ == '__main__':
    unittest.main()
