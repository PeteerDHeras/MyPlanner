from datetime import datetime, timedelta
import mysql.connector
from mysql.connector import pooling
import re
import os
from dotenv import load_dotenv
from functools import wraps
import time

# Cargar variables de entorno
load_dotenv()

# Pool de conexiones global
_connection_pool = None

# Sistema de caché simple
_cache = {}
_cache_timestamps = {}
CACHE_DURATION = 30  # segundos


# ----------- FUNCIONES DE VALIDACIÓN Y SEGURIDAD -------------------

def validar_input_texto(texto, max_length=100, allow_blank=False):
    """Validador simplificado.

    Se basa en:
    - Tipo string
    - Longitud máxima
    - Opcional permitir vacío
    - No intenta reconocer patrones SQL (porque usamos consultas parametrizadas).

    Esto reduce falsos positivos y hace más sencillo el flujo.
    """
    if texto is None:
        return allow_blank
    if not isinstance(texto, str):
        return False
    if not texto.strip():
        return allow_blank
    if len(texto) > max_length:
        return False
    return True


# Conexión a la base de datos

def get_connection():
    """
    Obtiene una conexión del pool de conexiones.
    Usa variables de entorno para las credenciales.
    Compatible con Aiven MySQL con SSL/TLS.
    """
    if os.getenv('MYPLANNER_DEV') == '1':
        from dev_database import get_connection as local_connection
        return local_connection()

    global _connection_pool
    
    # Crear pool si no existe
    if _connection_pool is None:
        db_host = os.getenv('DB_HOST', 'localhost')
        db_port = int(os.getenv('DB_PORT', 3306))
        db_user = os.getenv('DB_USER', 'pdelasheras')
        db_password = os.getenv('DB_PASSWORD', 'pdelasheras')
        db_name = os.getenv('DB_NAME', 'myplanner_db')
        
        connection_config = {
            'pool_name': 'myplanner_pool',
            'pool_size': 5,  # 5 conexiones en el pool
            'pool_reset_session': True,
            'host': db_host,
            'port': db_port,
            'user': db_user,
            'password': db_password,
            'database': db_name,
            'autocommit': False,
            'connection_timeout': 10
        }
        
        # Configuración SSL para TiDB Cloud
        if db_host.endswith('tidbcloud.com'):
            connection_config.update({
                'ssl_disabled': False,
                'ssl_ca': os.getenv('DB_SSL_CA') or '/etc/ssl/certs/ca-certificates.crt',
                'ssl_verify_cert': True,
                'ssl_verify_identity': True
            })
        
        _connection_pool = pooling.MySQLConnectionPool(**connection_config)
    
    # Obtener conexión del pool
    return _connection_pool.get_connection()


# ----------- SISTEMA DE CACHÉ -------------------

def cache_with_expiry(duration=CACHE_DURATION):
    """
    Decorador para cachear resultados de funciones con expiración.
    Útil para consultas frecuentes que no cambian constantemente.
    """
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            # Crear clave única basada en función y argumentos
            cache_key = f"{func.__name__}:{args}:{kwargs}"
            
            # Verificar si existe en caché y no ha expirado
            if cache_key in _cache:
                timestamp = _cache_timestamps.get(cache_key, 0)
                if time.time() - timestamp < duration:
                    print(f"[CACHE HIT] {func.__name__}")
                    return _cache[cache_key]
            
            # Si no está en caché o expiró, ejecutar función
            print(f"[CACHE MISS] {func.__name__} - Consultando BD")
            result = func(*args, **kwargs)
            
            # Guardar en caché
            _cache[cache_key] = result
            _cache_timestamps[cache_key] = time.time()
            
            return result
        return wrapper
    return decorator


def invalidate_cache(pattern=None):
    """
    Invalida el caché. Si se proporciona un patrón, solo invalida las claves que lo contengan.
    Si no se proporciona patrón, limpia todo el caché.
    """
    global _cache, _cache_timestamps
    if pattern is None:
        _cache.clear()
        _cache_timestamps.clear()
        print("[CACHE] Caché completamente limpiado")
    else:
        keys_to_remove = [k for k in _cache.keys() if pattern in k]
        for key in keys_to_remove:
            _cache.pop(key, None)
            _cache_timestamps.pop(key, None)
        print(f"[CACHE] Invalidadas {len(keys_to_remove)} entradas con patrón '{pattern}'")


# ----------- FUNCIONES PARA GESTIONAR USUARIOS -------------------

def obtener_usuario_por_nombre(nombre):
    """Busca por la clave interna estable; el nombre visible se guarda aparte."""
    if not nombre or not validar_input_texto(nombre, 50):
        return None
    conn = get_connection()
    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT id, usuario, nombre, email, google_sub, rol, password, avatar_google_url, avatar_version FROM usuario WHERE usuario = %s", (nombre,))
        return cursor.fetchone()
    finally:
        conn.close()


def obtener_usuario_por_email(email):
    from auth_utils import normalizar_email
    email = normalizar_email(email)
    conn = get_connection()
    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT id, usuario, nombre, email, google_sub, rol, password, avatar_google_url, avatar_version FROM usuario WHERE email = %s", (email,))
        return cursor.fetchone()
    finally:
        conn.close()


def registrar_usuario(email, nombre, password):
    from auth_utils import normalizar_email, validar_nombre, hash_password
    import secrets
    email = normalizar_email(email)
    nombre = validar_nombre(nombre)
    password_hash = hash_password(password)
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO usuario (usuario, nombre, email, password, rol) VALUES (%s, %s, %s, %s, %s)",
            ('u_' + secrets.token_hex(16), nombre, email, password_hash, 1))
        conn.commit()
    except mysql.connector.IntegrityError:
        conn.rollback()
        raise ValueError('Ya existe una cuenta con ese email. Inicia sesión con tu método habitual.') from None
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def obtener_o_crear_usuario_google(sub, email, nombre, vincular_usuario_id=None):
    """Identifica por sub. Solo vincula una cuenta local tras autenticarla."""
    from auth_utils import normalizar_email, validar_nombre
    import secrets
    if not isinstance(sub, str) or not sub or len(sub) > 255:
        raise ValueError('Google no ha devuelto una identidad válida.')
    email = normalizar_email(email)
    nombre = validar_nombre(nombre)
    conn = get_connection()
    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT id, usuario, nombre, email, google_sub, rol, password, avatar_google_url, avatar_version FROM usuario WHERE google_sub = %s FOR UPDATE", (sub,))
        user = cursor.fetchone()
        if user:
            if vincular_usuario_id is not None and user['id'] != vincular_usuario_id:
                raise ValueError('Esta cuenta de Google ya está vinculada a otra cuenta.')
            if user['email'] != email:
                cursor.execute("UPDATE usuario SET email = %s WHERE id = %s", (email, user['id']))
                user['email'] = email
        else:
            cursor.execute("SELECT id, usuario, nombre, email, google_sub, rol, password, avatar_google_url, avatar_version FROM usuario WHERE email = %s FOR UPDATE", (email,))
            user = cursor.fetchone()
            if user:
                if user['id'] != vincular_usuario_id or user.get('google_sub'):
                    raise ValueError('Ya existe una cuenta con ese email. Inicia sesión con contraseña y vincula Google desde Ajustes.')
                cursor.execute("UPDATE usuario SET google_sub = %s WHERE id = %s", (sub, user['id']))
                user['google_sub'] = sub
            else:
                if vincular_usuario_id is not None:
                    raise ValueError('Elige la cuenta de Google con el mismo email que tu cuenta de MyPlanner.')
                key = 'u_' + secrets.token_hex(16)
                cursor.execute("INSERT INTO usuario (usuario, nombre, email, google_sub, password, rol) VALUES (%s, %s, %s, %s, NULL, %s)", (key, nombre, email, sub, 1))
                user = dict(id=cursor.lastrowid, usuario=key, nombre=nombre, email=email, google_sub=sub, password=None, rol=1)
        conn.commit()
        return user
    except mysql.connector.IntegrityError:
        conn.rollback()
        raise ValueError('El email o la cuenta de Google ya están en uso. Inicia sesión de nuevo.') from None
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def actualizar_nombre_usuario(usuario_id, nombre):
    from auth_utils import validar_nombre
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("UPDATE usuario SET nombre = %s WHERE id = %s", (validar_nombre(nombre), usuario_id))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def actualizar_password_usuario(usuario_id, password):
    from auth_utils import hash_password
    password_hash = hash_password(password)
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("UPDATE usuario SET password = %s WHERE id = %s", (password_hash, usuario_id))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


#--------------------- FUNCIONES PARA GESTIONAR EVENTOS ------------------------------

# CREAR EVENTO
def crear_evento(nombre, fecha_evento, hora_evento, creador_id, fecha_fin=None, hora_fin=None, descripcion=None, categoria_id=None, todo_el_dia=False, repeticion=None):
    if todo_el_dia:
        hora_evento, hora_fin = '00:00', '23:59'
        fecha_fin = fecha_fin or fecha_evento
    # VALIDAR DATOS ANTES DE CONECTAR
    from utils import validar_texto_seguro, validar_fecha_formato, validar_hora_formato, validar_id
    
    if not validar_texto_seguro(nombre, 100, required=True):
        raise ValueError("Nombre de evento inválido")
    
    if not validar_fecha_formato(fecha_evento):
        raise ValueError("Fecha de evento inválida")
    
    if not validar_hora_formato(hora_evento):
        raise ValueError("Hora de evento inválida")
    
    if not validar_id(creador_id):
        raise ValueError("ID de creador inválido")
    
    if descripcion and not validar_texto_seguro(descripcion, 500, required=False):
        raise ValueError("Descripción inválida")
    
    if fecha_fin and not validar_fecha_formato(fecha_fin):
        raise ValueError("Fecha fin inválida")
    
    if hora_fin and not validar_hora_formato(hora_fin):
        raise ValueError("Hora fin inválida")
    
    from utils import validar_rango_evento
    if not validar_rango_evento(fecha_evento, hora_evento, fecha_fin, hora_fin):
        raise ValueError('El final debe ser posterior al inicio del evento.')

    if repeticion is not None:
        from recurrence import create_series
        return create_series(creador_id, dict(nombre=nombre, descripcion=descripcion,
            fecha_evento=fecha_evento, hora_evento=hora_evento, fecha_fin=fecha_fin,
            hora_fin=hora_fin, categoria_id=categoria_id, todo_el_dia=todo_el_dia), repeticion)

    conn = get_connection()
    try:
        cursor = conn.cursor()
        # fecha_creacion ahora es TIMESTAMP con DEFAULT CURRENT_TIMESTAMP
        query = """
            INSERT INTO eventos (nombre, descripcion, fecha_evento, hora_evento, creador_evento, fecha_fin, hora_fin, categoria_id, todo_el_dia)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        """
        cursor.execute(query, (nombre, descripcion, fecha_evento, hora_evento, creador_id, fecha_fin, hora_fin, categoria_id, int(todo_el_dia)))
        conn.commit()
        # Invalidar caché de eventos
        invalidate_cache('obtener_eventos')
        return cursor.lastrowid
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        conn.close()

# MODIFICAR EVENTO
def modificar_evento(evento_id, nombre, fecha_evento, hora_evento, fecha_fin=None, hora_fin=None, descripcion=None, categoria_id=None, todo_el_dia=False, scope='one'):
    if todo_el_dia:
        hora_evento, hora_fin = '00:00', '23:59'
        fecha_fin = fecha_fin or fecha_evento
    # VALIDAR DATOS ANTES DE CONECTAR
    from utils import validar_texto_seguro, validar_fecha_formato, validar_hora_formato, validar_id
    
    if not validar_id(evento_id):
        raise ValueError("ID de evento inválido")
    
    if not validar_texto_seguro(nombre, 100, required=True):
        raise ValueError("Nombre de evento inválido")
    
    if not validar_fecha_formato(fecha_evento):
        raise ValueError("Fecha de evento inválida")
    
    if not validar_hora_formato(hora_evento):
        raise ValueError("Hora de evento inválida")
    
    if descripcion and not validar_texto_seguro(descripcion, 500, required=False):
        raise ValueError("Descripción inválida")
    
    if fecha_fin and not validar_fecha_formato(fecha_fin):
        raise ValueError("Fecha fin inválida")
    
    if hora_fin and not validar_hora_formato(hora_fin):
        raise ValueError("Hora fin inválida")
    
    from utils import validar_rango_evento
    if not validar_rango_evento(fecha_evento, hora_evento, fecha_fin, hora_fin):
        raise ValueError('El final debe ser posterior al inicio del evento.')

    from recurrence import checked_scope, update_future
    if checked_scope(scope) == 'future':
        return update_future(evento_id, dict(nombre=nombre, descripcion=descripcion,
            fecha_evento=fecha_evento, hora_evento=hora_evento, fecha_fin=fecha_fin,
            hora_fin=hora_fin, categoria_id=categoria_id, todo_el_dia=todo_el_dia))
    conn = get_connection()
    try:
        cursor = conn.cursor()
        query = """
            UPDATE eventos
            SET nombre=%s, fecha_evento=%s, hora_evento=%s, fecha_fin=%s, hora_fin=%s, descripcion=%s, categoria_id=%s, todo_el_dia=%s
            WHERE id=%s
        """
        cursor.execute(query, (nombre, fecha_evento, hora_evento, fecha_fin, hora_fin, descripcion, categoria_id, int(todo_el_dia), evento_id))
        conn.commit()
        # Invalidar caché de eventos
        invalidate_cache('obtener_eventos')
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        conn.close()


# ELIMINAR EVENTO
def eliminar_evento(evento_id, scope='one'):
    # VALIDAR ID ANTES DE CONECTAR
    from utils import validar_id
    
    if not validar_id(evento_id):
        raise ValueError("ID de evento inválido")
    
    from recurrence import delete_event
    return delete_event(evento_id, scope)

# OBTENER EVENTOS
@cache_with_expiry(duration=30)
def obtener_eventos(usuario_id=None):
    from recurrence import ensure_occurrences
    ensure_occurrences(usuario_id)
    from finance_store import ensure_calendar
    ensure_calendar(usuario_id)
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    sql = """SELECT e.*, COALESCE(c.nombre, 'Sin especificar') AS categoria_nombre,
        COALESCE(c.color, d.color, '#5497f0') AS categoria_color
        FROM eventos e
        LEFT JOIN categorias_evento c ON c.id = e.categoria_id AND c.usuario_id = e.creador_evento
        LEFT JOIN categorias_evento d ON d.usuario_id = e.creador_evento AND d.es_default = 1"""
    if usuario_id:
        cursor.execute(sql + " WHERE e.creador_evento = %s ORDER BY e.fecha_evento, e.hora_evento", (usuario_id,))
    else:
        cursor.execute(sql + " ORDER BY e.fecha_evento, e.hora_evento")
    eventos = cursor.fetchall()
    conn.close()
    return eventos

# ----------- FUNCIONES PARA GESTIONAR TAREAS ------------------------ 

# Modificar CREAR TAREA para incluir estado
def crear_tarea(nombre, descripcion, fecha_limite, prioridad, creador_id, estado=0, hora_evento=None):
    # VALIDAR DATOS ANTES DE CONECTAR
    from utils import validar_texto_seguro, validar_fecha_formato, validar_id, validar_prioridad, validar_estado, validar_hora_formato
    
    if not validar_texto_seguro(nombre, 100, required=True):
        raise ValueError("Nombre de tarea inválido")
    
    if descripcion and not validar_texto_seguro(descripcion, 500, required=False):
        raise ValueError("Descripción inválida")
    
    if not validar_fecha_formato(fecha_limite):
        raise ValueError("Fecha límite inválida")
    
    if not validar_prioridad(prioridad):
        raise ValueError("Prioridad inválida (debe ser 1, 2 o 3)")
    
    if not validar_id(creador_id):
        raise ValueError("ID de creador inválido")
    
    if not validar_estado(estado):
        raise ValueError("Estado inválido (debe ser 0 o 1)")
    
    if hora_evento and not validar_hora_formato(hora_evento):
        raise ValueError("Hora inválida")
    
    conn = get_connection()
    try:
        cursor = conn.cursor()
        # fecha_creacion ahora es TIMESTAMP con DEFAULT CURRENT_TIMESTAMP
        query = """
            INSERT INTO tareas (nombre, descripcion, fecha_limite, hora_evento, prioridad, creador_tarea, estado)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
        """
        cursor.execute(query, (nombre, descripcion, fecha_limite, hora_evento, prioridad, creador_id, estado))
        conn.commit()
        # Invalidar caché de tareas
        invalidate_cache('obtener_tareas')
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        conn.close()

# Modificar MODIFICAR TAREA para incluir estado
def modificar_tarea(tarea_id, nombre, descripcion, fecha_limite, prioridad, estado, hora_evento=None):
    # VALIDAR DATOS ANTES DE CONECTAR
    from utils import validar_texto_seguro, validar_fecha_formato, validar_id, validar_prioridad, validar_estado, validar_hora_formato
    
    if not validar_id(tarea_id):
        raise ValueError("ID de tarea inválido")
    
    if not validar_texto_seguro(nombre, 100, required=True):
        raise ValueError("Nombre de tarea inválido")
    
    if descripcion and not validar_texto_seguro(descripcion, 500, required=False):
        raise ValueError("Descripción inválida")
    
    if not validar_fecha_formato(fecha_limite):
        raise ValueError("Fecha límite inválida")
    
    if not validar_prioridad(prioridad):
        raise ValueError("Prioridad inválida (debe ser 1, 2 o 3)")
    
    if not validar_estado(estado):
        raise ValueError("Estado inválido (debe ser 0 o 1)")
    
    if hora_evento and not validar_hora_formato(hora_evento):
        raise ValueError("Hora inválida")
    
    conn = get_connection()
    try:
        cursor = conn.cursor()
        query = """
            UPDATE tareas
            SET nombre=%s, descripcion=%s, fecha_limite=%s, hora_evento=%s, prioridad=%s, estado=%s
            WHERE id=%s
        """
        cursor.execute(query, (nombre, descripcion, fecha_limite, hora_evento, prioridad, estado, tarea_id))
        conn.commit()
        # Invalidar caché de tareas
        invalidate_cache('obtener_tareas')
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        conn.close()

# ELIMINAR TAREA
def eliminar_tarea(tarea_id):
    # VALIDAR ID ANTES DE CONECTAR
    from utils import validar_id
    
    if not validar_id(tarea_id):
        raise ValueError("ID de tarea inválido")
    
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM tareas WHERE id=%s", (tarea_id,))
        conn.commit()
        # Invalidar caché de tareas
        invalidate_cache('obtener_tareas')
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        conn.close()

def actualizar_estado_tarea(tarea_id, estado):
    # VALIDAR DATOS ANTES DE CONECTAR
    from utils import validar_id, validar_estado
    
    if not validar_id(tarea_id):
        raise ValueError("ID de tarea inválido")
    
    if not validar_estado(estado):
        raise ValueError("Estado inválido (debe ser 0 o 1)")
    
    conn = get_connection()
    try:
        cursor = conn.cursor()
        query = "UPDATE tareas SET estado=%s WHERE id=%s"
        cursor.execute(query, (estado, tarea_id))
        conn.commit()
        # Invalidar caché de tareas
        invalidate_cache('obtener_tareas')
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        conn.close()

# OBTENER TAREAS
@cache_with_expiry(duration=30)
def obtener_tareas(usuario_id=None):
    conexion = get_connection()
    with conexion.cursor(dictionary=True) as cursor:
        if usuario_id:
            cursor.execute("SELECT * FROM tareas WHERE creador_tarea = %s", (usuario_id,))
        else:
            cursor.execute("SELECT * FROM tareas")
        tareas = cursor.fetchall()
        for t in tareas:
            estado_val = t.get('estado', 0)
            try:
                estado_int = int(estado_val)
            except (TypeError, ValueError):
                estado_int = 0
            t['estado'] = estado_int  # asegurar tipo
            t['estado_str'] = 'Pendiente' if estado_int == 0 else 'Completada'
    conexion.close()
    return tareas

# OBTENER RESUMEN SEMANA
def obtener_resumen_semana(usuario_id=None):
    """Devuelve el número total de tareas y las completadas en la semana actual del usuario."""
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)

    hoy = datetime.now().date()
    inicio_semana = hoy - timedelta(days=hoy.weekday())       # Lunes
    fin_semana = inicio_semana + timedelta(days=6)            # Domingo

    if usuario_id:
        query_total = """
            SELECT COUNT(*) AS total
            FROM tareas
            WHERE fecha_limite BETWEEN %s AND %s AND creador_tarea = %s
        """
        query_completadas = """
            SELECT COUNT(*) AS completadas
            FROM tareas
            WHERE estado = 1 AND fecha_limite BETWEEN %s AND %s AND creador_tarea = %s
        """
        cursor.execute(query_total, (inicio_semana, fin_semana, usuario_id))
        total = cursor.fetchone()['total']

        cursor.execute(query_completadas, (inicio_semana, fin_semana, usuario_id))
        completadas = cursor.fetchone()['completadas']
    else:
        query_total = """
            SELECT COUNT(*) AS total
            FROM tareas
            WHERE fecha_limite BETWEEN %s AND %s
        """
        query_completadas = """
            SELECT COUNT(*) AS completadas
            FROM tareas
            WHERE estado = 1 AND fecha_limite BETWEEN %s AND %s
        """
        cursor.execute(query_total, (inicio_semana, fin_semana))
        total = cursor.fetchone()['total']

        cursor.execute(query_completadas, (inicio_semana, fin_semana))
        completadas = cursor.fetchone()['completadas']

    conn.close()
    return completadas, total

# OBTENER EVENTOS DE MAÑANA
def obtener_eventos_manana(usuario_id=None):
    """Devuelve el número de eventos del día siguiente del usuario."""
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)

    hoy = datetime.now().date()
    manana = hoy + timedelta(days=1)

    if usuario_id:
        query = "SELECT COUNT(*) AS eventos FROM eventos WHERE fecha_evento = %s AND creador_evento = %s"
        cursor.execute(query, (manana, usuario_id))
    else:
        query = "SELECT COUNT(*) AS eventos FROM eventos WHERE fecha_evento = %s"
        cursor.execute(query, (manana,))
    
    cantidad = cursor.fetchone()['eventos']

    conn.close()
    return cantidad

# OBTENER EVENTOS DE LA SEMANA
def obtener_eventos_semana(usuario_id=None):
    """Devuelve el número de eventos de la semana actual del usuario."""
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)

    hoy = datetime.now().date()
    inicio_semana = hoy - timedelta(days=hoy.weekday())       # Lunes
    fin_semana = inicio_semana + timedelta(days=6)            # Domingo

    if usuario_id:
        query = "SELECT COUNT(*) AS eventos FROM eventos WHERE fecha_evento BETWEEN %s AND %s AND creador_evento = %s"
        cursor.execute(query, (inicio_semana, fin_semana, usuario_id))
    else:
        query = "SELECT COUNT(*) AS eventos FROM eventos WHERE fecha_evento BETWEEN %s AND %s"
        cursor.execute(query, (inicio_semana, fin_semana))
    
    cantidad = cursor.fetchone()['eventos']

    conn.close()
    return cantidad

def obtener_usuarios():
    """Devuelve la lista de usuarios (id, nombre y rol) para el admin."""
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT id, usuario, nombre, email, rol FROM usuario ORDER BY nombre ASC")
    usuarios = cursor.fetchall()
    conn.close()
    return usuarios

def limpiar_datos_antiguos(dias=3):
    """
    Elimina eventos y tareas que hayan pasado hace más de X días.
    Por defecto elimina los que tengan más de 3 días de antigüedad.
    
    Args:
        dias (int): Número de días después de los cuales se eliminan los datos antiguos
    
    Returns:
        tuple: (eventos_eliminados, tareas_eliminadas)
    """
    conn = get_connection()
    try:
        cursor = conn.cursor()
        
        # Calcular fecha límite (hace X días)
        fecha_limite = datetime.now().date() - timedelta(days=dias)
        
        # Eliminar eventos antiguos (basado en fecha_evento)
        query_eventos = """
            DELETE FROM eventos 
            WHERE fecha_evento < %s
        """
        cursor.execute(query_eventos, (fecha_limite,))
        eventos_eliminados = cursor.rowcount
        # La limpieza de históricos también acota las reglas para que no reaparezcan.
        cursor.execute('UPDATE series_eventos SET fecha_inicio = %s WHERE fecha_inicio < %s', (fecha_limite, fecha_limite))
        
        # Eliminar tareas antiguas (basado en fecha_limite)
        query_tareas = """
            DELETE FROM tareas 
            WHERE fecha_limite < %s
        """
        cursor.execute(query_tareas, (fecha_limite,))
        tareas_eliminadas = cursor.rowcount
        
        conn.commit()
        
        return eventos_eliminados, tareas_eliminadas
        
    except Exception as e:
        conn.rollback()
        print(f"Error al limpiar datos antiguos: {e}")
        return 0, 0
    finally:
        conn.close()

def registrar_auditoria(usuario, accion, tipo, objeto_id):
    """Registra una acción en la tabla auditoria. DESHABILITADA - tabla no existe."""
    # TODO: Crear tabla auditoria en la base de datos
    pass
    # conn = get_connection()
    # cursor = conn.cursor()
    # query = "INSERT INTO auditoria (usuario, accion, tipo, objeto_id, fecha) VALUES (%s, %s, %s, %s, NOW())"
    # cursor.execute(query, (usuario, accion, tipo, objeto_id))
    # conn.commit()
    # conn.close()

def obtener_auditoria():
    """Devuelve las últimas acciones registradas en auditoria. DESHABILITADA - tabla no existe."""
    # TODO: Crear tabla auditoria en la base de datos
    return []
    # conn = get_connection()
    # cursor = conn.cursor(dictionary=True)
    # cursor.execute("SELECT * FROM auditoria ORDER BY fecha DESC LIMIT 50")
    # registros = cursor.fetchall()
    # conn.close()
    # return registros

