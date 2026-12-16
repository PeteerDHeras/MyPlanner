"""La consulta de otro usuario conserva la identidad y los límites del administrador."""
import unittest

import app as application
import db
import feature_store as store
import test_auth as auth_support


class ViewAsTests(unittest.TestCase):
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
        self.admin = self.create_account(nombre='Administración')
        self.database.execute('UPDATE usuario SET rol = 3 WHERE id = ?', (self.admin['id'],))
        self.database.commit()
        self.target = self.create_account(email='target@example.com', nombre='Cuenta de prueba')
        self.login()

    def begin(self):
        response = self.post(f'/admin/ver-como/{self.target["id"]}')
        self.assertEqual(response.location, '/dashboard')
        return response

    def test_preview_uses_target_data_permissions_and_preserves_both_sessions(self):
        target_client = application.app.test_client()
        target_client.get('/login')
        with target_client.session_transaction() as session:
            csrf = session['_account_csrf']
        target_client.post('/login', data=dict(csrf_token=csrf, email=self.target['email'], password='Password123!'))
        admin_token = application.ACTIVE_USER_SESSIONS[self.admin['usuario']]['token']
        store.save_category(self.admin['id'], 'Privada del admin', '#000000')
        store.save_category(self.target['id'], 'Categoría del usuario', '#e11d48')
        self.client.post('/api/eventos', json=dict(nombre='Privado del admin', fecha_evento='2026-12-16', hora_evento='12:00'))
        target_client.post('/api/eventos', json=dict(nombre='Evento del usuario', fecha_evento='2026-12-16', hora_evento='12:00'))
        target_session = application.ACTIVE_USER_SESSIONS[self.target['usuario']].copy()
        self.begin()
        page = self.client.get('/dashboard')
        self.assertIn('Viendo como Cuenta de prueba', page.get_data(as_text=True))
        self.assertEqual(page.headers['Cache-Control'], 'no-store')
        self.assertEqual([e['title'] for e in self.client.get('/api/eventos').get_json()], ['Evento del usuario'])
        names = [c['nombre'] for c in self.client.get('/api/categorias').get_json()]
        self.assertIn('Categoría del usuario', names)
        self.assertNotIn('Privada del admin', names)
        settings = self.client.get('/ajustes-usuario').get_data(as_text=True)
        self.assertNotIn('id="admin-panel-usuarios"', settings)
        self.assertEqual(application.ACTIVE_USER_SESSIONS[self.target['usuario']], target_session)
        self.assertEqual(application.ACTIVE_USER_SESSIONS[self.admin['usuario']]['token'], admin_token)
        self.assertEqual(target_client.get('/dashboard').status_code, 200)
        self.assertEqual(self.post('/admin/volver-a-mi-cuenta').location, '/ajustes-usuario')
        with self.client.session_transaction() as session:
            self.assertEqual(session['user_id'], self.admin['id'])
            self.assertNotIn('view_as_admin', session)
            self.assertEqual(session['session_token'], admin_token)
        self.assertIn('id="admin-panel-usuarios"', self.client.get('/ajustes-usuario').get_data(as_text=True))

    def test_requires_admin_post_csrf_and_existing_target(self):
        self.assertEqual(self.client.get(f'/admin/ver-como/{self.target["id"]}').status_code, 405)
        self.assertEqual(self.client.post(f'/admin/ver-como/{self.target["id"]}').status_code, 400)
        self.assertEqual(self.post('/admin/ver-como/99999').status_code, 404)
        self.client.get('/logout')
        self.login(email=self.target['email'])
        self.assertEqual(self.post(f'/admin/ver-como/{self.admin["id"]}').status_code, 403)

    def test_all_writes_and_oauth_are_blocked_and_stop_requires_csrf(self):
        self.begin()
        for method, path in [('POST', '/api/eventos'), ('PUT', '/api/eventos/1'),
                             ('DELETE', '/api/eventos/1'), ('POST', '/cambiar-password'),
                             ('POST', '/admin/eliminar-usuario'), ('POST', '/ajustes/categorias'),
                             ('POST', f'/admin/ver-como/{self.admin["id"]}')]:
            with self.subTest(path=path, method=method):
                self.assertEqual(self.client.open(path, method=method, json={}).status_code, 403)
        self.assertEqual(self.client.get('/auth/google').location, '/dashboard')
        self.assertEqual(self.client.get('/auth/google/callback').location, '/dashboard')
        self.assertEqual(self.client.get('/login').location, '/dashboard')
        self.assertEqual(self.client.post('/admin/volver-a-mi-cuenta').status_code, 400)
        with self.client.session_transaction() as session:
            self.assertEqual(session['user_id'], self.target['id'])
        self.assertEqual(self.post('/admin/volver-a-mi-cuenta').location, '/ajustes-usuario')

    def test_target_deleted_returns_to_admin(self):
        self.begin()
        self.database.execute('DELETE FROM usuario WHERE id = ?', (self.target['id'],))
        self.database.commit()
        self.assertEqual(self.client.get('/dashboard').location, '/ajustes-usuario')
        with self.client.session_transaction() as session:
            self.assertEqual(session['user_id'], self.admin['id'])
            self.assertNotIn('view_as_admin', session)

    def test_admin_demotion_or_session_revocation_invalidates_preview(self):
        self.begin()
        self.database.execute('UPDATE usuario SET rol = 1 WHERE id = ?', (self.admin['id'],))
        self.database.commit()
        self.assertEqual(self.client.get('/dashboard').location, '/login')
        self.database.execute('UPDATE usuario SET rol = 3 WHERE id = ?', (self.admin['id'],))
        self.database.commit()
        self.login()
        self.begin()
        application.ACTIVE_USER_SESSIONS.pop(self.admin['usuario'])
        self.assertEqual(self.client.get('/api/eventos').location, '/login')

    def test_logout_does_not_close_target_session(self):
        application.ACTIVE_USER_SESSIONS[self.target['usuario']] = {'token': 'target-token'}
        self.begin()
        self.assertEqual(self.client.get('/logout').location, '/login')
        self.assertNotIn(self.admin['usuario'], application.ACTIVE_USER_SESSIONS)
        self.assertEqual(application.ACTIVE_USER_SESSIONS[self.target['usuario']]['token'], 'target-token')


if __name__ == '__main__':
    unittest.main()
