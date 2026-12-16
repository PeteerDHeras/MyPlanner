"""Revisión previa a Render. --database añade consultas SELECT a TiDB; no modifica nada."""
import argparse
import os
from pathlib import Path
import sys
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from dotenv import load_dotenv
from production_checks import queries


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--database',action='store_true',help='Consultar estructura de TiDB en modo lectura.')
    parser.add_argument('--export-sql',action='store_true',help='Generar el SQL de diagnóstico local sin conectar.')
    args = parser.parse_args()
    if args.export_sql:
        output = ROOT/'sql/comprobar_despliegue_tidb.sql'
        output.write_text('-- SOLO LECTURA. Selecciona myplanner_db en TiDB.\n-- Ejecutar antes y después de 004–008. FALTA indica objetos pendientes.\n-- No altera tablas ni datos. No es una migración.\n\nSELECT DATABASE() AS base_actual;\n\n'+';\n\n'.join(queries())+';\n',encoding='utf-8')
        print('Generado sql/comprobar_despliegue_tidb.sql')
        return 0
    load_dotenv(ROOT/'.env',override=False)
    errors = []
    if os.getenv('FLASK_ENV')!='production':
        errors.append('FLASK_ENV debe ser production.')
    if os.getenv('MYPLANNER_DEV')=='1':
        errors.append('MYPLANNER_DEV=1 usa SQLite: desactívalo en producción.')
    for key in ('SECRET_KEY','DB_HOST','DB_USER','DB_PASSWORD','DB_NAME'):
        if not os.getenv(key):
            errors.append('Falta '+key+'.')
    if os.getenv('FINANCE_ENABLED','0') not in ('0','1'):
        errors.append('FINANCE_ENABLED debe ser 0 o 1.')
    try:
        ZoneInfo(os.getenv('APP_TIMEZONE') or 'Europe/Madrid')
    except (ZoneInfoNotFoundError,ValueError):
        errors.append('APP_TIMEZONE no es una zona IANA disponible.')
    google = ('GOOGLE_CLIENT_ID','GOOGLE_CLIENT_SECRET','GOOGLE_REDIRECT_URI')
    if any(os.getenv(key) for key in google) and not all(os.getenv(key) for key in google):
        errors.append('La configuración de Google está incompleta.')
    if errors:
        print('\n'.join(errors))
        return 1
    print('Configuración de producción válida. No se muestran credenciales.')
    print('Finanzas: '+('activada explícitamente' if os.getenv('FINANCE_ENABLED')=='1' else 'desactivada'))
    if not args.database:
        print('No se ha conectado con TiDB. Para comprobar estructura: --database.')
        return 0
    import db
    conn = None
    missing = []
    try:
        conn = db.get_connection()
        cursor = conn.cursor(dictionary=True)
        for sql in queries():
            cursor.execute(sql)
            missing.extend(row for row in cursor.fetchall() if row['estado']!='OK')
    except Exception as exc:
        print(f'No se pudo verificar TiDB ({type(exc).__name__}). Revisa conexión, TLS y permisos en el servidor; no se han modificado datos.')
        return 1
    finally:
        if conn:
            conn.close()
    for row in missing:
        print(f'FALTA {row["migracion"]}: {row["objeto"]}')
    print(f'Estructura: {len(missing)} objetos pendientes.')
    return 1 if missing else 0


if __name__=='__main__':
    raise SystemExit(main())
