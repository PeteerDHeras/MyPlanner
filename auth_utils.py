"""Validación compartida de cuentas y protección de formularios de acceso."""

import secrets
from functools import wraps

import bcrypt
from email_validator import EmailNotValidError, validate_email
from flask import abort, request, session


def normalizar_email(value):
    try:
        result = validate_email(
            (value or '').strip(), check_deliverability=False, allow_smtputf8=False
        )
    except EmailNotValidError:
        raise ValueError('Introduce un email válido.') from None
    email = result.ascii_email.lower()
    if len(email) > 254:
        raise ValueError('El email es demasiado largo.')
    return email


def validar_nombre(value):
    nombre = ' '.join((value or '').split())
    if not 2 <= len(nombre) <= 80 or not nombre.isprintable():
        raise ValueError('El nombre debe tener entre 2 y 80 caracteres.')
    return nombre


def validar_password(value):
    if (len(value) < 8 or len(value.encode('utf-8')) > 72
            or not any(c.isupper() for c in value)
            or not any(c.islower() for c in value)
            or not any(c.isdigit() for c in value)):
        raise ValueError('Usa al menos 8 caracteres, una mayúscula, una minúscula y un número (máximo 72 bytes).')
    return value


def hash_password(value):
    validar_password(value)
    return bcrypt.hashpw(value.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')


_DUMMY_HASH = bcrypt.hashpw(b'NoEsUnaCuenta123', bcrypt.gensalt())


def comprobar_password(value, password_hash):
    encoded = (value or '').encode('utf-8')
    if len(encoded) > 72:
        return False
    try:
        valid = bcrypt.checkpw(encoded, password_hash.encode('utf-8') if password_hash else _DUMMY_HASH)
        return bool(password_hash) and valid
    except (ValueError, TypeError):
        return False


def csrf_token():
    if '_account_csrf' not in session:
        session['_account_csrf'] = secrets.token_urlsafe(32)
    return session['_account_csrf']


def csrf_protected(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if request.method == 'POST':
            expected = session.get('_account_csrf', '')
            supplied = request.form.get('csrf_token', '')
            if not expected or not secrets.compare_digest(expected.encode(), supplied.encode()):
                abort(400, description='El formulario ha caducado. Recarga la página e inténtalo de nuevo.')
        return view(*args, **kwargs)
    return wrapped
