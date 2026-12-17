/* Finanzas: estados, filtros, gráficos y categorías. */
(() => {
  const start = () => {
    // Los enlaces antiguos a una sección siguen abriendo su pestaña correspondiente.
    const page = document.querySelector('[data-finance-tab]');
    const legacyTabs = {'#finance-movements':'movimientos','#finance-budgets':'presupuestos',
      '#finance-upcoming':'suscripciones','#finance-subscriptions':'suscripciones','#finance-goals':'ahorros',
      '#finance-start':'resumen','#finance-settings':'resumen','#finance-analysis':'resumen'};
    legacyTabs['#finance-new-recurring'] = 'suscripciones';
    const hashTab = legacyTabs[location.hash];
    if (hashTab && page && hashTab!==page.dataset.financeTab) {
      const url = new URL(location.href);
      url.searchParams.set('pestana',hashTab);
      location.replace(url);
      return;
    }
    if (location.hash==='#finance-settings') document.getElementById('finance-settings')?.setAttribute('open','');
    document.querySelector('.finance-settings-link')?.addEventListener('click',() => document.getElementById('finance-settings')?.setAttribute('open',''));
    if (location.hash==='#finance-upcoming') document.querySelector('details#finance-upcoming')?.setAttribute('open','');
    if (/^#finance-entry-\d+$/.test(location.hash)) document.querySelector(`${location.hash} .finance-row-editor`)?.setAttribute('open','');
    if (/^#finance-due-\d+$/.test(location.hash)) document.getElementById('finance-dues-history')?.setAttribute('open','');
    const periodKind = document.getElementById('finance-period-kind');
    const showPeriodFields = () => document.querySelectorAll('[data-period-for]').forEach(label => {
      const show = label.dataset.periodFor.split(' ').includes(periodKind.value);
      label.hidden = !show;
      label.querySelectorAll('input,select').forEach(input => { input.disabled=!show; input.required=show; });
    });
    if (periodKind) {
      showPeriodFields();
      periodKind.addEventListener('change',showPeriodFields);
    }
    const data = document.getElementById('finance-category-data');
    if (!data) return;
    let categories = JSON.parse(data.textContent);
    let dialog;
    const refreshSelects = () => {
      document.querySelectorAll('[data-entry-status]').forEach(select => {
        const kind = select.closest('form').querySelector('[name="tipo"]').value;
        select.querySelector('[value="completed"]').textContent = kind==='income' ? 'Recibido' : 'Pagado';
      });
      document.querySelectorAll('.finance-category-select').forEach(select => {
        const selected = select.value;
        const kind = select.hasAttribute('data-entry-category') ? select.closest('form').querySelector('[name="tipo"]').value : select.dataset.kind;
        const original = select.dataset.original;
        const empty = new Option(select.required ? 'Selecciona una categoría' : 'Sin categoría','');
        empty.dataset.color = '#94a3b8';
        select.replaceChildren(empty);
        categories.filter(c => c.tipo===kind && (!c.archivada || String(c.id)===original)).forEach(category => {
          const option = new Option(category.nombre + (category.archivada ? ' (Archivada)' : ''),String(category.id));
          option.dataset.color = category.color;
          select.add(option);
        });
        select.value = Array.from(select.options).some(option => option.value===selected) ? selected : '';
        select.dispatchEvent(new Event('change',{bubbles:true}));
      });
      window.plannerSetupCategoryPickers?.();
      window.plannerApplyReadOnly?.();
      document.querySelectorAll('[data-finance-category-id]').forEach(label => {
        const category = categories.find(c => String(c.id)===label.dataset.financeCategoryId);
        if (!category) return;
        label.style.setProperty('--category-color',category.color);
        label.querySelector('[data-finance-category-name]').textContent = category.nombre;
      });
      document.querySelectorAll('[data-finance-category-bar]').forEach(bar => {
        const category = categories.find(c => String(c.id)===bar.dataset.financeCategoryBar);
        if (category) bar.style.backgroundColor = category.color;
      });
    };
    document.querySelectorAll('form [name="tipo"]').forEach(select => {
      if (select.closest('form').querySelector('[data-entry-category]')) select.addEventListener('change',refreshSelects);
    });
    refreshSelects();
    const openForm = id => {
      if (window.plannerIsReadOnly?.()) return;
      const target = document.getElementById(id);
      if (!target || target.open) return;
      target.showModal();
      target.querySelector('input:not([type="hidden"]),select')?.focus();
    };
    document.querySelectorAll('[data-finance-open]').forEach(button => {
      button.disabled = !!window.plannerIsReadOnly?.();
      button.addEventListener('click',() => openForm(button.dataset.financeOpen));
    });
    document.querySelectorAll('[data-finance-close]').forEach(button => button.addEventListener('click',() => button.closest('dialog').close()));
    document.querySelectorAll('.finance-actions a').forEach(link => {
      if (window.plannerIsReadOnly?.()) {
        link.setAttribute('aria-disabled','true');
        link.addEventListener('click',event => event.preventDefault());
      }
    });
    const newDialogs = {income:'finance-entry-income',expense:'finance-entry-expense',budget:'finance-budget-dialog',goal:'finance-goal-dialog'};
    const initialDialog = newDialogs[page?.dataset.financeNew];
    if (initialDialog) {
      openForm(initialDialog);
      const url = new URL(location.href);
      url.searchParams.delete('nuevo');
      history.replaceState(null,'',url);
    }

    document.querySelectorAll('[data-trend-month]').forEach(button => button.addEventListener('click', () => {
      document.querySelectorAll('[data-trend-month]').forEach(other => other.setAttribute('aria-pressed',String(other===button)));
      document.getElementById('finance-trend-readout').textContent = button.dataset.trendSummary;
    }));

    let movementFilter = 'all';
    const filterMovements = () => {
      const query = document.querySelector('[data-movement-search]')?.value.trim().toLocaleLowerCase() || '';
      let count = 0;
      document.querySelectorAll('[data-movement-state]').forEach(row => {
        row.hidden = (movementFilter!=='all' && row.dataset.movementState!==movementFilter) || !row.textContent.toLocaleLowerCase().includes(query);
        if (!row.hidden) count++;
      });
      const output = document.querySelector('[data-movement-count]');
      if (output) output.textContent = `${count} ${count===1 ? 'movimiento' : 'movimientos'}`;
    };
    document.querySelector('[data-movement-search]')?.addEventListener('input',filterMovements);
    document.querySelectorAll('[data-movement-filter]').forEach(button => button.addEventListener('click',() => {
      movementFilter = button.dataset.movementFilter;
      document.querySelectorAll('[data-movement-filter]').forEach(other => other.setAttribute('aria-pressed',String(other===button)));
      filterMovements();
    }));

    document.querySelectorAll('[data-due-filter]').forEach(button => button.addEventListener('click', () => {
      let count = 0;
      document.querySelectorAll('[data-due-filter]').forEach(other => other.setAttribute('aria-pressed',String(other===button)));
      document.querySelectorAll('[data-due-status]').forEach(row => {
        row.hidden = button.dataset.dueFilter!=='all' && row.dataset.dueStatus!==button.dataset.dueFilter;
        if (!row.hidden) count++;
      });
      document.getElementById('finance-upcoming-empty').hidden = count>0;
      document.getElementById('finance-upcoming-status').textContent = `${count} pagos pendientes`;
    }));

    const loadManager = async () => {
      const response = await fetch('/finanzas/categorias?fragment=1');
      if (response.redirected) throw new Error('Tu sesión ha caducado. Recarga la página.');
      if (!response.ok) throw new Error('No se pudieron cargar las categorías.');
      dialog.querySelector('.finance-category-manager-body').innerHTML = await response.text();
      window.plannerApplyReadOnly?.(dialog);
    };
    const openManager = async () => {
      if (dialog?.open) return;
      if (!dialog) {
        dialog = document.createElement('dialog');
        dialog.className = 'finance-category-dialog';
        dialog.setAttribute('aria-labelledby','finance-category-manager-title');
        dialog.innerHTML = '<header><div><h2 id="finance-category-manager-title">Categorías de finanzas</h2><p>Nombres y colores para tus ingresos y gastos.</p></div><button type="button" aria-label="Cerrar categorías financieras">×</button></header><p class="finance-category-manager-status" role="status" aria-live="polite"></p><div class="finance-category-manager-body"></div>';
        document.body.append(dialog);
        dialog.querySelector('[aria-label="Cerrar categorías financieras"]').addEventListener('click', () => dialog.close());
        dialog.addEventListener('submit',async event => {
          event.preventDefault();
          const form = event.target;
          const status = dialog.querySelector('[role="status"]');
          const buttons = Array.from(dialog.querySelectorAll('button[type="submit"]'));
          let action = form.getAttribute('action');
          if (event.submitter?.name==='category_action') {
            const value = event.submitter.value;
            if (!['archive_category','restore_category'].includes(value)) return;
            action = `/finanzas/accion/${value}/${event.submitter.dataset.categoryId}`;
          }
          const body = new FormData(form);
          buttons.forEach(button => button.disabled=true);
          try {
            const response = await fetch(action,{method:'POST',headers:{Accept:'application/json'},body});
            if (response.redirected) throw new Error('Tu sesión ha caducado. Recarga la página.');
            if (!response.headers.get('Content-Type')?.includes('application/json')) throw new Error('No se pudo guardar. Recarga la página e inténtalo de nuevo.');
            const result = await response.json();
            if (!response.ok) throw new Error(result.error || 'No se pudo guardar la categoría.');
            categories = result.categories;
            refreshSelects();
            await loadManager();
            status.textContent = 'Categorías actualizadas.';
          } catch (error) { status.textContent = error.message; }
          finally { buttons.forEach(button => button.disabled=false); }
        });
      }
      dialog.querySelector('[role="status"]').textContent = '';
      dialog.showModal();
      try { await loadManager(); } catch(error) { dialog.querySelector('[role="status"]').textContent=error.message; }
    };
    document.querySelectorAll('[data-finance-categories]').forEach(button => button.addEventListener('click',openManager));
  };
  if (document.readyState==='loading') document.addEventListener('DOMContentLoaded',start);
  else start();
})();
