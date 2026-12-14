import io
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

import app as application
import db
import feature_store as store
from planner_features import normalize_avatar
import test_auth as auth_support
from utils import validar_rango_evento


class FeatureTests(unittest.TestCase):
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
        application.app.config['MYPLANNER_DEV'] = False
        self.user = self.create_account()
        self.login()

    def event(self, **overrides):
        payload = dict(nombre='Evento de varios días', fecha_evento='2099-01-01', hora_evento='20:00', fecha_fin='2099-01-04', hora_fin='08:00')
        payload.update(overrides)
        response = self.client.post('/api/eventos', json=payload)
        self.assertEqual(response.status_code, 201, response.get_data(as_text=True))
        return response.get_json()['id']

    def test_multi_day_validation_create_edit_and_visible_overlap(self):
        item = self.event()
        payload = dict(nombre='Evento modificado', fecha_evento='2099-01-01', hora_evento='20:00', fecha_fin='2099-01-04', hora_fin='07:00')
        self.assertEqual(self.client.put(f'/api/eventos/{item}', json=payload).status_code, 200)
        events = self.client.get('/api/eventos?start=2099-01-02&end=2099-01-03').get_json()
        self.assertEqual(len(events), 1)
        payload.update(fecha_fin='2099-01-01', hora_fin='08:00')
        self.assertEqual(self.client.put(f'/api/eventos/{item}', json=payload).status_code, 400)
        payload.update(fecha_fin='2098-12-31')
        self.assertEqual(self.client.post('/api/eventos', json=payload).status_code, 400)

    def test_past_events_can_be_created_edited_and_deleted_via_calendar_api(self):
        for all_day in (False, True):
            with self.subTest(all_day=all_day):
                payload = dict(nombre='Evento pasado', fecha_evento='2001-01-01',
                               hora_evento='20:00', fecha_fin='2001-01-04',
                               hora_fin='08:00', todo_el_dia=all_day)
                response = self.client.post('/api/eventos', json=payload)
                self.assertEqual(response.status_code, 201, response.get_data(as_text=True))
                item_id = response.get_json()['id']
                payload.update(nombre='Evento pasado editado', fecha_evento='2000-12-01', fecha_fin='2000-12-04')
                response = self.client.put(f'/api/eventos/{item_id}', json=payload)
                self.assertEqual(response.status_code, 200, response.get_data(as_text=True))
                self.assertEqual(response.get_json()['nombre'], payload['nombre'])
                self.assertEqual(self.client.get(f'/eventos/{item_id}/ver').status_code, 200)
                events = self.client.get('/api/eventos?start=2000-12-01&end=2001-01-01').get_json()
                self.assertTrue(any(event['id'] == item_id for event in events))
                self.assertEqual(self.client.post(f'/eventos/{item_id}/eliminar').location, '/dashboard#calendar')
                self.assertEqual(self.client.get(f'/eventos/{item_id}/ver').status_code, 404)

    def test_past_event_form_accepts_dates_but_still_rejects_reversed_range(self):
        for all_day in (False, True):
            payload = dict(nombre='Evento histórico desde formulario', fecha_evento='2001-01-01',
                           hora_evento='20:00', fecha_fin='2001-01-04', hora_fin='08:00')
            if all_day:
                payload.update(todo_el_dia='1', hora_evento='', hora_fin='')
            response = self.client.post('/eventos/nuevo', data=payload)
            self.assertEqual(response.location, '/dashboard#calendar')
        payload = dict(nombre='Rango pasado incorrecto', fecha_evento='2001-01-04',
                       hora_evento='20:00', fecha_fin='2001-01-01', hora_fin='08:00')
        self.assertEqual(self.client.post('/api/eventos', json=payload).status_code, 400)
        response = self.client.post('/eventos/nuevo', data=payload)
        self.assertIsNone(response.location)
        self.assertIn('El final debe ser posterior', response.get_data(as_text=True))

    def test_all_day_includes_both_dates_without_hours_and_remains_editable(self):
        response = self.client.post('/api/eventos', json=dict(nombre='Todo el día', fecha_evento='2099-01-01', fecha_fin='2099-01-04', todo_el_dia=True))
        self.assertEqual(response.status_code, 201)
        event = response.get_json()
        self.assertTrue(event['allDay'])
        self.assertEqual(event['start'], '2099-01-01')
        self.assertEqual(event['end'], '2099-01-05')
        stored = db.obtener_eventos(self.user['id'])[0]
        self.assertEqual(stored['hora_evento'], '00:00')
        self.assertEqual(stored['hora_fin'], '23:59')
        payload = dict(nombre='Todo el día editado', fecha_evento='2099-01-02', fecha_fin='2099-01-05', todo_el_dia=True)
        self.assertEqual(self.client.put(f'/api/eventos/{event["id"]}', json=payload).status_code, 200)
        modal = self.client.get(f'/eventos/{event["id"]}/ver').get_data(as_text=True)
        self.assertIn('name="todo_el_dia" value="1" checked', modal)
        payload.update(todo_el_dia=False, hora_evento='20:00', hora_fin='08:00')
        self.assertEqual(self.client.put(f'/api/eventos/{event["id"]}', json=payload).status_code, 200)
        self.assertFalse(self.client.get('/api/eventos').get_json()[0]['allDay'])

    def test_all_day_html_form_returns_to_calendar(self):
        response = self.client.post('/eventos/nuevo', data=dict(nombre='Evento sin horas', fecha_evento='2099-01-01', fecha_fin='2099-01-04', todo_el_dia='1'))
        self.assertEqual(response.location, '/dashboard#calendar')
        event = self.client.get('/api/eventos').get_json()[0]
        self.assertTrue(event['allDay'])
        self.assertEqual(event['end'], '2099-01-05')

    def test_html_mutations_always_redirect_to_calendar(self):
        for origin in ('eventos', 'calendar', 'dashboard'):
            response = self.client.post('/eventos/nuevo', data=dict(nombre='Evento formulario', fecha_evento='2099-01-01', hora_evento='20:00', fecha_fin='2099-01-04', hora_fin='08:00', referer=origin))
            self.assertEqual(response.location, '/dashboard#calendar')
        for origin in ('tareas', 'calendar', 'dashboard'):
            response = self.client.post('/tareas/nueva', data=dict(nombre='Tarea formulario', fecha_limite='2099-01-01', prioridad='2', referer=origin))
            self.assertEqual(response.location, '/dashboard#calendar')
        item = db.obtener_eventos(self.user['id'])[0]['id']
        task = db.obtener_tareas(self.user['id'])[0]['id']
        for path in (f'/eventos/{item}/eliminar', f'/tareas/{task}/eliminar'):
            self.assertEqual(self.client.post(path).location, '/dashboard#calendar')

    def test_category_colors_defaults_and_owner_isolation(self):
        self.client.get('/api/categorias')
        default = store.categories(self.user['id'])[0]
        store.save_category(self.user['id'], 'Trabajo', '#ffcc00')
        custom = next(c for c in store.categories(self.user['id']) if not c['es_default'])
        item = self.event(categoria_id=custom['id'])
        result = self.client.get('/api/eventos').get_json()[0]
        self.assertEqual(result['backgroundColor'], '#ffcc00')
        self.assertEqual(result['textColor'], '#172033')
        # A calendar drag that omits category must preserve it.
        self.client.put(f'/api/eventos/{item}', json=dict(nombre='Evento movido',fecha_evento='2099-01-02',hora_evento='20:00',fecha_fin='2099-01-05',hora_fin='08:00'))
        self.assertEqual(db.obtener_eventos(self.user['id'])[0]['categoria_id'], custom['id'])
        other = self.create_account(email='other@example.com')
        store.save_category(other['id'], 'Privada', '#ff0000')
        foreign = next(c for c in store.categories(other['id']) if not c['es_default'])
        self.assertEqual(self.client.post('/api/eventos', json=dict(nombre='Evento ajeno', fecha_evento='2099-01-01', categoria_id=foreign['id'])).status_code, 400)
        self.post(f'/ajustes/categorias/{foreign["id"]}', nombre='Intrusión', color='#000000')
        self.assertEqual(store.query('SELECT nombre FROM categorias_evento WHERE id = %s', (foreign['id'],))['nombre'], 'Privada')
        store.save_category(self.user['id'], 'Sin especificar', '#9333ea', default['id'])
        store.delete_category(self.user['id'], custom['id'])
        result = self.client.get('/api/eventos').get_json()[0]
        self.assertEqual(result['backgroundColor'], '#9333ea')
        self.assertIsNone(db.obtener_eventos(self.user['id'])[0]['categoria_id'])
        with self.assertRaises(ValueError):
            store.delete_category(self.user['id'], default['id'])

    def test_avatar_upload_preserves_google_and_custom_preference(self):
        store.google_picture(self.user['id'], 'https://lh3.googleusercontent.com/photo')
        image = io.BytesIO()
        Image.new('RGB', (480, 320), 'blue').save(image, 'PNG')
        self.token()
        with self.client.session_transaction() as session:
            csrf = session['_account_csrf']
        response = self.client.post('/ajustes/avatar', data={'csrf_token': csrf, 'avatar': (io.BytesIO(image.getvalue()), 'photo.png')}, content_type='multipart/form-data')
        self.assertEqual(response.status_code, 302)
        user = db.obtener_usuario_por_email(self.user['email'])
        self.assertTrue(user['avatar_version'])
        store.google_picture(user['id'], 'https://lh3.googleusercontent.com/new-photo')
        self.assertEqual(db.obtener_usuario_por_email(user['email'])['avatar_version'], user['avatar_version'])
        result = self.client.get('/mi-avatar')
        self.assertEqual(result.mimetype, 'image/webp')
        self.assertEqual(Image.open(io.BytesIO(result.data)).size, (256, 256))
        self.post('/ajustes/avatar', action='restore')
        user = db.obtener_usuario_por_email(user['email'])
        self.assertIsNone(user['avatar_version'])
        self.assertEqual(user['avatar_google_url'], 'https://lh3.googleusercontent.com/new-photo')
        self.assertEqual(self.client.get('/mi-avatar').status_code, 404)

    def test_avatar_rejects_non_images_and_large_images(self):
        for raw in (b'<svg onload="alert(1)"></svg>', b'a' * (3 * 1024 * 1024 + 1), b''):
            with self.assertRaises(ValueError):
                normalize_avatar(raw)
        store.google_picture(self.user['id'], 'https://attacker.example/avatar')
        self.assertIsNone(db.obtener_usuario_por_email(self.user['email'])['avatar_google_url'])

    def test_old_events_page_redirects_and_is_absent_from_menu(self):
        self.assertEqual(self.client.get('/eventos').location, '/dashboard#calendar')
        html = self.client.get('/dashboard').get_data(as_text=True)
        navigation = html.split('<nav aria-label="Main navigation">')[1].split('</nav>')[0]
        self.assertNotIn('href="/eventos"', navigation)
        self.assertNotIn('href="/categorias"', navigation)
        self.assertIn('data-manage-categories', html)

    def test_category_manager_fragment_and_ajax_preserve_current_page(self):
        self.assertEqual(self.client.get('/categorias').location, '/dashboard?categorias=1#calendar')
        response = self.client.get('/categorias?fragment=1')
        self.assertEqual(response.status_code, 200)
        self.assertIn('Sin especificar', response.get_data(as_text=True))
        self.assertNotIn('<html', response.get_data(as_text=True))
        csrf = self.token()
        response = self.client.post('/ajustes/categorias', data=dict(csrf_token=csrf, nombre='Personal', color='#e11d48'), headers={'Accept':'application/json'})
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.location)
        category = next(c for c in response.get_json()['categories'] if c['nombre'] == 'Personal')
        self.assertEqual(category['color'], '#e11d48')
        response = self.client.post(f'/ajustes/categorias/{category["id"]}', data=dict(csrf_token=csrf, nombre='Personal', color='#000000'), headers={'Accept':'application/json'})
        self.assertEqual(response.status_code, 200)
        response = self.client.post('/ajustes/categorias', data=dict(csrf_token=csrf, nombre='Personal', color='#ffffff'), headers={'Accept':'application/json'})
        self.assertEqual(response.status_code, 400)
        self.assertIn('error', response.get_json())
        response = self.client.post(f'/ajustes/categorias/{category["id"]}', data=dict(csrf_token=csrf, action='delete'), headers={'Accept':'application/json'})
        self.assertEqual(response.status_code, 200)
        self.assertFalse(any(c['nombre'] == 'Personal' for c in response.get_json()['categories']))

    def test_all_pages_and_modal_inline_javascript_compile(self):
        item = self.event()
        paths = ['/dashboard', '/tareas', '/categorias?fragment=1', '/ajustes-usuario', '/eventos/nuevo', '/tareas/nueva', f'/eventos/{item}/ver']
        import re
        for path in paths:
            response = self.client.get(path)
            self.assertEqual(response.status_code, 200, path)
            for script in re.findall(r'<script(?:\s[^>]*)?>([\s\S]*?)</script>', response.get_data(as_text=True)):
                check = subprocess.run(['node', '-e', 'new Function(require("fs").readFileSync(0,"utf8"));'], input=script, text=True, capture_output=True)
                self.assertEqual(check.returncode, 0, path + ': ' + check.stderr)


class RangeTests(unittest.TestCase):
    def test_complete_datetime_range(self):
        self.assertTrue(validar_rango_evento('2099-01-01','20:00','2099-01-04','08:00'))
        self.assertFalse(validar_rango_evento('2099-01-01','20:00','2099-01-01','08:00'))
        self.assertTrue(validar_rango_evento('2099-01-01','20:00',None,'21:00'))
        self.assertTrue(validar_rango_evento('2099-01-01','20:00','2099-01-04',None))
        self.assertFalse(validar_rango_evento('2099-01-01','20:00','2098-12-31','23:00'))


class DevIsolationTests(unittest.TestCase):
    def test_dev_database_uses_persistent_sqlite_without_mysql(self):
        from dev_database import initialize
        with tempfile.TemporaryDirectory() as directory:
            initialize(directory)
            initialize(directory)  # El arranque se puede repetir sin borrar datos.
            with patch.dict(os.environ, {'MYPLANNER_DEV': '1', 'DEV_DATA_DIR': directory}), patch.object(db.pooling, 'MySQLConnectionPool', side_effect=AssertionError('Dev no debe conectar a TiDB')):
                conn = db.get_connection()
                cursor = conn.cursor(dictionary=True)
                cursor.execute('SELECT COUNT(*) AS total FROM usuario')
                self.assertEqual(cursor.fetchone()['total'], 0)
                cursor.execute('INSERT INTO usuario (usuario,nombre,email,rol) VALUES (%s,%s,%s,%s)', ('local','Local','local@example.com',1))
                conn.commit()
                conn.close()
                conn = db.get_connection()
                cursor = conn.cursor(dictionary=True)
                cursor.execute('SELECT nombre FROM usuario WHERE usuario = %s', ('local',))
                self.assertEqual(cursor.fetchone()['nombre'], 'Local')
                conn.close()


if __name__ == '__main__':
    unittest.main()
