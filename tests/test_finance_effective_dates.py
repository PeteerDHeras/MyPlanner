"""El dinero programado no cambia el saldo ni consume presupuesto antes de su fecha."""
from datetime import date, timedelta
import unittest

import finance_store as store
import finance_periods as periods
import test_finance as support


class FinanceEffectiveDatesTests(unittest.TestCase):
    setUpClass = classmethod(support.FinanceTests.setUpClass.__func__)
    setUp = support.FinanceTests.setUp
    create_account = support.FinanceTests.create_account
    token = support.FinanceTests.token
    post = support.FinanceTests.post
    login = support.FinanceTests.login
    google_http = support.FinanceTests.google_http
    action = support.FinanceTests.action
    subscription = support.FinanceTests.subscription

    def test_past_today_and_future_entries_have_correct_effective_day_and_budget(self):
        today = date.today()
        future = today+timedelta(days=1)
        self.action('start',disponible='1000',ahorros='0')
        category = self.database.execute("SELECT id FROM finance_categories WHERE usuario_id=? AND nombre='Alimentación'",(self.user['id'],)).fetchone()[0]
        for when,amount in [(today-timedelta(days=1),'10'),(today,'20'),(future,'30')]:
            self.action('entry',tipo='expense',concepto='Compra '+str(when),importe=amount,fecha=str(when),categoria_financiera_id=category)
        self.action('entry',tipo='income',concepto='Ingreso futuro',importe='100',fecha=str(future))
        self.action('budget',mes=today.strftime('%Y-%m'),categoria_financiera_id=category,limite='50')
        period = periods.resolve(dict(periodo='personalizado',desde=str(today-timedelta(days=1)),hasta=str(future)))
        current = store.overview(self.user['id'],today.strftime('%Y-%m'),period)
        self.assertEqual((current['balance'],current['income'],current['expense']),(97000,0,3000))
        self.assertEqual((current['scheduled_income'],current['scheduled_expense']),(10000,3000))
        self.assertEqual(current['budgets'][0]['spent'],2000 if today.day==1 else 3000)
        self.assertEqual(sum(bucket['expense'] for bucket in current['trend']),3000)
        later = store.overview(self.user['id'],today.strftime('%Y-%m'),period,as_of=future)
        self.assertEqual((later['balance'],later['income'],later['expense']),(104000,10000,6000))
        self.assertEqual((later['scheduled_income'],later['scheduled_expense']),(0,0))
        expected = 6000 if future.month==today.month else 3000
        if today.day==1:
            expected -= 1000
        self.assertEqual(later['budgets'][0]['spent'],expected)

    def test_future_manual_entries_are_forecast_not_available_and_remain_editable(self):
        tomorrow = date.today()+timedelta(days=1)
        self.action('start',disponible='0',ahorros='0')
        self.action('entry',tipo='income',concepto='Nómina programada',importe='2000',fecha=str(tomorrow))
        self.action('entry',tipo='expense',concepto='Gasto programado',importe='25',fecha=str(tomorrow))
        self.action('goal',nombre='Reserva',objetivo='100')
        goal = self.database.execute('SELECT id FROM finance_goals').fetchone()[0]
        self.action('saving',goal,importe='1',direccion='deposit',status=400)
        dashboard = store.dashboard_summary(self.user['id'])
        self.assertEqual((dashboard['available'],dashboard['upcoming_total'],dashboard['upcoming_income_total']),(0,2500,200000))
        self.assertTrue(all(due['scheduled'] for due in dashboard['upcoming']))
        html = self.client.get('/finanzas',query_string=dict(pestana='movimientos',mes=tomorrow.strftime('%Y-%m'))).get_data(as_text=True)
        self.assertIn('Programado · todavía no afecta al saldo',html)
        self.assertIn('Nómina programada',html)
        other = self.create_account(email='other@example.com')
        self.assertFalse(store.dashboard_summary(other['id'])['configured'])

    def test_future_confirmation_is_not_counted_twice_or_before_effective_date(self):
        today = date.today()
        tomorrow = today+timedelta(days=1)
        self.action('start',disponible='0',ahorros='0')
        self.subscription(tipo='income',nombre='Nómina',importe='100',primera_fecha=str(today),frecuencia='yearly')
        store.ensure_calendar(self.user['id'])
        due = self.database.execute('SELECT id FROM finance_dues').fetchone()[0]
        self.action('pay',due,fecha=str(tomorrow))
        self.action('pay',due,fecha=str(tomorrow))
        forecast = store.dashboard_summary(self.user['id'])
        self.assertEqual((forecast['available'],forecast['upcoming_income_total']),(0,10000))
        self.assertEqual(len(forecast['upcoming']),1)
        self.assertTrue(forecast['upcoming'][0]['scheduled'])
        current = store.overview(self.user['id'],today.strftime('%Y-%m'))
        self.assertTrue(current['dues'][0]['scheduled_movement'])
        future = store.overview(self.user['id'],tomorrow.strftime('%Y-%m'),as_of=tomorrow)
        self.assertEqual(future['available'],10000)
        self.assertEqual(self.database.execute('SELECT COUNT(*) FROM finance_entries').fetchone()[0],0)


if __name__ == '__main__':
    unittest.main()
