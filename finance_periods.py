"""Periodos de consulta financiera; las fechas finales visibles son inclusivas."""
import re
from datetime import date, timedelta

from finance_insights import month_bounds, shift_month
from finance_clock import today as finance_today

TABS = ('resumen','movimientos','calendario','suscripciones','presupuestos','ahorros')
KINDS = ('mes','trimestre','ano','ultimos90','personalizado')
MONTHS = ('Enero','Febrero','Marzo','Abril','Mayo','Junio','Julio','Agosto','Septiembre','Octubre','Noviembre','Diciembre')


def valid_month(value):
    start,end = month_bounds(value)
    if not 1900 <= start.year <= 9998:
        raise ValueError('Elige un mes entre 1900 y 9998.')
    return start,end


def parse_date(value):
    if not re.fullmatch(r'\d{4}-\d{2}-\d{2}',value or ''):
        raise ValueError('Introduce fechas válidas para el periodo.')
    try:
        result = date.fromisoformat(value)
    except ValueError:
        raise ValueError('Introduce fechas válidas para el periodo.') from None
    if not 1900 <= result.year <= 9998:
        raise ValueError('Las fechas deben estar entre 1900 y 9998.')
    return result


def resolve(values, today=None):
    today = today or finance_today()
    kind = values.get('periodo','mes')
    if kind not in KINDS:
        raise ValueError('Selecciona un periodo válido.')
    month = values.get('mes') or today.strftime('%Y-%m')
    # Los controles de otros modos conservan sus valores, sin bloquear el modo activo.
    try:
        month_start,month_end = valid_month(month)
    except ValueError:
        if kind=='mes':
            raise
        month = today.strftime('%Y-%m')
        month_start,month_end = valid_month(month)
    try:
        year = int(values.get('anio') or month_start.year)
        quarter = int(values.get('trimestre') or (month_start.month-1)//3+1)
        if not 1900 <= year <= 9998 or not 1 <= quarter <= 4:
            raise ValueError()
    except (ValueError,TypeError):
        if kind in ('ano','trimestre'):
            raise ValueError('Elige un año y un trimestre válidos.') from None
        year,quarter = month_start.year,(month_start.month-1)//3+1
    since = values.get('desde') or month_start.isoformat()
    until = values.get('hasta') or (month_end-timedelta(days=1)).isoformat()
    if kind=='mes':
        start,end = month_start,month_end
        label = f'{MONTHS[start.month-1]} de {start.year}'
    elif kind=='ano':
        start,end = date(year,1,1),date(year+1,1,1)
        label = f'Año {year}'
    elif kind=='trimestre':
        start = date(year,(quarter-1)*3+1,1)
        end = shift_month(start,3)
        label = f'{quarter}.º trimestre de {year}'
    elif kind=='ultimos90':
        start,end = today-timedelta(days=89),today+timedelta(days=1)
        label = 'Últimos 90 días'
    else:
        start,last = parse_date(since),parse_date(until)
        end = last+timedelta(days=1)
        if end<=start or (end-start).days>732:
            raise ValueError('Elige un rango ordenado de hasta dos años (732 días).')
        label = f'{start:%d/%m/%Y} – {last:%d/%m/%Y}'
    query = dict(periodo=kind,mes=month,anio=str(year),trimestre=str(quarter),desde=since,hasta=until)
    return dict(kind=kind,start=start,end=end,label=label,month=month,year=year,quarter=quarter,
                since=since,until=until,last_label=(end-timedelta(days=1)).strftime('%d/%m/%Y'),query=query)
