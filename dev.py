"""Arranque local aislado: python dev.py. Nunca conecta con TiDB."""
import os
import secrets
from pathlib import Path
from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parent
os.chdir(ROOT)
settings = ROOT / '.env.dev'
if not settings.exists():
    settings.write_text('SECRET_KEY=' + secrets.token_hex(32) + '\nPORT=5100\nGOOGLE_CLIENT_ID=\nGOOGLE_CLIENT_SECRET=\n', encoding='utf-8')
os.environ.update({key: value for key, value in dotenv_values(settings).items() if value is not None})
port = int(os.getenv('PORT', '5100'))
os.environ.update(MYPLANNER_DEV='1', FLASK_ENV='development',
                  DEV_DATA_DIR=str(ROOT / '.dev'), APP_BASE_URL=f'http://127.0.0.1:{port}')
# No heredar OAuth de producción si no se ha configurado expresamente en .env.dev.
local_config = dotenv_values(settings)
for key in ('GOOGLE_CLIENT_ID', 'GOOGLE_CLIENT_SECRET'):
    os.environ[key] = local_config.get(key) or ''
os.environ['GOOGLE_REDIRECT_URI'] = f'http://127.0.0.1:{port}/auth/google/callback'

from dev_database import initialize
initialize(os.environ['DEV_DATA_DIR'])
from app import app
if __name__ == '__main__':
    print(f'DEV LOCAL: http://127.0.0.1:{port} | SQLite: .dev/myplanner.sqlite')
    app.run(host='127.0.0.1', port=port, debug=True, use_reloader=True)
