"""Calendario financiero aislado, activación PROD explícita y fecha de Madrid."""
from datetime import date, datetime, timedelta, timezone
import os
import unittest
from unittest.mock import patch

import app as application
import finance_store as store
import finance_clock
import test_finance as support


class FinanceCalendarTests(unittest.TestCase):
    setUpClass = classmethod(support.FinanceTests.setUpClass.__func__)
    setUp = support.FinanceTests.setUp
    create_account = support.FinanceTests.create_account
    token = support.FinanceTests.token
    post = support.FinanceTests.post
    login = support.FinanceTests.login
    google_http = support.FinanceTests.google_http
    action = support.FinanceTests.action
    subscription = support.FinanceTests.subscription

    def calendar(self, **changes):
        values = dict(start=date.today().isoformat(),end=(date.today()+timedelta(days=15)).isoformat())
        values.update(changes)
        return self.client.get('/finanzas/calendario',query_string=values)

    def test_calendar_only_contains_own_money_not_agenda_or_other_users(self):
        self.action('entry',tipo='income',concepto='Ingreso propio',importe='100',fecha=str(date.today()))
        self.action('entry',tipo='expense',concepto='Gasto futuro',importe='5',fecha=str(date.today()+timedelta(days=1)))
        self.client.post('/api/eventos',json=dict(nombre='Solo agenda',fecha_evento=str(date.today()),hora_evento='12:00'))
        other = self.create_account(email='other@example.com')
        self.database.execute("INSERT INTO finance_entries(usuario_id,tipo,concepto,importe,fecha) VALUES (?,'income','AJENO',99999,?)",(other['id'],str(date.today())))
        self.database.commit()
        response = self.calendar()
        self.assertEqual(response.status_code,200)
        rows = response.get_json()
        self.assertEqual({r['extendedProps']['concepto'] for r in rows},{'Ingreso propio','Gasto futuro'})
        self.assertEqual({r['extendedProps']['estado'] for r in rows},{'Registrado','Programado'})
        self.assertTrue(all(r['allDay'] and r['backgroundColor']==r['borderColor'] for r in rows))

    def test_unconfirmed_rule_is_visible_without_main_agenda_and_confirmation_not_duplicated(self):
        self.subscription(tipo='income',nombre='Nómina',importe='100',primera_fecha=str(date.today()),fecha_fin=str(date.today()),calendario='')
        rows = self.calendar().get_json()
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]['extendedProps']['source'],'due')
        self.assertEqual(self.database.execute('SELECT COUNT(*) FROM eventos').fetchone()[0],0)
        due = rows[0]['extendedProps']['itemId']
        self.action('pay',due,importe='105')
        rows = self.calendar().get_json()
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]['extendedProps']['source'],'entry')
        self.assertEqual(rows[0]['extendedProps']['importe'],'105,00 €')
        self.action('pay',due)
        self.assertEqual(len(self.calendar().get_json()),1)

    def test_filters_iso_dates_and_invalid_ranges(self):
        for kind in ('income','expense'):
            self.action('entry',tipo=kind,concepto=kind,importe='1',fecha=str(date.today()))
        for kind in ('income','expense'):
            rows = self.calendar(tipo=kind,start=str(date.today())+'T00:00:00+01:00').get_json()
            self.assertEqual([r['extendedProps']['tipo'] for r in rows],[kind])
        for query in ({'tipo':'invalid'},{'start':'bad'},{'end':str(date.today())},{'end':str(date.today()+timedelta(days=733))}):
            self.assertEqual(self.calendar(**query).status_code,400)
        self.client.get('/logout')
        self.assertEqual(self.calendar().status_code,302)

    def test_production_requires_explicit_flag_and_never_uses_dev_mode(self):
        for flags,expected in [({'MYPLANNER_DEV':'0','FLASK_ENV':'production','FINANCE_ENABLED':'0'},404),
                               ({'MYPLANNER_DEV':'0','FLASK_ENV':'development','FINANCE_ENABLED':'1'},404),
                               ({'MYPLANNER_DEV':'1','FLASK_ENV':'production','FINANCE_ENABLED':'1'},404),
                               ({'MYPLANNER_DEV':'0','FLASK_ENV':'production','FINANCE_ENABLED':'1'},200)]:
            with self.subTest(flags=flags),patch.dict(os.environ,flags),patch.dict(application.app.config,{'MYPLANNER_DEV':False}):
                # El adaptador de conexión sigue siendo el SQLite temporal del test.
                response = self.client.get('/finanzas?pestana=calendario')
                self.assertEqual(response.status_code,expected)
                self.assertEqual(self.calendar().status_code,expected)
                if expected==200:
                    html = response.get_data(as_text=True)
                    self.assertNotIn('Prototipo · Solo local',html)
                    self.assertIn('id="finance-calendar"',html)

    def test_view_as_calendar_uses_target_account_and_stays_read_only(self):
        self.action('entry',tipo='income',concepto='Admin privado',importe='100',fecha=str(date.today()))
        target = self.create_account(email='target@example.com')
        store.mutate(target['id'],'entry',dict(tipo='expense',concepto='Gasto consultado',importe='5',fecha=str(date.today())))
        self.database.execute('UPDATE usuario SET rol=3 WHERE id=?',(self.user['id'],))
        self.database.commit()
        self.post(f'/admin/ver-como/{target["id"]}')
        rows = self.calendar().get_json()
        self.assertEqual([r['extendedProps']['concepto'] for r in rows],['Gasto consultado'])
        self.assertEqual(self.client.post('/finanzas/accion/entry',json={}).status_code,403)

    def test_calendar_page_has_independent_mount_and_scripts(self):
        html = self.client.get('/finanzas?pestana=calendario').get_data(as_text=True)
        self.assertIn('id="finance-calendar"',html)
        self.assertIn('finance-calendar.js',html)
        self.assertNotIn('id="calendar"',html)
        self.assertNotIn('id="finance-movements"',html)


class FinanceClockTests(unittest.TestCase):
    def test_madrid_day_does_not_depend_on_utc_host_day(self):
        for utc in (datetime(2026,12,16,23,30,tzinfo=timezone.utc),datetime(2026,7,16,22,30,tzinfo=timezone.utc)):
            with self.subTest(utc=utc),patch('finance_clock.datetime') as clock:
                clock.now.side_effect = lambda zone: utc.astimezone(zone)
                with patch.dict(os.environ,{'APP_TIMEZONE':'Europe/Madrid'}):
                    self.assertEqual(finance_clock.today().day,17)
                with patch.dict(os.environ,{'APP_TIMEZONE':'UTC'}):
                    self.assertEqual(finance_clock.today().day,16)


if __name__ == '__main__':
    unittest.main()
