"""Rutas de avatar y categorías, compartidas por dev y producción."""
import io
import os
from pathlib import Path

from flask import Blueprint, Response, flash, g, redirect, render_template, request, url_for, jsonify
from PIL import Image, ImageOps, UnidentifiedImageError

import db
import feature_store as store
from auth_utils import csrf_protected


def normalize_avatar(raw):
    if not raw or len(raw) > 3 * 1024 * 1024:
        raise ValueError('Elige una imagen JPG, PNG o WebP de hasta 3 MB.')
    try:
        with Image.open(io.BytesIO(raw), formats=['JPEG', 'PNG', 'WEBP']) as image:
            if image.width * image.height > 10_000_000:
                raise ValueError('La imagen es demasiado grande (máximo 10 megapíxeles).')
            image.load()
            image = ImageOps.exif_transpose(image)
            image = ImageOps.fit(image.convert('RGB'), (256, 256))
            output = io.BytesIO()
            image.save(output, format='WEBP', quality=85)
            return output.getvalue()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        raise ValueError('El archivo no es una imagen JPG, PNG o WebP válida.') from None


def register_features(app, login_required):
    bp = Blueprint('features', __name__)
    app.config['MAX_CONTENT_LENGTH'] = 4 * 1024 * 1024
    app.config['MYPLANNER_DEV'] = os.getenv('MYPLANNER_DEV') == '1'
    app.config['DEV_DATA_DIR'] = os.getenv('DEV_DATA_DIR', str(Path(app.root_path) / '.dev'))

    @app.context_processor
    def feature_context():
        user = getattr(g, 'current_user', None)
        return dict(planner_categories=store.categories(user['id']) if user else [], dev_mode=app.config['MYPLANNER_DEV'])

    @bp.route('/mi-avatar')
    @login_required
    def avatar_image():
        row = store.query('SELECT avatar_image FROM usuario WHERE id = %s', (g.current_user['id'],))
        if not row or not row['avatar_image']:
            return '', 404
        return Response(row['avatar_image'], mimetype='image/webp', headers={'Cache-Control': 'private, max-age=86400', 'X-Content-Type-Options': 'nosniff'})

    @bp.route('/ajustes/avatar', methods=['POST'])
    @login_required
    @csrf_protected
    def avatar_update():
        try:
            if request.form.get('action') == 'restore':
                store.save_avatar(g.current_user['id'], None)
            else:
                image = request.files.get('avatar')
                store.save_avatar(g.current_user['id'], normalize_avatar(image.read(3 * 1024 * 1024 + 1) if image else b''))
            flash('Avatar actualizado.', 'success')
        except ValueError as exc:
            flash(str(exc), 'error')
        return redirect(url_for('ajustes_usuario', _anchor='avatar-settings'))

    @bp.route('/categorias')
    @login_required
    def categories_page():
        if request.args.get('fragment') == '1':
            return render_template('_category_settings.html')
        return redirect(url_for('dashboard', categorias='1', _anchor='calendar'))

    @bp.route('/api/categorias')
    @login_required
    def category_list():
        return store.categories(g.current_user['id'])

    @bp.route('/ajustes/categorias', methods=['POST'])
    @login_required
    @csrf_protected
    def category_create():
        return category_mutation()

    @bp.route('/ajustes/categorias/<int:item_id>', methods=['POST'])
    @login_required
    @csrf_protected
    def category_edit(item_id):
        return category_mutation(item_id)

    def category_mutation(item_id=None):
        wants_json = request.accept_mimetypes.best == 'application/json'
        try:
            if request.form.get('action') == 'delete' and item_id:
                store.delete_category(g.current_user['id'], item_id)
            else:
                store.save_category(g.current_user['id'], request.form.get('nombre'), request.form.get('color'), item_id)
            if wants_json:
                return jsonify(categories=store.categories(g.current_user['id']), message='Categorías actualizadas.')
            flash('Categorías actualizadas.', 'success')
        except (ValueError, db.mysql.connector.IntegrityError) as exc:
            message = str(exc) if isinstance(exc, ValueError) else 'Ya existe una categoría con ese nombre.'
            if wants_json:
                return jsonify(error=message), 400
            flash(message, 'error')
        return redirect(url_for('features.categories_page'))

    app.register_blueprint(bp)
