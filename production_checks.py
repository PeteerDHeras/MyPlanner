"""Comprobaciones de estructura para 004–010. Solo consultas de metadatos."""
SCHEMA = {
 '004':{'usuario':('avatar_google_url','avatar_image','avatar_version'),
        'categorias_evento':('id','usuario_id','nombre','color','es_default'),'eventos':('categoria_id','todo_el_dia')},
 '005':{'series_eventos':('id','usuario_id','nombre','descripcion','fecha_inicio','dias_semana','repetir_hasta','hora_evento','hora_fin','duracion_dias','categoria_id','todo_el_dia'),
        'series_omisiones':('serie_id','fecha'),'eventos':('serie_id','fecha_serie')},
 '006':{'finance_profiles':('usuario_id','saldo_inicial','gasto_categoria_id'),
        'finance_entries':('id','usuario_id','tipo','concepto','importe','fecha','categoria','notas'),
        'finance_subscriptions':('id','usuario_id','nombre','importe','frecuencia','primera_fecha','fecha_fin','calendario','activa'),
        'finance_dues':('id','suscripcion_id','fecha','importe','concepto','evento_id','movimiento_id'),
        'finance_goals':('id','usuario_id','nombre','objetivo','archivada'),
        'finance_savings':('id','objetivo_id','importe','fecha')},
 '007':{'finance_categories':('id','usuario_id','tipo','nombre','color','archivada'),
        'finance_budgets':('id','usuario_id','categoria_financiera_id','mes','limite'),
        'finance_profiles':('categorias_migradas','configurada'),
        **{table:('categoria_financiera_id',) for table in ('finance_entries','finance_subscriptions','finance_dues')}},
 '008':{'finance_profiles':('ingreso_categoria_id',),'finance_subscriptions':('tipo',),'finance_dues':('tipo',)},
 '009':{'finance_entries':('estado',)},
 '010':{'finance_subscriptions':('eliminada',),'finance_dues':('estado','importe_real','fecha_real')}
}
INDEXES = [('004','eventos','ix_evento_categoria'),('005','eventos','uq_evento_serie_fecha'),
 ('006','finance_entries','ix_finance_entries_owner_date'),('006','finance_subscriptions','ix_finance_subscription_usuario'),
 ('006','finance_goals','ix_finance_goal_usuario'),('006','finance_savings','ix_finance_saving_objetivo'),
 ('006','finance_dues','uq_finance_due_subscription_date'),('007','finance_categories','uq_finance_category_name'),
 ('007','finance_budgets','uq_finance_budget_month')]
RELATIONS = [('004','categorias_evento','usuario_id','usuario'),('005','series_eventos','usuario_id','usuario'),
 ('005','series_omisiones','serie_id','series_eventos'),
 ('006','finance_profiles','usuario_id','usuario'),('006','finance_profiles','gasto_categoria_id','categorias_evento'),
 ('006','finance_entries','usuario_id','usuario'),('006','finance_subscriptions','usuario_id','usuario'),
 ('006','finance_dues','suscripcion_id','finance_subscriptions'),('006','finance_dues','evento_id','eventos'),
 ('006','finance_dues','movimiento_id','finance_entries'),('006','finance_goals','usuario_id','usuario'),
 ('006','finance_savings','objetivo_id','finance_goals'),('007','finance_categories','usuario_id','usuario'),
 ('007','finance_budgets','usuario_id','usuario'),('007','finance_budgets','categoria_financiera_id','finance_categories'),
 *[('007',table,'categoria_financiera_id','finance_categories') for table in ('finance_entries','finance_subscriptions','finance_dues')],
 ('008','finance_profiles','ingreso_categoria_id','categorias_evento')]


def rows_sql(rows, names):
    # Solo constantes versionadas; no se interpolan datos externos.
    return '\nUNION ALL\n'.join('SELECT '+','.join("'"+value+"' AS "+name for value,name in zip(row,names)) for row in rows)


def queries():
    columns = [(migration,table,column) for migration,tables in SCHEMA.items() for table,cols in tables.items() for column in cols]
    return [
      f'''SELECT r.migracion,CONCAT(r.tabla,'.',r.columna) AS objeto,
        CASE WHEN c.column_name IS NULL THEN 'FALTA' ELSE 'OK' END AS estado
      FROM ({rows_sql(columns,('migracion','tabla','columna'))}) r
      LEFT JOIN information_schema.columns c ON c.table_schema=DATABASE() AND c.table_name=r.tabla AND c.column_name=r.columna
      ORDER BY r.migracion,r.tabla,r.columna''',
      f'''SELECT DISTINCT r.migracion,CONCAT(r.tabla,'.',r.indice) AS objeto,
        CASE WHEN s.index_name IS NULL THEN 'FALTA' ELSE 'OK' END AS estado
      FROM ({rows_sql(INDEXES,('migracion','tabla','indice'))}) r
      LEFT JOIN information_schema.statistics s ON s.table_schema=DATABASE() AND s.table_name=r.tabla AND s.index_name=r.indice
      ORDER BY r.migracion,objeto''',
      f'''SELECT DISTINCT r.migracion,CONCAT(r.tabla,'.',r.columna,' -> ',r.padre) AS objeto,
        CASE WHEN k.referenced_table_name IS NULL THEN 'FALTA' ELSE 'OK' END AS estado
      FROM ({rows_sql(RELATIONS,('migracion','tabla','columna','padre'))}) r
      LEFT JOIN information_schema.key_column_usage k ON k.constraint_schema=DATABASE()
        AND k.table_name=r.tabla AND k.column_name=r.columna AND k.referenced_table_name=r.padre AND k.referenced_column_name='id'
      ORDER BY r.migracion,objeto'''
    ]
