-- SOLO LECTURA. Selecciona myplanner_db en TiDB.
-- Ejecutar antes y después de 004–009. FALTA indica objetos pendientes.
-- No altera tablas ni datos. No es una migración.

SELECT DATABASE() AS base_actual;

SELECT r.migracion,CONCAT(r.tabla,'.',r.columna) AS objeto,
        CASE WHEN c.column_name IS NULL THEN 'FALTA' ELSE 'OK' END AS estado
      FROM (SELECT '004' AS migracion,'usuario' AS tabla,'avatar_google_url' AS columna
UNION ALL
SELECT '004' AS migracion,'usuario' AS tabla,'avatar_image' AS columna
UNION ALL
SELECT '004' AS migracion,'usuario' AS tabla,'avatar_version' AS columna
UNION ALL
SELECT '004' AS migracion,'categorias_evento' AS tabla,'id' AS columna
UNION ALL
SELECT '004' AS migracion,'categorias_evento' AS tabla,'usuario_id' AS columna
UNION ALL
SELECT '004' AS migracion,'categorias_evento' AS tabla,'nombre' AS columna
UNION ALL
SELECT '004' AS migracion,'categorias_evento' AS tabla,'color' AS columna
UNION ALL
SELECT '004' AS migracion,'categorias_evento' AS tabla,'es_default' AS columna
UNION ALL
SELECT '004' AS migracion,'eventos' AS tabla,'categoria_id' AS columna
UNION ALL
SELECT '004' AS migracion,'eventos' AS tabla,'todo_el_dia' AS columna
UNION ALL
SELECT '005' AS migracion,'series_eventos' AS tabla,'id' AS columna
UNION ALL
SELECT '005' AS migracion,'series_eventos' AS tabla,'usuario_id' AS columna
UNION ALL
SELECT '005' AS migracion,'series_eventos' AS tabla,'nombre' AS columna
UNION ALL
SELECT '005' AS migracion,'series_eventos' AS tabla,'descripcion' AS columna
UNION ALL
SELECT '005' AS migracion,'series_eventos' AS tabla,'fecha_inicio' AS columna
UNION ALL
SELECT '005' AS migracion,'series_eventos' AS tabla,'dias_semana' AS columna
UNION ALL
SELECT '005' AS migracion,'series_eventos' AS tabla,'repetir_hasta' AS columna
UNION ALL
SELECT '005' AS migracion,'series_eventos' AS tabla,'hora_evento' AS columna
UNION ALL
SELECT '005' AS migracion,'series_eventos' AS tabla,'hora_fin' AS columna
UNION ALL
SELECT '005' AS migracion,'series_eventos' AS tabla,'duracion_dias' AS columna
UNION ALL
SELECT '005' AS migracion,'series_eventos' AS tabla,'categoria_id' AS columna
UNION ALL
SELECT '005' AS migracion,'series_eventos' AS tabla,'todo_el_dia' AS columna
UNION ALL
SELECT '005' AS migracion,'series_omisiones' AS tabla,'serie_id' AS columna
UNION ALL
SELECT '005' AS migracion,'series_omisiones' AS tabla,'fecha' AS columna
UNION ALL
SELECT '005' AS migracion,'eventos' AS tabla,'serie_id' AS columna
UNION ALL
SELECT '005' AS migracion,'eventos' AS tabla,'fecha_serie' AS columna
UNION ALL
SELECT '006' AS migracion,'finance_profiles' AS tabla,'usuario_id' AS columna
UNION ALL
SELECT '006' AS migracion,'finance_profiles' AS tabla,'saldo_inicial' AS columna
UNION ALL
SELECT '006' AS migracion,'finance_profiles' AS tabla,'gasto_categoria_id' AS columna
UNION ALL
SELECT '006' AS migracion,'finance_entries' AS tabla,'id' AS columna
UNION ALL
SELECT '006' AS migracion,'finance_entries' AS tabla,'usuario_id' AS columna
UNION ALL
SELECT '006' AS migracion,'finance_entries' AS tabla,'tipo' AS columna
UNION ALL
SELECT '006' AS migracion,'finance_entries' AS tabla,'concepto' AS columna
UNION ALL
SELECT '006' AS migracion,'finance_entries' AS tabla,'importe' AS columna
UNION ALL
SELECT '006' AS migracion,'finance_entries' AS tabla,'fecha' AS columna
UNION ALL
SELECT '006' AS migracion,'finance_entries' AS tabla,'categoria' AS columna
UNION ALL
SELECT '006' AS migracion,'finance_entries' AS tabla,'notas' AS columna
UNION ALL
SELECT '006' AS migracion,'finance_subscriptions' AS tabla,'id' AS columna
UNION ALL
SELECT '006' AS migracion,'finance_subscriptions' AS tabla,'usuario_id' AS columna
UNION ALL
SELECT '006' AS migracion,'finance_subscriptions' AS tabla,'nombre' AS columna
UNION ALL
SELECT '006' AS migracion,'finance_subscriptions' AS tabla,'importe' AS columna
UNION ALL
SELECT '006' AS migracion,'finance_subscriptions' AS tabla,'frecuencia' AS columna
UNION ALL
SELECT '006' AS migracion,'finance_subscriptions' AS tabla,'primera_fecha' AS columna
UNION ALL
SELECT '006' AS migracion,'finance_subscriptions' AS tabla,'fecha_fin' AS columna
UNION ALL
SELECT '006' AS migracion,'finance_subscriptions' AS tabla,'calendario' AS columna
UNION ALL
SELECT '006' AS migracion,'finance_subscriptions' AS tabla,'activa' AS columna
UNION ALL
SELECT '006' AS migracion,'finance_dues' AS tabla,'id' AS columna
UNION ALL
SELECT '006' AS migracion,'finance_dues' AS tabla,'suscripcion_id' AS columna
UNION ALL
SELECT '006' AS migracion,'finance_dues' AS tabla,'fecha' AS columna
UNION ALL
SELECT '006' AS migracion,'finance_dues' AS tabla,'importe' AS columna
UNION ALL
SELECT '006' AS migracion,'finance_dues' AS tabla,'concepto' AS columna
UNION ALL
SELECT '006' AS migracion,'finance_dues' AS tabla,'evento_id' AS columna
UNION ALL
SELECT '006' AS migracion,'finance_dues' AS tabla,'movimiento_id' AS columna
UNION ALL
SELECT '006' AS migracion,'finance_goals' AS tabla,'id' AS columna
UNION ALL
SELECT '006' AS migracion,'finance_goals' AS tabla,'usuario_id' AS columna
UNION ALL
SELECT '006' AS migracion,'finance_goals' AS tabla,'nombre' AS columna
UNION ALL
SELECT '006' AS migracion,'finance_goals' AS tabla,'objetivo' AS columna
UNION ALL
SELECT '006' AS migracion,'finance_goals' AS tabla,'archivada' AS columna
UNION ALL
SELECT '006' AS migracion,'finance_savings' AS tabla,'id' AS columna
UNION ALL
SELECT '006' AS migracion,'finance_savings' AS tabla,'objetivo_id' AS columna
UNION ALL
SELECT '006' AS migracion,'finance_savings' AS tabla,'importe' AS columna
UNION ALL
SELECT '006' AS migracion,'finance_savings' AS tabla,'fecha' AS columna
UNION ALL
SELECT '007' AS migracion,'finance_categories' AS tabla,'id' AS columna
UNION ALL
SELECT '007' AS migracion,'finance_categories' AS tabla,'usuario_id' AS columna
UNION ALL
SELECT '007' AS migracion,'finance_categories' AS tabla,'tipo' AS columna
UNION ALL
SELECT '007' AS migracion,'finance_categories' AS tabla,'nombre' AS columna
UNION ALL
SELECT '007' AS migracion,'finance_categories' AS tabla,'color' AS columna
UNION ALL
SELECT '007' AS migracion,'finance_categories' AS tabla,'archivada' AS columna
UNION ALL
SELECT '007' AS migracion,'finance_budgets' AS tabla,'id' AS columna
UNION ALL
SELECT '007' AS migracion,'finance_budgets' AS tabla,'usuario_id' AS columna
UNION ALL
SELECT '007' AS migracion,'finance_budgets' AS tabla,'categoria_financiera_id' AS columna
UNION ALL
SELECT '007' AS migracion,'finance_budgets' AS tabla,'mes' AS columna
UNION ALL
SELECT '007' AS migracion,'finance_budgets' AS tabla,'limite' AS columna
UNION ALL
SELECT '007' AS migracion,'finance_profiles' AS tabla,'categorias_migradas' AS columna
UNION ALL
SELECT '007' AS migracion,'finance_profiles' AS tabla,'configurada' AS columna
UNION ALL
SELECT '007' AS migracion,'finance_entries' AS tabla,'categoria_financiera_id' AS columna
UNION ALL
SELECT '007' AS migracion,'finance_subscriptions' AS tabla,'categoria_financiera_id' AS columna
UNION ALL
SELECT '007' AS migracion,'finance_dues' AS tabla,'categoria_financiera_id' AS columna
UNION ALL
SELECT '008' AS migracion,'finance_profiles' AS tabla,'ingreso_categoria_id' AS columna
UNION ALL
SELECT '008' AS migracion,'finance_subscriptions' AS tabla,'tipo' AS columna
UNION ALL
SELECT '008' AS migracion,'finance_dues' AS tabla,'tipo' AS columna
UNION ALL
SELECT '009' AS migracion,'finance_entries' AS tabla,'estado' AS columna) r
      LEFT JOIN information_schema.columns c ON c.table_schema=DATABASE() AND c.table_name=r.tabla AND c.column_name=r.columna
      ORDER BY r.migracion,r.tabla,r.columna;

SELECT DISTINCT r.migracion,CONCAT(r.tabla,'.',r.indice) AS objeto,
        CASE WHEN s.index_name IS NULL THEN 'FALTA' ELSE 'OK' END AS estado
      FROM (SELECT '004' AS migracion,'eventos' AS tabla,'ix_evento_categoria' AS indice
UNION ALL
SELECT '005' AS migracion,'eventos' AS tabla,'uq_evento_serie_fecha' AS indice
UNION ALL
SELECT '006' AS migracion,'finance_entries' AS tabla,'ix_finance_entries_owner_date' AS indice
UNION ALL
SELECT '006' AS migracion,'finance_subscriptions' AS tabla,'ix_finance_subscription_usuario' AS indice
UNION ALL
SELECT '006' AS migracion,'finance_goals' AS tabla,'ix_finance_goal_usuario' AS indice
UNION ALL
SELECT '006' AS migracion,'finance_savings' AS tabla,'ix_finance_saving_objetivo' AS indice
UNION ALL
SELECT '006' AS migracion,'finance_dues' AS tabla,'uq_finance_due_subscription_date' AS indice
UNION ALL
SELECT '007' AS migracion,'finance_categories' AS tabla,'uq_finance_category_name' AS indice
UNION ALL
SELECT '007' AS migracion,'finance_budgets' AS tabla,'uq_finance_budget_month' AS indice) r
      LEFT JOIN information_schema.statistics s ON s.table_schema=DATABASE() AND s.table_name=r.tabla AND s.index_name=r.indice
      ORDER BY r.migracion,objeto;

SELECT DISTINCT r.migracion,CONCAT(r.tabla,'.',r.columna,' -> ',r.padre) AS objeto,
        CASE WHEN k.referenced_table_name IS NULL THEN 'FALTA' ELSE 'OK' END AS estado
      FROM (SELECT '004' AS migracion,'categorias_evento' AS tabla,'usuario_id' AS columna,'usuario' AS padre
UNION ALL
SELECT '005' AS migracion,'series_eventos' AS tabla,'usuario_id' AS columna,'usuario' AS padre
UNION ALL
SELECT '005' AS migracion,'series_omisiones' AS tabla,'serie_id' AS columna,'series_eventos' AS padre
UNION ALL
SELECT '006' AS migracion,'finance_profiles' AS tabla,'usuario_id' AS columna,'usuario' AS padre
UNION ALL
SELECT '006' AS migracion,'finance_profiles' AS tabla,'gasto_categoria_id' AS columna,'categorias_evento' AS padre
UNION ALL
SELECT '006' AS migracion,'finance_entries' AS tabla,'usuario_id' AS columna,'usuario' AS padre
UNION ALL
SELECT '006' AS migracion,'finance_subscriptions' AS tabla,'usuario_id' AS columna,'usuario' AS padre
UNION ALL
SELECT '006' AS migracion,'finance_dues' AS tabla,'suscripcion_id' AS columna,'finance_subscriptions' AS padre
UNION ALL
SELECT '006' AS migracion,'finance_dues' AS tabla,'evento_id' AS columna,'eventos' AS padre
UNION ALL
SELECT '006' AS migracion,'finance_dues' AS tabla,'movimiento_id' AS columna,'finance_entries' AS padre
UNION ALL
SELECT '006' AS migracion,'finance_goals' AS tabla,'usuario_id' AS columna,'usuario' AS padre
UNION ALL
SELECT '006' AS migracion,'finance_savings' AS tabla,'objetivo_id' AS columna,'finance_goals' AS padre
UNION ALL
SELECT '007' AS migracion,'finance_categories' AS tabla,'usuario_id' AS columna,'usuario' AS padre
UNION ALL
SELECT '007' AS migracion,'finance_budgets' AS tabla,'usuario_id' AS columna,'usuario' AS padre
UNION ALL
SELECT '007' AS migracion,'finance_budgets' AS tabla,'categoria_financiera_id' AS columna,'finance_categories' AS padre
UNION ALL
SELECT '007' AS migracion,'finance_entries' AS tabla,'categoria_financiera_id' AS columna,'finance_categories' AS padre
UNION ALL
SELECT '007' AS migracion,'finance_subscriptions' AS tabla,'categoria_financiera_id' AS columna,'finance_categories' AS padre
UNION ALL
SELECT '007' AS migracion,'finance_dues' AS tabla,'categoria_financiera_id' AS columna,'finance_categories' AS padre
UNION ALL
SELECT '008' AS migracion,'finance_profiles' AS tabla,'ingreso_categoria_id' AS columna,'categorias_evento' AS padre) r
      LEFT JOIN information_schema.key_column_usage k ON k.constraint_schema=DATABASE()
        AND k.table_name=r.tabla AND k.column_name=r.columna AND k.referenced_table_name=r.padre AND k.referenced_column_name='id'
      ORDER BY r.migracion,objeto;
