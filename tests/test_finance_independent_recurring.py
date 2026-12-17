"""Recurrentes separados del registro manual y migración sin pérdidas ni doble cómputo."""
from datetime import date
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

import db
import dev_database
import finance_store as store
import finance_calendar
import test_finance as support


class IndependentRecurringTests(unittest.TestCase):
    setUpClass = classmethod(support.FinanceTests.setUpClass.__func__)
    setUp = support.FinanceTests.setUp
    create_account = support.FinanceTests.create_account
    token = support.FinanceTests.token
    post = support.FinanceTests.post
    login = support.FinanceTests.login
    google_http = support.FinanceTests.google_http
    action = support.FinanceTests.action
    subscription = support.FinanceTests.subscription

    def due(self, rule):
        store.ensure_calendar(self.user['id'],'2020-01-01','2020-04-01')
        return self.database.execute('SELECT id FROM finance_dues WHERE suscripcion_id=? ORDER BY fecha',(rule,)).fetchone()[0]

    def test_confirm_and_undo_stay_in_recurrentes_and_summary_is_informational(self):
        rule = self.subscription(nombre='Solo recurrente',importe='20',primera_fecha='2020-01-15',fecha_fin='2020-01-15',calendario='')
        due = self.due(rule)
        for state in ('completed','pending','completed'):
            self.action('set_due_status',due,estado=state,fecha='2020-01-16',importe='22')
            self.assertEqual(self.database.execute('SELECT COUNT(*) FROM finance_entries').fetchone()[0],0)
            data = store.overview(self.user['id'],'2020-01')
            self.assertEqual(data['movements'],[])
            self.assertEqual(data['available'],-2200 if state=='completed' else 0)
        manual = self.client.get('/finanzas?pestana=movimientos&mes=2020-01').get_data(as_text=True)
        self.assertNotIn('Solo recurrente',manual)
        history = self.client.get('/finanzas?pestana=suscripciones&mes=2020-01').get_data(as_text=True)
        self.assertIn(f'/finanzas/accion/set_due_status/{due}',history)
        self.assertIn('Volver a pendiente',history)
        summary = self.client.get('/finanzas?mes=2020-01').get_data(as_text=True)
        self.assertNotIn('/finanzas/accion/pay/',summary)
        self.assertNotIn('/finanzas/accion/set_due_status/',summary)

    def test_manual_and_recurring_records_count_once_in_balance_budget_and_graph(self):
        self.action('start',disponible='1000',ahorros='0')
        category = self.database.execute("SELECT id FROM finance_categories WHERE usuario_id=? AND nombre='Alimentación'",(self.user['id'],)).fetchone()[0]
        for amount,state in [('15','completed'),('10','pending')]:
            self.action('entry',tipo='expense',concepto='Manual '+state,importe=amount,fecha='2020-01-15',estado=state,categoria_financiera_id=category)
        expense = self.subscription(nombre='Compra periódica',importe='20',primera_fecha='2020-01-15',fecha_fin='2020-01-15',categoria_financiera_id=category,calendario='')
        income = self.subscription(tipo='income',nombre='Nómina periódica',importe='100',primera_fecha='2020-01-15',fecha_fin='2020-01-15',calendario='')
        for rule in (expense,income):
            self.action('pay',self.due(rule),fecha='2020-01-15')
        self.action('budget',mes='2020-01',categoria_financiera_id=category,limite='40')
        result = store.overview(self.user['id'],'2020-01')
        self.assertEqual((result['available'],result['income'],result['expense']),(106500,10000,3500))
        self.assertEqual(result['budgets'][0]['spent'],3500)
        self.assertEqual(sum(r['total'] for r in result['spending']),3500)
        self.assertEqual((result['trend'][-1]['expense'],result['trend'][-1]['forecast_expense']),(3500,1000))
        self.assertEqual(len(result['entries']),2)
        self.assertEqual((result['manual_income'],result['manual_expense']),(0,1500))
        self.assertEqual(self.database.execute('SELECT COUNT(*) FROM finance_entries').fetchone()[0],2)

    def test_delete_paused_rule_hides_pending_keeps_paid_history_and_removes_pending_notices(self):
        rule = self.subscription(nombre='Recurrencia eliminable',importe='10',primera_fecha='2020-01-15',fecha_fin='2020-03-15')
        due = self.due(rule)
        self.action('pay',due,fecha='2020-01-15')
        self.action('stop_subscription',rule)
        self.action('delete_subscription',rule)
        self.action('delete_subscription',rule)
        store.ensure_calendar(self.user['id'],'2020-01-01','2020-04-01')
        result = store.overview(self.user['id'],'2020-03')
        self.assertEqual(result['subscriptions'],[])
        self.assertEqual(result['available'],-1000)
        self.assertEqual(sum(b['forecast_expense'] for b in result['trend']),0)
        self.assertEqual(sum(b['expense'] for b in result['trend']),1000)
        self.assertEqual(self.database.execute('SELECT COUNT(*) FROM eventos').fetchone()[0],1)
        rows = finance_calendar.events(self.user['id'],date(2020,1,1),date(2020,4,1))
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]['extendedProps']['estado'],'Pagado')
        history = self.client.get('/finanzas?pestana=suscripciones&mes=2020-01').get_data(as_text=True)
        self.assertIn('Recurrencia eliminada · histórico conservado',history)

    def test_delete_unmaterialized_rule_never_regenerates_forecasts_or_movements(self):
        rule = self.subscription(primera_fecha='2030-01-01',fecha_fin='2030-03-01')
        self.action('delete_subscription',rule)
        store.ensure_calendar(self.user['id'],'2030-01-01','2030-04-01')
        result = store.overview(self.user['id'],'2030-03')
        self.assertFalse(result['has_trend'])
        self.assertEqual(result['subscriptions'],[])
        self.assertEqual(result['movements'],[])
        self.assertEqual(self.database.execute('SELECT COUNT(*) FROM finance_dues').fetchone()[0],0)
        self.action('subscription',rule,nombre='No reactivar eliminada',importe='10',frecuencia='monthly',primera_fecha='2030-01-01',activa='1',status=400)

    def test_due_status_and_deletion_require_owner_csrf_and_allow_no_read_only_writes(self):
        rule = self.subscription(primera_fecha='2020-01-15',fecha_fin='2020-01-15',calendario='')
        due = self.due(rule)
        self.assertEqual(self.client.post(f'/finanzas/accion/delete_subscription/{rule}',data={}).status_code,400)
        other = self.create_account(email='other@example.com')
        self.client.get('/logout')
        self.login(email='other@example.com')
        self.action('delete_subscription',rule,status=400)
        self.action('set_due_status',due,estado='completed',status=400)
        self.database.execute('UPDATE usuario SET rol=3 WHERE id=?',(other['id'],))
        self.database.commit()
        self.post(f'/admin/ver-como/{self.user["id"]}')
        for action,item in [('delete_subscription',rule),('set_due_status',due)]:
            self.assertEqual(self.client.post(f'/finanzas/accion/{action}/{item}',json={'estado':'completed'}).status_code,403)
        self.assertEqual(self.database.execute('SELECT eliminada FROM finance_subscriptions').fetchone()[0],0)
        self.assertEqual(self.database.execute('SELECT estado FROM finance_dues').fetchone()[0],'pending')


class IndependentRecurringMigrationTests(unittest.TestCase):
    def test_legacy_payments_are_preserved_hidden_and_counted_once_after_repeated_migration(self):
        root = Path(__file__).resolve().parents[1]
        schema = (root/'sql/dev_finance_schema.sql').read_text(encoding='utf-8')
        old = schema.replace(' eliminada INTEGER NOT NULL DEFAULT 0,\n','')
        old = old.replace(" estado TEXT NOT NULL DEFAULT 'pending' CHECK(estado IN ('pending','completed')),\n",'')
        old = old.replace(' importe_real INTEGER, fecha_real DATE,\n','')
        for state in ('pending','completed'):
            with self.subTest(initial_state=state),tempfile.TemporaryDirectory() as directory:
                path = Path(directory)/'myplanner.sqlite'
                conn = sqlite3.connect(path)
                conn.executescript((root/'sql/dev_schema.sql').read_text(encoding='utf-8')+old)
                conn.execute("INSERT INTO usuario(id,usuario,nombre,email,rol) VALUES(1,'old','Nombre','old@example.com',1)")
                conn.execute('INSERT INTO finance_profiles(usuario_id,saldo_inicial,configurada) VALUES(1,100000,1)')
                conn.execute("INSERT INTO finance_subscriptions(id,usuario_id,nombre,importe,frecuencia,primera_fecha,fecha_fin) VALUES(3,1,'Cuota',3500,'monthly','2020-01-15','2020-01-15')")
                conn.execute("INSERT INTO finance_entries(id,usuario_id,tipo,concepto,importe,fecha) VALUES(1,1,'income','Manual',1250,'2020-01-01')")
                conn.execute("INSERT INTO finance_entries(id,usuario_id,tipo,concepto,importe,fecha,estado,notas) VALUES(2,1,'expense','Pago corregido',3600,'2020-01-16',?,'Nota conservada')",(state,))
                conn.execute("INSERT INTO finance_dues(id,suscripcion_id,fecha,importe,concepto,movimiento_id) VALUES(7,3,'2020-01-15',3500,'Cuota',2)")
                conn.commit(); conn.close()
                dev_database.initialize(directory)
                check = sqlite3.connect(path,detect_types=sqlite3.PARSE_DECLTYPES)
                with patch.object(db,'get_connection',side_effect=lambda:support.auth_support.SQLiteConnection(check)):
                    result = store.overview(1,'2020-01')
                    self.assertEqual(result['available'],97650 if state=='completed' else 101250)
                    self.assertEqual([e['id'] for e in result['entries']],[1])
                    self.assertEqual(check.execute('SELECT importe_real,fecha_real,estado FROM finance_dues').fetchone(),(3600,date(2020,1,16),state))
                    with self.assertRaises(ValueError):
                        store.mutate(1,'set_status',dict(estado='pending'),2)
                    target = 'pending' if state=='completed' else 'completed'
                    store.mutate(1,'set_due_status',dict(estado=target,fecha='2020-01-16'),7)
                check.close()
                dev_database.initialize(directory)
                check = sqlite3.connect(path)
                self.assertEqual(check.execute('SELECT estado FROM finance_dues').fetchone()[0],target)
                self.assertEqual(check.execute('SELECT importe,notas,estado FROM finance_entries WHERE id=2').fetchone(),(3600,'Nota conservada',state))
                check.close()


if __name__ == '__main__':
    unittest.main()
