"""La configuración de producción conserva MySQL/TiDB y TLS, sin abrir conexiones reales."""
import os
import io
import sys
from contextlib import redirect_stdout
import unittest
from unittest.mock import patch

import db
from scripts import check_production


class ProductionDatabaseTests(unittest.TestCase):
    def test_preflight_validates_without_database_and_rejects_sqlite_or_unknown_timezone(self):
        flags = dict(FLASK_ENV='production',MYPLANNER_DEV='0',FINANCE_ENABLED='0',APP_TIMEZONE='Europe/Madrid',
                     SECRET_KEY='test-secret-key',DB_HOST='example.tidbcloud.com',DB_USER='test',
                     DB_PASSWORD='never-print-this-password',DB_NAME='myplanner_db',
                     GOOGLE_CLIENT_ID='',GOOGLE_CLIENT_SECRET='',GOOGLE_REDIRECT_URI='')
        with patch.dict(os.environ,flags),patch.object(sys,'argv',['check_production']),\
             patch.object(check_production,'load_dotenv'),patch.object(db,'get_connection') as connect:
            output = io.StringIO()
            with redirect_stdout(output):
                self.assertEqual(check_production.main(),0)
            connect.assert_not_called()
            self.assertNotIn(flags['DB_PASSWORD'],output.getvalue())
            for values in ({'MYPLANNER_DEV':'1'},{'APP_TIMEZONE':'Invalid/Timezone'}):
                with patch.dict(os.environ,values),redirect_stdout(io.StringIO()):
                    self.assertEqual(check_production.main(),1)
            connect.assert_not_called()

    def test_production_uses_tidb_pool_with_tls_and_not_local_sqlite(self):
        flags = dict(MYPLANNER_DEV='0',FLASK_ENV='production',DB_HOST='example.tidbcloud.com',
                     DB_USER='test',DB_PASSWORD='test',DB_NAME='myplanner_db',DB_PORT='4000',DB_SSL_CA='')
        with patch.dict(os.environ,flags),patch.object(db,'_connection_pool',None),\
             patch.object(db.pooling,'MySQLConnectionPool') as pool,\
             patch('dev_database.get_connection') as local:
            connection = db.get_connection()
            local.assert_not_called()
            self.assertIs(connection,pool.return_value.get_connection.return_value)
            options = pool.call_args.kwargs
            self.assertEqual(options['port'],4000)
            self.assertFalse(options['autocommit'])
            self.assertFalse(options['ssl_disabled'])
            self.assertTrue(options['ssl_verify_cert'])
            self.assertTrue(options['ssl_verify_identity'])
            self.assertEqual(options['ssl_ca'],'/etc/ssl/certs/ca-certificates.crt')


if __name__=='__main__':
    unittest.main()
