"""Evolución mensual con recurrentes previstos, sin duplicar registros ni saldo."""
from datetime import date
import unittest
from unittest.mock import patch

import finance_insights as insights
import finance_store as store
import test_finance as support


class FinanceTrendTests(unittest.TestCase):
    setUpClass = classmethod(support.FinanceTests.setUpClass.__func__)
    setUp = support.FinanceTests.setUp
    create_account = support.FinanceTests.create_account
    token = support.FinanceTests.token
    post = support.FinanceTests.post
    login = support.FinanceTests.login
    google_http = support.FinanceTests.google_http
    action = support.FinanceTests.action
    subscription = support.FinanceTests.subscription

    def trend(self, start='2030-01-01', end='2030-03-01', as_of='2030-01-31', selected=True):
        cursor = support.auth_support.SQLiteCursor(self.database,dictionary=True)
        return insights.monthly_trend(cursor,self.user['id'],date.fromisoformat(start),
                                      date.fromisoformat(end),selected,date.fromisoformat(as_of))

    def rule(self, **changes):
        values = dict(tipo='income',nombre='Nómina',importe='2000',primera_fecha='2030-01-31',
                      frecuencia='monthly',calendario='',activa='1')
        values.update(changes)
        return self.subscription(**values)

    def due(self, rule):
        return self.database.execute('SELECT id FROM finance_dues WHERE suscripcion_id=? ORDER BY fecha',(rule,)).fetchone()[0]

    def test_six_months_include_own_rules_without_creating_dues_or_agenda_events(self):
        self.rule(primera_fecha='2029-10-31')
        self.rule(tipo='expense',nombre='Suscripción',importe='12.99',primera_fecha='2029-10-31')
        other = self.create_account(email='other@example.com')
        store.mutate(other['id'],'subscription',dict(tipo='income',nombre='Nómina ajena',importe='9999',
                     primera_fecha='2029-08-01',frecuencia='monthly',activa='1'))
        before = self.database.total_changes
        result = self.trend(end='2030-02-01',selected=False)
        self.assertTrue(result['has_trend'])
        self.assertTrue(result['has_forecast'])
        self.assertEqual([r['month'] for r in result['trend']],['2029-08','2029-09','2029-10','2029-11','2029-12','2030-01'])
        self.assertEqual([r['projected_income'] for r in result['trend']],[0,0,200000,200000,200000,200000])
        self.assertEqual([r['forecast_expense'] for r in result['trend']],[0,0,1299,1299,1299,1299])
        self.assertEqual(result['trend'][-1]['projected_balance'],198701)
        self.assertEqual(self.database.total_changes,before)
        for table in ('finance_entries','finance_dues','eventos'):
            self.assertEqual(self.database.execute(f'SELECT COUNT(*) FROM {table}').fetchone()[0],0)

    def test_confirmed_real_amount_and_date_replace_forecast_even_when_scheduled(self):
        income = self.rule(fecha_fin='2030-01-31')
        expense = self.rule(tipo='expense',nombre='Cuota',importe='20',fecha_fin='2030-01-31')
        store.ensure_calendar(self.user['id'],'2030-01-01','2030-02-01')
        self.action('pay',self.due(income),importe='2100',fecha='2030-02-01')
        self.action('pay',self.due(expense),importe='15',fecha='2030-01-31')
        self.action('entry',tipo='expense',concepto='Gasto programado',importe='5',fecha='2030-02-01')
        jan,feb = self.trend()['trend']
        self.assertEqual((jan['projected_income'],jan['expense'],jan['forecast_expense']),(0,1500,0))
        self.assertEqual((feb['income'],feb['forecast_income'],feb['forecast_expense']),(0,210000,500))
        self.assertEqual(feb['projected_balance'],209500)
        jan,later = self.trend(as_of='2030-02-01')['trend']
        self.assertEqual((later['income'],later['expense'],later['forecast_income'],later['forecast_expense']),(210000,500,0,0))
        entry = self.database.execute('SELECT movimiento_id FROM finance_dues WHERE suscripcion_id=?',(income,)).fetchone()[0]
        self.action('delete_entry',entry)
        reopened = self.trend()['trend']
        self.assertEqual((reopened[0]['forecast_income'],reopened[1]['projected_income']),(200000,0))

    def test_pause_keeps_past_pending_without_projecting_future_months(self):
        rule = self.rule(importe='80',primera_fecha='2030-01-10')
        store.ensure_calendar(self.user['id'],'2030-01-01','2030-03-01')
        with patch('finance_store.today',return_value=date(2030,1,15)):
            self.action('stop_subscription',rule)
        jan,feb = self.trend(as_of='2030-01-15')['trend']
        self.assertEqual((jan['forecast_income'],feb['forecast_income']),(8000,0))
        self.assertEqual(jan['income'],0)

    def test_custom_range_clips_all_frequencies_and_honors_end_dates_and_leap_day(self):
        for frequency,first,amount in [('weekly','2028-02-25','10'),('biweekly','2028-02-29','20'),
                                       ('quarterly','2028-02-29','40'),('yearly','2024-02-29','50')]:
            self.rule(tipo='expense',nombre=frequency,frecuencia=frequency,primera_fecha=first,
                      importe=amount,fecha_fin='2028-03-07')
        self.rule(importe='30',primera_fecha='2028-01-31',fecha_fin='2028-02-29')
        result = self.trend(start='2028-02-29',end='2028-03-08',as_of='2028-03-01')['trend']
        self.assertEqual([r['forecast_expense'] for r in result],[11000,1000])
        self.assertEqual([r['forecast_income'] for r in result],[3000,0])

    def test_edit_preserves_pending_history_and_projects_new_rule_amount(self):
        rule = self.rule(primera_fecha='2030-01-15')
        store.ensure_calendar(self.user['id'],'2030-01-01','2030-03-01')
        with patch('finance_store.today',return_value=date(2030,1,31)):
            self.action('subscription',rule,tipo='income',nombre='Nómina actualizada',importe='2200',
                        primera_fecha='2030-02-15',frecuencia='monthly',activa='1')
        before = self.database.total_changes
        jan,feb = self.trend()['trend']
        self.assertEqual((jan['forecast_income'],feb['forecast_income']),(200000,220000))
        self.assertEqual(self.database.total_changes,before)

    def test_summary_renders_forecast_only_chart_and_keeps_effective_totals_unchanged(self):
        self.action('start',disponible='100',ahorros='0')
        self.rule()
        self.rule(tipo='expense',nombre='Suscripción',importe='12.99')
        summary = store.overview(self.user['id'],'2030-01',as_of=date(2030,1,31))
        self.assertEqual((summary['available'],summary['income'],summary['expense']),(10000,0,0))
        self.assertEqual(summary['spending'],[])
        self.assertEqual(summary['trend'][-1]['forecast_income'],200000)
        html = self.client.get('/finanzas?mes=2030-01').get_data(as_text=True)
        self.assertIn('Rayado: previsto / pendiente',html)
        self.assertIn('finance-trend-forecast',html)
        self.assertIn('data-trend-summary=',html)
        self.assertIn('Previsto / pendiente: ingresos 2.000,00 €, gastos 12,99 €',html)
        self.assertIn('Balance estimado 1.987,01 €',html)
        self.assertNotIn('El gráfico aparecerá al añadir',html)
        self.assertEqual(store.overview(self.user['id'],'2030-01')['available'],10000)


if __name__ == '__main__':
    unittest.main()
