"""Fecha financiera coherente entre Windows local y Render, sin depender de UTC del host."""
import os
from datetime import datetime
from zoneinfo import ZoneInfo


def today():
    return datetime.now(ZoneInfo(os.getenv('APP_TIMEZONE') or 'Europe/Madrid')).date()
