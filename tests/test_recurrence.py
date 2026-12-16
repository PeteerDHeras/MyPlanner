"""Repeticiones reales en SQLite: reglas semanales, excepciones y límites de usuario."""
import unittest
from unittest.mock import patch

import app as application
import db
import feature_store as store
import test_auth as auth_support


class RecurrenceTests(unittest.TestCase):
    setUpClass = classmethod(auth_support.AccountTests.setUpClass.__func__)
    create_account = auth_support.AccountTests.create_account
    token = auth_support.AccountTests.token
    post = auth_support.AccountTests.post
    login = auth_support.AccountTests.login
    google_http = auth_support.AccountTests.google_http

    def setUp(self):
        auth_support.AccountTests.setUp(self)
        db._cache.clear()
        db._cache_timestamps.clear()
        self.user = self.create_account()
        self.login()

    def create_series(self, until='2030-01-11', **changes):
        payload = dict(nombre='Entreno', fecha_evento='2030-01-01', hora_evento='20:00',
                       hora_fin='21:30', repeticion=dict(frecuencia='semanal', dias=[1, 3, 4], hasta=until))
        payload.update(changes)
        response = self.client.post('/api/eventos', json=payload)
        self.assertEqual(response.status_code, 201, response.get_data(as_text=True))
        return response.get_json()

    def events(self, start='2030-01-01', end='2030-01-16'):
        response = self.client.get('/api/eventos', query_string=dict(start=start, end=end))
        self.assertEqual(response.status_code, 200, response.get_data(as_text=True))
        return response.get_json()

    def edit(self, event, **changes):
        payload = dict(nombre='Entreno editado', fecha_evento=event['start'][:10],
                       hora_evento='21:00', hora_fin='22:30')
        payload.update(changes)
        return self.client.put(f'/api/eventos/{event["id"]}', json=payload)

    def dates(self, events):
        return [event['start'][:10] for event in events]

    def test_training_tuesday_thursday_friday_and_inclusive_until(self):
        first = self.create_series()
        self.assertTrue(first['extendedProps']['serie_id'])
        events = self.events()
        self.assertEqual(self.dates(events), ['2030-01-01','2030-01-03','2030-01-04','2030-01-08','2030-01-10','2030-01-11'])
        self.assertTrue(all(event['start'].endswith('T20:00') and event['end'].endswith('T21:30') for event in events))
        self.assertIn('Evento de una serie semanal', self.client.get(f'/eventos/{first["id"]}/ver').get_data(as_text=True))

    def test_unlimited_series_generates_far_future_without_duplicates(self):
        self.create_series(until=None)
        initial = self.database.execute('SELECT COUNT(*) FROM eventos').fetchone()[0]
        self.assertLess(initial, 50)
        events = self.events('2040-03-01', '2040-04-01')
        self.assertGreater(len(events), 10)
        count = self.database.execute('SELECT COUNT(*) FROM eventos').fetchone()[0]
        self.assertEqual(events, self.events('2040-03-01', '2040-04-01'))
        self.assertEqual(self.database.execute('SELECT COUNT(*) FROM eventos').fetchone()[0], count)
        self.assertIsNone(self.database.execute('SELECT repetir_hasta FROM series_eventos').fetchone()[0])

    def test_start_date_is_lower_bound_not_an_extra_unselected_day(self):
        self.create_series(fecha_evento='2030-01-02')  # Miércoles; primera sesión jueves.
        self.assertEqual(self.dates(self.events())[0], '2030-01-03')
        self.assertNotIn('2030-01-02', self.dates(self.events()))

    def test_single_edit_preserves_siblings_and_does_not_restore_original_date(self):
        self.create_series()
        target = self.events()[1]
        self.assertEqual(self.edit(target, fecha_evento='2030-01-05', scope='one').status_code, 200)
        events = self.events()
        self.assertNotIn('2030-01-03', self.dates(events))
        self.assertIn('2030-01-05', self.dates(events))
        self.assertEqual(len(events), 6)
        self.assertEqual(next(e for e in events if e['start'].startswith('2030-01-04'))['title'], 'Entreno')

    def test_future_edit_preserves_history_and_changes_unmaterialized_future(self):
        self.create_series(until=None)
        target = self.events()[1]
        self.assertEqual(self.edit(target, scope='future').status_code, 200)
        events = self.events()
        self.assertEqual(events[0]['title'], 'Entreno')
        self.assertTrue(all(e['title'] == 'Entreno editado' for e in events[1:]))
        self.assertTrue(all(e['start'].endswith('T21:00') for e in events[1:]))
        self.assertTrue(all(e['title'] == 'Entreno editado' for e in self.events('2040-01-01', '2040-02-01')))
        self.assertEqual(len({e['start'] for e in events}), len(events))

    def test_future_date_change_shifts_weekdays_and_until(self):
        self.create_series()
        target = self.events()[1]
        self.assertEqual(self.edit(target, fecha_evento='2030-01-05', scope='future').status_code, 200)
        self.assertEqual(self.dates(self.events()), ['2030-01-01','2030-01-05','2030-01-06','2030-01-10','2030-01-12','2030-01-13'])

    def test_single_deletion_is_remembered_when_calendar_is_reloaded(self):
        self.create_series()
        target = self.events()[1]
        self.assertEqual(self.client.post(f'/eventos/{target["id"]}/eliminar', data=dict(scope='one')).location, '/dashboard#calendar')
        for _ in range(2):
            db.invalidate_cache('obtener_eventos')
            self.assertNotIn('2030-01-03', self.dates(self.events()))
        self.assertEqual(self.database.execute('SELECT COUNT(*) FROM series_omisiones').fetchone()[0], 1)

    def test_future_deletion_stops_the_rule_but_retains_earlier_sessions(self):
        self.create_series(until=None)
        target = self.events()[3]
        self.assertEqual(self.client.post(f'/eventos/{target["id"]}/eliminar', data=dict(scope='future')).location, '/dashboard#calendar')
        self.assertEqual(self.dates(self.events()), ['2030-01-01','2030-01-03','2030-01-04'])
        self.assertEqual(self.events('2040-01-01', '2040-02-01'), [])

    def test_deleted_occurrence_stays_deleted_after_future_edit(self):
        self.create_series()
        events = self.events()
        self.client.post(f'/eventos/{events[2]["id"]}/eliminar', data=dict(scope='one'))
        self.assertEqual(self.edit(events[1], scope='future').status_code, 200)
        self.assertNotIn('2030-01-04', self.dates(self.events()))

    def test_all_day_repetition_includes_last_day_when_range_overlaps(self):
        self.create_series(until='2030-01-01', todo_el_dia=True, fecha_fin='2030-01-03', hora_evento='', hora_fin='')
        events = self.events('2030-01-03', '2030-01-04')
        self.assertEqual(len(events), 1)
        self.assertTrue(events[0]['allDay'])
        self.assertEqual(events[0]['start'], '2030-01-01')
        self.assertEqual(events[0]['end'], '2030-01-04')

    def test_invalid_rules_are_rejected_without_partial_series(self):
        rules = [dict(frecuencia='diaria', dias=[1]), dict(frecuencia='semanal', dias=[]),
                 dict(frecuencia='semanal', dias=[7]), dict(frecuencia='semanal', dias=['1']),
                 dict(frecuencia='semanal', dias=[True]), dict(frecuencia='semanal', dias=[1], hasta='incorrecta'),
                 dict(frecuencia='semanal', dias=[1], hasta='2029-12-31'), 'invalid']
        for rule in rules:
            with self.subTest(rule=rule):
                result = self.client.post('/api/eventos', json=dict(nombre='Entreno', fecha_evento='2030-01-01',
                    hora_evento='20:00', hora_fin='21:30', repeticion=rule))
                self.assertEqual(result.status_code, 400)
        self.assertEqual(self.database.execute('SELECT COUNT(*) FROM series_eventos').fetchone()[0], 0)
        self.assertEqual(self.database.execute('SELECT COUNT(*) FROM eventos').fetchone()[0], 0)

    def test_creating_series_rolls_back_if_occurrence_generation_fails(self):
        with patch('recurrence.materialize', side_effect=RuntimeError('Fallo simulado')):
            result = self.client.post('/api/eventos', json=dict(nombre='Entreno', fecha_evento='2030-01-01',
                hora_evento='20:00', hora_fin='21:30', repeticion=dict(frecuencia='semanal', dias=[1])))
        self.assertEqual(result.status_code, 500)
        self.assertEqual(self.database.execute('SELECT COUNT(*) FROM series_eventos').fetchone()[0], 0)

        self.create_series()
        target = self.events()[1]
        with patch('recurrence.materialize', side_effect=RuntimeError('Fallo al regenerar')):
            with self.assertRaises(RuntimeError):
                self.edit(target, scope='future')
        self.assertEqual(self.database.execute('SELECT COUNT(*) FROM series_eventos').fetchone()[0], 1)
        self.assertEqual(self.database.execute('SELECT nombre FROM eventos WHERE id=?', (target['id'],)).fetchone()[0], 'Entreno')
        self.assertEqual(len(self.events()), 6)

    def test_series_ownership_and_deleted_category_fallback_for_future(self):
        store.save_category(self.user['id'], 'Deporte', '#e11d48')
        category = next(c for c in store.categories(self.user['id']) if c['nombre'] == 'Deporte')
        first = self.create_series(until=None, categoria_id=category['id'])
        self.assertEqual(first['backgroundColor'], '#e11d48')
        store.delete_category(self.user['id'], category['id'])
        self.assertTrue(all(e['backgroundColor'] == '#5497f0' for e in self.events('2040-01-01', '2040-02-01')))
        self.create_account(email='other@example.com')
        self.client.get('/logout')
        self.login(email='other@example.com')
        self.assertEqual(self.edit(first, scope='future').status_code, 403)
        self.assertEqual(self.client.post(f'/eventos/{first["id"]}/eliminar', data=dict(scope='future')).status_code, 403)
        self.assertEqual(self.events(), [])

    def test_html_form_and_bounded_calendar_requests(self):
        response = self.client.post('/eventos/nuevo', data=dict(nombre='Entreno desde formulario',
            fecha_evento='2030-01-01', hora_evento='20:00', hora_fin='21:30', repetir_semanal='1',
            repetir_dias=['1','3','4'], repetir_hasta='2030-01-11'))
        self.assertEqual(response.location, '/dashboard#calendar')
        self.assertEqual(len(self.events()), 6)
        for start, end in [('incorrecta','2030-01-01'), ('2040-01-01','2030-01-01'), ('2030-01-01','2040-01-01')]:
            self.assertEqual(self.client.get('/api/eventos', query_string=dict(start=start, end=end)).status_code, 400)


if __name__ == '__main__':
    unittest.main()
