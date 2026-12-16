"""Finanzas: desarrollo local o activación explícita de producción tras migrar."""
from datetime import date
from decimal import Decimal

from flask import Blueprint, abort, flash, g, jsonify, redirect, render_template, request, url_for

from auth_utils import csrf_protected
import finance_store as store
import finance_insights as insights
import finance_periods as periods
import finance_calendar
from finance_clock import today


def register_finance(app, login_required):
    bp = Blueprint('finance', __name__, url_prefix='/finanzas')

    @bp.before_request
    def require_finance():
        if not store.enabled():
            abort(404)

    @app.context_processor
    def finance_context():
        return dict(finance_enabled=store.enabled())

    app.add_template_filter(store.euro, 'euros')
    app.add_template_filter(lambda amount: format(Decimal(amount) / 100, '.2f'), 'euro_input')

    @bp.get('')
    @login_required
    def index():
        try:
            period = periods.resolve(request.args)
        except ValueError as exc:
            flash(str(exc),'error')
            period = periods.resolve({})
        month = request.args.get('presupuesto_mes') or period['month']
        try:
            periods.valid_month(month)
        except ValueError:
            month = period['month']
        tab = request.args.get('pestana','resumen')
        if tab not in periods.TABS:
            tab = 'resumen'
        query = dict(period['query'],presupuesto_mes=month)
        links = {name:url_for('finance.index',pestana=name,**query) for name in periods.TABS}
        data = store.overview(g.current_user['id'],month,period=period)
        return render_template('finanzas.html',finance=data,month=month,period=period,
                               active_tab=tab,tab_links=links,new_action=request.args.get('nuevo',''),today=today().isoformat())

    @bp.get('/categorias')
    @login_required
    def categories():
        store.profile(g.current_user['id'])
        conn = store.db.get_connection()
        try:
            rows = insights.categories(conn.cursor(dictionary=True),g.current_user['id'])
        finally:
            conn.close()
        if request.args.get('fragment') == '1':
            return render_template('_finance_categories.html',finance_categories=rows)
        return jsonify(categories=rows)

    @bp.get('/calendario')
    @login_required
    def calendar_events():
        try:
            start = periods.parse_date((request.args.get('start') or '').split('T')[0])
            end = periods.parse_date((request.args.get('end') or '').split('T')[0])
            return jsonify(finance_calendar.events(g.current_user['id'],start,end,request.args.get('tipo','all')))
        except ValueError as exc:
            return jsonify(error=str(exc)),400

    @bp.post('/accion/<action>')
    @bp.post('/accion/<action>/<int:item_id>')
    @login_required
    @csrf_protected
    def action(action, item_id=None):
        wants_json = request.accept_mimetypes.best == 'application/json'
        try:
            store.mutate(g.current_user['id'], action, request.form, item_id)
            if wants_json:
                if action in ('category','archive_category','restore_category'):
                    conn = store.db.get_connection()
                    try:
                        rows = insights.categories(conn.cursor(dictionary=True),g.current_user['id'])
                    finally:
                        conn.close()
                    return jsonify(ok=True,categories=rows)
                return jsonify(ok=True)
            flash('Finanzas actualizadas.', 'success')
        except ValueError as exc:
            if wants_json:
                return jsonify(error=str(exc)), 400
            flash(str(exc), 'error')
        values = {key:request.form[key] for key in ('periodo','anio','trimestre','desde','hasta') if key in request.form}
        values['mes'] = request.form.get('_view_mes') or request.form.get('mes') or today().strftime('%Y-%m')
        try:
            query = periods.resolve(values)['query']
        except ValueError:
            query = periods.resolve({})['query']
        tab = request.form.get('pestana','resumen')
        if tab not in periods.TABS:
            tab = 'resumen'
        return redirect(url_for('finance.index',pestana=tab,presupuesto_mes=request.form.get('mes') or query['mes'],**query))

    app.register_blueprint(bp)
