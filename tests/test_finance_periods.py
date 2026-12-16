"""Pestañas y periodos: límites inclusivos, totales y contexto al guardar."""
from datetime import date
import unittest
from urllib.parse import parse_qs, urlsplit

import finance_periods as periods
import finance_store as store
import test_finance as finance_support


class PeriodBoundsTests(unittest.TestCase):
    def test_calendar_periods_leap_year_quarter_and_rolling_window(self):
        cases = [({'periodo':'mes','mes':'2028-02'},date(2028,2,1),date(2028,3,1)),
                 ({'periodo':'ano','anio':'2028'},date(2028,1,1),date(2029,1,1)),
                 ({'periodo':'trimestre','anio':'2027','trimestre':'4'},date(2027,10,1),date(2028,1,1)),
                 ({'periodo':'ultimos90'},date(2026,10,4),date(2027,1,2))]
        for values,start,end in cases:
            with self.subTest(values=values):
                result = periods.resolve(values,today=date(2027,1,1))
                self.assertEqual((result['start'],result['end']),(start,end))

    def test_custom_range_is_inclusive_and_invalid_or_large_ranges_are_rejected(self):
        result = periods.resolve(dict(periodo='personalizado',desde='2028-02-29',hasta='2028-02-29'))
        self.assertEqual((result['start'],result['end']),(date(2028,2,29),date(2028,3,1)))
        for values in [dict(periodo='personalizado',desde='2028-03-01',hasta='2028-02-29'),
                       dict(periodo='personalizado',desde='2030-01-01',hasta='2032-12-31'),
                       dict(periodo='personalizado',desde='2027-02-29',hasta='2027-03-01'),
                       dict(periodo='personalizado',desde='20300101',hasta='2030-01-02'),
                       dict(periodo='ano',anio='0'),dict(periodo='ano',anio='9999'),
                       dict(periodo='trimestre',trimestre='5'),dict(periodo='mes',mes='2030-13'),
                       dict(periodo='desconocido')]:
            with self.subTest(values=values),self.assertRaises(ValueError):
                periods.resolve(values)


class FinancePeriodsTests(unittest.TestCase):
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
        self.category = self.database.execute("SELECT id FROM finance_categories WHERE usuario_id=? AND nombre='Alimentación'",(self.user['id'],)).fetchone()[0]

    def entry(self, when, amount):
        self.action('entry',tipo='expense',concepto='Gasto '+when,fecha=when,importe=amount,categoria_financiera_id=self.category)

    def test_only_selected_tab_is_rendered_and_links_keep_period(self):
        panels = dict(resumen='finance-analysis',movimientos='finance-movements',
                      suscripciones='finance-subscriptions',presupuestos='finance-budgets',ahorros='finance-goals')
        for tab,panel in panels.items():
            with self.subTest(tab=tab):
                page = self.client.get('/finanzas',query_string=dict(pestana=tab,periodo='ano',anio='2030'))
                self.assertEqual(page.status_code,200)
                html = page.get_data(as_text=True)
                self.assertIn(f'id="{panel}"',html)
                self.assertIn(f'data-finance-tab="{tab}"',html)
                for other in set(panels.values())-{panel}:
                    self.assertNotIn(f'id="{other}"',html)
                self.assertIn('pestana=movimientos&amp;periodo=ano',html)
                self.assertIn('anio=2030',html)

    def test_year_quarter_and_budget_month_use_different_totals(self):
        for when,amount in [('2029-12-31','99'),('2030-01-01','10'),('2030-04-01','20'),('2030-12-31','30'),('2031-01-01','99')]:
            self.entry(when,amount)
        self.action('budget',mes='2030-01',categoria_financiera_id=self.category,limite='15')
        year = store.overview(self.user['id'],'2030-01',periods.resolve(dict(periodo='ano',anio='2030')),as_of=date(2030,12,31))
        self.assertEqual(year['expense'],6000)
        self.assertEqual(len(year['trend']),12)
        self.assertEqual(sum(b['expense'] for b in year['trend']),6000)
        self.assertEqual((year['budgets'][0]['spent'],year['budgets'][0]['status']),(1000,'ok'))
        quarter = store.overview(self.user['id'],'2030-01',periods.resolve(dict(periodo='trimestre',anio='2030',trimestre='2')),as_of=date(2030,12,31))
        self.assertEqual(quarter['expense'],2000)
        self.assertEqual([b['month'] for b in quarter['trend']],['2030-04','2030-05','2030-06'])
        self.assertEqual(year['balance'],quarter['balance'])

    def test_custom_range_clips_month_bars_and_keeps_owner_isolation(self):
        for when,amount in [('2028-02-28','1'),('2028-02-29','2'),('2028-03-01','4'),('2028-03-02','8')]:
            self.entry(when,amount)
        other = self.create_account(email='other@example.com')
        self.database.execute("INSERT INTO finance_entries (usuario_id,tipo,concepto,importe,fecha) VALUES (?,'expense','Ajeno',99999,'2028-02-29')",(other['id'],))
        self.database.commit()
        period = periods.resolve(dict(periodo='personalizado',desde='2028-02-29',hasta='2028-03-01'))
        summary = store.overview(self.user['id'],'2028-02',period,as_of=date(2028,3,1))
        self.assertEqual(summary['expense'],600)
        self.assertEqual([b['expense'] for b in summary['trend']],[200,400])
        self.assertEqual(summary['spending'][0]['total'],600)
        page = self.client.get('/finanzas',query_string=dict(period['query'],pestana='movimientos'))
        html = page.get_data(as_text=True)
        self.assertIn('Gasto 2028-02-29',html)
        self.assertIn('Gasto 2028-03-01',html)
        self.assertNotIn('Gasto 2028-03-02',html)
        self.assertNotIn('Ajeno',html)

    def test_subscription_dues_follow_inclusive_selected_range(self):
        self.subscription(primera_fecha='2028-02-29',frecuencia='monthly')
        period = periods.resolve(dict(periodo='personalizado',desde='2028-02-29',hasta='2028-03-29'))
        summary = store.overview(self.user['id'],'2028-02',period,as_of=date(2028,3,1))
        self.assertEqual([str(due['fecha']) for due in summary['dues']],['2028-02-29','2028-03-29'])
        self.assertEqual(summary['expense'],0)

    def test_save_and_error_keep_tab_period_and_separate_budget_month(self):
        context = dict(pestana='movimientos',periodo='personalizado',desde='2030-08-03',hasta='2030-09-10',
                       _view_mes='2030-08',mes='2030-01')
        for amount in ('12','-1'):
            response = self.post('/finanzas/accion/entry',**context,tipo='expense',concepto='Contexto',importe=amount,fecha='2030-08-05')
            self.assertEqual(response.status_code,302)
            query = parse_qs(urlsplit(response.location).query)
            self.assertEqual({key:query[key][0] for key in ('pestana','periodo','desde','hasta','mes','presupuesto_mes')},
                dict(pestana='movimientos',periodo='personalizado',desde='2030-08-03',hasta='2030-09-10',mes='2030-08',presupuesto_mes='2030-01'))
        self.assertEqual(self.database.execute('SELECT COUNT(*) FROM finance_entries').fetchone()[0],1)

    def test_invalid_query_falls_back_with_message_without_large_generation(self):
        page = self.client.get('/finanzas?periodo=personalizado&desde=2030-01-01&hasta=2040-01-01&pestana=desconocida')
        self.assertEqual(page.status_code,200)
        html = page.get_data(as_text=True)
        self.assertIn('hasta dos años',html)
        self.assertIn('data-finance-tab="resumen"',html)
        self.assertIn('id="finance-analysis"',html)


if __name__ == '__main__':
    unittest.main()
