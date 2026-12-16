"""Pruebas de cuentas: SQL real en SQLite y Google simulado con JWT firmados."""

import json
import os
import sqlite3
import time
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlparse

os.environ['FLASK_ENV'] = 'testing'

import mysql.connector
import requests
from joserfc import jwt
from joserfc.jwk import RSAKey

import app as application
import db
from auth_utils import comprobar_password, hash_password


class SQLiteCursor:
    def __init__(self, connection, dictionary=False):
        self.cursor = connection.cursor()
        self.dictionary = dictionary

    def execute(self, query, params=()):
        query = query.replace('%s', '?').replace(' FOR UPDATE', '')
        try:
            self.cursor.execute(query, params)
        except sqlite3.IntegrityError as exc:
            raise mysql.connector.IntegrityError(str(exc)) from exc

    @property
    def lastrowid(self):
        return self.cursor.lastrowid

    def fetchone(self):
        row = self.cursor.fetchone()
        if row is not None and self.dictionary:
            return dict(zip([col[0] for col in self.cursor.description], row))
        return row

    def fetchall(self):
        rows = self.cursor.fetchall()
        if self.dictionary:
            return [dict(zip([col[0] for col in self.cursor.description], row)) for row in rows]
        return rows

    def close(self):
        self.cursor.close()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()


class SQLiteConnection:
    """Adapta solo placeholders, diccionarios y FOR UPDATE para las pruebas."""
    def __init__(self, connection):
        self.connection = connection

    def cursor(self, dictionary=False):
        return SQLiteCursor(self.connection, dictionary)

    def commit(self):
        self.connection.commit()

    def rollback(self):
        self.connection.rollback()

    def close(self):
        pass


def create_database():
    import dev_database
    connection = sqlite3.connect(':memory:', check_same_thread=False, detect_types=sqlite3.PARSE_DECLTYPES)
    connection.executescript((Path(__file__).resolve().parents[1] / 'sql/dev_schema.sql').read_text(encoding='utf-8'))
    connection.executescript((Path(__file__).resolve().parents[1] / 'sql/dev_finance_schema.sql').read_text(encoding='utf-8'))
    return connection


class AccountTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.password_hash = hash_password('Password123!')
        cls.key = RSAKey.generate_key(2048, parameters={'kid': 'test-key'})

    def setUp(self):
        self.database = create_database()
        self.patch_db = patch.object(db, 'get_connection', side_effect=lambda: SQLiteConnection(self.database))
        self.patch_db.start()
        self.addCleanup(self.patch_db.stop)
        self.addCleanup(self.database.close)
        application.ACTIVE_USER_SESSIONS.clear()
        application.app.config.update(TESTING=True, SECRET_KEY='test-session-secret',
            SESSION_COOKIE_SECURE=False, GOOGLE_CLIENT_ID='test-client',
            GOOGLE_CLIENT_SECRET='test-secret',
            GOOGLE_REDIRECT_URI='http://localhost/auth/google/callback')
        self.client = application.app.test_client()
        self.google = application.oauth.google
        self.google.client_id = application.app.config['GOOGLE_CLIENT_ID']
        self.google.client_secret = application.app.config['GOOGLE_CLIENT_SECRET']
        self.google.server_metadata.clear()
        self.claim_overrides = {}
        self.signing_key = self.key
        self.request_bodies = []
        self.http_patch = patch('requests.sessions.Session.send', side_effect=self.google_http)
        self.http_patch.start()
        self.addCleanup(self.http_patch.stop)

    def create_account(self, email='pedro@example.com', google_sub=None, password=True, nombre='Pedro José'):
        self.database.execute('INSERT INTO usuario (usuario, nombre, email, google_sub, password, rol) VALUES (?, ?, ?, ?, ?, ?)',
            ('u_' + str(time.time_ns()), nombre, email, google_sub, self.password_hash if password else None, 1))
        self.database.commit()
        return db.obtener_usuario_por_email(email)

    def token(self, path=None):
        if path is None:
            with self.client.session_transaction() as session:
                path = '/ajustes-usuario' if session.get('usuario') else '/login'
        response = self.client.get(path)
        self.assertEqual(response.status_code, 200)
        with self.client.session_transaction() as session:
            return session['_account_csrf']

    def post(self, path, **data):
        with self.client.session_transaction() as session:
            token = session.get('_account_csrf')
        if token is None:
            token = self.token()
        return self.client.post(path, data={'csrf_token': token, **data})

    def login(self, email='pedro@example.com', password='Password123!'):
        return self.post('/login', email=email, password=password)

    def google_http(self, request, **kwargs):
        response = requests.Response()
        response.status_code = 200
        response.url = request.url
        response.request = request
        if '.well-known/openid-configuration' in request.url:
            content = {'issuer': 'https://accounts.google.com',
                       'authorization_endpoint': 'https://accounts.google.com/o/oauth2/v2/auth',
                       'token_endpoint': 'https://oauth2.googleapis.com/token',
                       'jwks_uri': 'https://www.googleapis.com/oauth2/v3/certs',
                       'id_token_signing_alg_values_supported': ['RS256']}
        elif request.url == 'https://oauth2.googleapis.com/token':
            with self.client.session_transaction() as session:
                # Leer la sesión del navegador, no la sesión ya modificada del callback.
                state_data = next(v for k, v in session.items() if k.startswith('_state_google_'))
                nonce = state_data['data']['nonce']
            claims = {'iss': 'https://accounts.google.com', 'aud': 'test-client',
                      'sub': 'google-sub-123', 'email': 'google@example.com',
                      'email_verified': True, 'name': 'Ana García',
                      'iat': int(time.time()), 'exp': int(time.time()) + 600, 'nonce': nonce}
            claims.update(self.claim_overrides)
            signed = jwt.encode({'alg': 'RS256', 'kid': 'test-key'}, claims, self.signing_key)
            self.request_bodies.append(request.body)
            content = {'access_token': 'test-access-token', 'token_type': 'Bearer',
                       'id_token': signed, 'expires_in': 3600}
        elif request.url == 'https://www.googleapis.com/oauth2/v3/certs':
            content = {'keys': [self.key.as_dict(private=False)]}
        else:
            raise AssertionError('Petición de red inesperada: ' + request.url)
        response._content = json.dumps(content).encode()
        response.headers['Content-Type'] = 'application/json'
        return response

    def google_start(self, link=False):
        response = self.post('/auth/google/vincular') if link else self.client.get('/auth/google')
        self.assertEqual(response.status_code, 302)
        params = parse_qs(urlparse(response.location).query)
        self.assertIn('openid', params['scope'][0])
        self.assertEqual(params['code_challenge_method'], ['S256'])
        self.assertIn('nonce', params)
        return params['state'][0]

    def google_finish(self, state):
        return self.client.get('/auth/google/callback', query_string={'state': state, 'code': 'test-code'})

    def assert_logged_in(self, email):
        with self.client.session_transaction() as session:
            self.assertEqual(session['email'], email)
            self.assertIn('session_token', session)
            self.assertNotIn('id_token', session)
            self.assertNotIn('access_token', session)

    def test_registration_login_and_stable_name(self):
        response = self.post('/register', email=' PEDRO@Example.com ', nombre='Pedro José de las Heras', password='Password123!', confirm='Password123!')
        self.assertEqual(response.status_code, 302)
        user = db.obtener_usuario_por_email('pedro@example.com')
        self.assertEqual(user['nombre'], 'Pedro José de las Heras')
        self.assertNotEqual(user['password'], 'Password123!')
        self.assertEqual(user['rol'], 1)
        self.assertEqual(self.login().status_code, 302)
        self.assert_logged_in('pedro@example.com')
        original_key = user['usuario']
        self.database.execute("INSERT INTO tareas (id,nombre,fecha_limite,creador_tarea) VALUES (1,'Tarea de prueba','2099-01-01',?)", (user['id'],))
        self.database.commit()
        self.assertEqual(self.post('/cambiar-nombre', nuevo_nombre='Pedro actualizado').status_code, 302)
        user = db.obtener_usuario_por_email('pedro@example.com')
        self.assertEqual(user['usuario'], original_key)
        self.assertEqual(user['nombre'], 'Pedro actualizado')
        self.assertEqual(self.database.execute('SELECT creador_tarea FROM tareas').fetchone()[0], user['id'])
        self.assertEqual(self.client.get('/ajustes-usuario').status_code, 200)

    def test_duplicate_email_is_case_insensitive(self):
        self.create_account()
        response = self.post('/register', email='PEDRO@example.com', nombre='Otra persona', password='Password123!', confirm='Password123!')
        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.database.execute('SELECT COUNT(*) FROM usuario').fetchone()[0], 1)

    def test_registration_validation(self):
        for changes in [{'email': 'invalido'}, {'nombre': ' '}, {'password': 'short'}, {'confirm': 'different'}, {'password': 'Á'*40+'a1'}]:
            with self.subTest(changes=changes):
                fields = dict(email='new@example.com', nombre='Nombre válido', password='Password123!', confirm='Password123!')
                fields.update(changes)
                self.assertEqual(self.post('/register', **fields).status_code, 400)
        self.assertEqual(self.database.execute('SELECT COUNT(*) FROM usuario').fetchone()[0], 0)

    def test_names_can_repeat_and_are_escaped(self):
        self.create_account(nombre='Nombre compartido')
        db.registrar_usuario('second@example.com', 'Nombre compartido', 'Password123!')
        self.assertEqual(self.database.execute('SELECT COUNT(*) FROM usuario').fetchone()[0], 2)
        self.login()
        self.post('/cambiar-nombre', nuevo_nombre='<script>alert(1)</script>')
        html = self.client.get('/ajustes-usuario').get_data(as_text=True)
        self.assertIn('&lt;script&gt;', html)
        self.assertNotIn('<script>alert(1)</script>', html)

    def test_csrf_required_for_account_mutations(self):
        self.assertEqual(self.client.post('/register', data={}).status_code, 400)
        self.assertEqual(self.client.post('/login', data={}).status_code, 400)
        self.create_account()
        self.login()
        for path in ('/cambiar-nombre', '/cambiar-password', '/auth/google/vincular'):
            self.assertEqual(self.client.post(path, data={}).status_code, 400)
        self.assertEqual(self.client.post('/login', data={'csrf_token': 'ñ'}).status_code, 400)

    def test_wrong_password_does_not_invalidate_existing_session(self):
        user = self.create_account()
        self.login()
        original = application.ACTIVE_USER_SESSIONS[user['usuario']]['token']
        other = application.app.test_client()
        other.get('/login')
        with other.session_transaction() as session:
            token = session['_account_csrf']
        response = other.post('/login', data={'csrf_token': token, 'email': user['email'], 'password': 'Incorrecta123', 'force_login': 'true'})
        self.assertEqual(response.status_code, 401)
        self.assertEqual(application.ACTIVE_USER_SESSIONS[user['usuario']]['token'], original)

    def test_unknown_email_and_google_only_password_rejected(self):
        self.assertEqual(self.login().status_code, 401)
        self.create_account(password=False, google_sub='google123')
        self.assertEqual(self.login().status_code, 401)

    def test_expired_or_deleted_account_cannot_access(self):
        user = self.create_account()
        self.login()
        application.ACTIVE_USER_SESSIONS[user['usuario']]['last_active'] = datetime.utcnow()-timedelta(minutes=31)
        self.assertEqual(self.client.get('/ajustes-usuario').status_code, 302)
        self.login()
        self.database.execute('DELETE FROM usuario')
        self.database.commit()
        self.assertEqual(self.client.get('/ajustes-usuario').status_code, 302)

    def test_password_change_requires_current_password(self):
        self.create_account()
        self.login()
        self.post('/cambiar-password', password_actual='incorrecta', password_nueva='OtraPassword123!', password_nueva_confirmar='OtraPassword123!')
        self.assertTrue(comprobar_password('Password123!', db.obtener_usuario_por_email('pedro@example.com')['password']))
        self.post('/cambiar-password', password_actual='Password123!', password_nueva='OtraPassword123!', password_nueva_confirmar='OtraPassword123!')
        self.assertTrue(comprobar_password('OtraPassword123!', db.obtener_usuario_por_email('pedro@example.com')['password']))

    def test_google_signed_flow_creates_account_and_reuses_subject(self):
        state = self.google_start()
        self.assertEqual(self.google_finish(state).location, '/dashboard')
        self.assert_logged_in('google@example.com')
        user = db.obtener_usuario_por_email('google@example.com')
        self.assertIsNone(user['password'])
        self.assertEqual(user['nombre'], 'Ana García')
        body = self.request_bodies[0]
        self.assertIn('code_verifier', body.decode() if isinstance(body, bytes) else body)
        self.client.get('/logout')
        state = self.google_start()
        self.assertEqual(self.google_finish(state).location, '/dashboard')
        self.assertEqual(self.database.execute('SELECT COUNT(*) FROM usuario').fetchone()[0], 1)

    def test_google_rejects_bad_state_expired_state_and_replay(self):
        state = self.google_start()
        self.assertEqual(self.google_finish('wrong-state').location, '/login')
        self.assertEqual(self.google_finish(state).location, '/login')
        state = self.google_start()
        with self.client.session_transaction() as session:
            flow = dict(session['google_flow'])
            flow['issued_at'] = time.time()-601
            session['google_flow'] = flow
        self.assertEqual(self.google_finish(state).location, '/login')
        self.assertEqual(self.database.execute('SELECT COUNT(*) FROM usuario').fetchone()[0], 0)

    def test_google_rejects_invalid_signed_claims(self):
        for claims in [{'email_verified': False}, {'email': 'invalid'}, {'aud': 'wrong-client'}, {'iss': 'https://attacker.example.com'}, {'nonce': 'wrong-nonce'}, {'exp': int(time.time())-600}]:
            with self.subTest(claims=claims):
                self.claim_overrides = claims
                state = self.google_start()
                self.assertEqual(self.google_finish(state).location, '/login')
                self.assertEqual(self.database.execute('SELECT COUNT(*) FROM usuario').fetchone()[0], 0)

    def test_google_rejects_wrong_signature(self):
        self.signing_key = RSAKey.generate_key(2048, parameters={'kid': 'test-key'})
        self.assertEqual(self.google_finish(self.google_start()).location, '/login')
        self.assertEqual(self.database.execute('SELECT COUNT(*) FROM usuario').fetchone()[0], 0)

    def test_google_email_collision_requires_explicit_link(self):
        user = self.create_account(email='google@example.com')
        self.assertEqual(self.google_finish(self.google_start()).location, '/login')
        self.assertIsNone(db.obtener_usuario_por_email(user['email'])['google_sub'])
        self.assertEqual(self.login(email=user['email']).status_code, 302)
        self.claim_overrides = {'email': user['email']}
        self.assertEqual(self.google_finish(self.google_start(link=True)).location, '/ajustes-usuario')
        self.assertEqual(db.obtener_usuario_por_email(user['email'])['google_sub'], 'google-sub-123')
        self.assertEqual(self.database.execute('SELECT COUNT(*) FROM usuario').fetchone()[0], 1)

    def test_google_link_rejects_different_email(self):
        user = self.create_account()
        self.login()
        self.assertEqual(self.google_finish(self.google_start(link=True)).location, '/ajustes-usuario')
        self.assertIsNone(db.obtener_usuario_por_email(user['email'])['google_sub'])
        self.assertEqual(self.database.execute('SELECT COUNT(*) FROM usuario').fetchone()[0], 1)

    def test_google_account_can_add_password_only_after_recent_login(self):
        self.google_finish(self.google_start())
        with self.client.session_transaction() as session:
            session['authenticated_at'] = time.time()-601
        self.post('/cambiar-password', password_nueva='Password123!', password_nueva_confirmar='Password123!')
        self.assertIsNone(db.obtener_usuario_por_email('google@example.com')['password'])
        with self.client.session_transaction() as session:
            session['authenticated_at'] = time.time()
        self.post('/cambiar-password', password_nueva='Password123!', password_nueva_confirmar='Password123!')
        self.assertTrue(comprobar_password('Password123!', db.obtener_usuario_por_email('google@example.com')['password']))

    def test_google_disabled_does_not_block_email_login(self):
        self.create_account()
        application.app.config['GOOGLE_CLIENT_SECRET'] = ''
        self.assertEqual(self.client.get('/auth/google').location, '/login')
        self.assertEqual(self.login().location, '/dashboard')

    def test_absolute_session_expiry(self):
        self.create_account()
        self.login()
        with self.client.session_transaction() as session:
            session['authenticated_at'] = time.time() - 24 * 3600 - 1
        self.assertEqual(self.client.get('/ajustes-usuario').location, '/login')

    def test_logout_revokes_session(self):
        user = self.create_account()
        self.login()
        self.assertEqual(self.client.get('/logout').location, '/login')
        self.assertNotIn(user['usuario'], application.ACTIVE_USER_SESSIONS)
        self.assertEqual(self.client.get('/ajustes-usuario').location, '/login')


class ResetSQLTests(unittest.TestCase):
    def test_reset_deletes_only_target_legacy_account_and_its_data(self):
        database = sqlite3.connect(':memory:')
        self.addCleanup(database.close)
        database.executescript('''
            PRAGMA foreign_keys=ON;
            CREATE TABLE usuario (id INTEGER PRIMARY KEY, usuario TEXT, email TEXT, google_sub TEXT);
            CREATE TABLE eventos (id INTEGER PRIMARY KEY, creador_evento INTEGER REFERENCES usuario(id));
            CREATE TABLE tareas (id INTEGER PRIMARY KEY, creador_tarea INTEGER REFERENCES usuario(id));
            INSERT INTO usuario VALUES (1, 'pdelasheras', NULL, NULL);
            INSERT INTO usuario VALUES (2, 'u_nueva', 'pedro@example.com', NULL);
            INSERT INTO usuario VALUES (3, 'otra_antigua', NULL, NULL);
            INSERT INTO usuario VALUES (4, 'pdelasheras', 'google@example.com', 'google123');
            INSERT INTO eventos VALUES (1, 1), (2, 2), (3, 3), (4, 4);
            INSERT INTO tareas VALUES (1, 1), (2, 2), (3, 3), (4, 4);
        ''')
        sql_path = Path(__file__).resolve().parents[1] / 'sql/002_eliminar_cuenta_antigua_tidb.sql'
        sql = sql_path.read_text(encoding='utf-8')
        block = 'BEGIN;' + sql.split('START TRANSACTION;', 1)[1].split('COMMIT;', 1)[0] + 'COMMIT;'
        block = block.replace('@usuario_antiguo', "'pdelasheras'")
        database.executescript(block)
        for table in ('usuario', 'eventos', 'tareas'):
            self.assertEqual(database.execute('SELECT id FROM ' + table + ' ORDER BY id').fetchall(), [(2,), (3,), (4,)])
        database.executescript(block)
        self.assertEqual(database.execute('SELECT COUNT(*) FROM usuario').fetchone()[0], 3)


if __name__ == '__main__':
    unittest.main()
