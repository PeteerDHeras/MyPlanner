/* Category picker and manager share the same state without leaving event forms. */
(() => {
  let items = [];
  let dialog;
  let requestId = 0;
  const validColor = color => /^#[0-9a-f]{6}$/i.test(color || '') ? color : '#5497f0';
  const dot = color => {
    const element = document.createElement('span');
    element.className = 'category-color-dot';
    element.style.backgroundColor = validColor(color);
    element.setAttribute('aria-hidden', 'true');
    return element;
  };

  function drawPicker(select) {
    const picker = select._categoryPicker;
    if (!picker) return;
    const {trigger, list} = picker;
    const selected = select.selectedOptions[0] || select.options[0];
    trigger.replaceChildren(dot(selected?.dataset.color));
    const name = document.createElement('span');
    name.textContent = selected?.textContent || 'Sin especificar';
    const arrow = document.createElement('span');
    arrow.className = 'material-symbols-outlined';
    arrow.textContent = 'expand_more';
    arrow.setAttribute('aria-hidden', 'true');
    trigger.append(name, arrow);
    trigger.setAttribute('aria-label', 'Categoría: ' + name.textContent);
    list.replaceChildren();
    Array.from(select.options).forEach(option => {
      const button = document.createElement('button');
      button.type = 'button';
      button.setAttribute('role', 'option');
      button.setAttribute('aria-selected', String(option.value === select.value));
      const label = document.createElement('span');
      label.textContent = option.textContent;
      button.append(dot(option.dataset.color), label);
      button.addEventListener('click', () => {
        select.value = option.value;
        select.dispatchEvent(new Event('change', {bubbles:true}));
        closePicker(picker);
        trigger.focus();
      });
      list.append(button);
    });
  }

  function closePicker(picker) {
    picker.list.hidden = true;
    picker.trigger.setAttribute('aria-expanded', 'false');
  }

  window.plannerSetupCategoryPickers = function(root = document) {
    root.querySelectorAll('select[name="categoria_id"], select[data-color-picker]').forEach(select => {
      if (select._categoryPicker) { drawPicker(select); return; }
      const wrapper = document.createElement('div');
      wrapper.className = 'category-picker';
      const trigger = document.createElement('button');
      trigger.type = 'button';
      trigger.className = 'category-picker-trigger';
      trigger.setAttribute('aria-haspopup', 'listbox');
      trigger.setAttribute('aria-expanded', 'false');
      const list = document.createElement('div');
      list.className = 'category-picker-options';
      list.setAttribute('role', 'listbox');
      list.setAttribute('aria-label', 'Categorías disponibles');
      list.id = 'category-options-' + (++requestId);
      list.hidden = true;
      trigger.setAttribute('aria-controls', list.id);
      select.after(wrapper);
      select.hidden = true;
      select.setAttribute('aria-hidden', 'true');
      wrapper.append(trigger, list);
      const picker = {wrapper, trigger, list};
      select._categoryPicker = picker;
      const open = () => {
        document.querySelectorAll('.category-picker-options').forEach(other => { other.hidden = true; other.previousElementSibling.setAttribute('aria-expanded','false'); });
        list.hidden = false;
        trigger.setAttribute('aria-expanded','true');
        (list.querySelector('[aria-selected="true"]') || list.firstElementChild)?.focus();
      };
      trigger.addEventListener('click', () => list.hidden ? open() : closePicker(picker));
      trigger.addEventListener('keydown', event => { if (event.key === 'ArrowDown') { event.preventDefault(); open(); } });
      list.addEventListener('keydown', event => {
        const options = Array.from(list.children);
        const index = options.indexOf(document.activeElement);
        if (event.key === 'Escape') { event.preventDefault(); event.stopPropagation(); closePicker(picker); trigger.focus(); }
        else if (['ArrowDown','ArrowUp','Home','End'].includes(event.key)) {
          event.preventDefault();
          const next = event.key === 'Home' ? 0 : event.key === 'End' ? options.length-1 : (index + (event.key === 'ArrowDown' ? 1 : -1) + options.length) % options.length;
          options[next]?.focus();
        }
      });
      select.addEventListener('change', () => drawPicker(select));
      drawPicker(select);
    });
  };

  function updateOptions(categories) {
    items = categories;
    document.querySelectorAll('select[name="categoria_id"]').forEach(select => {
      const selected = select.value;
      const defaultCategory = items.find(c => c.es_default);
      const option = new Option('Sin especificar','');
      option.dataset.color = validColor(defaultCategory?.color);
      select.replaceChildren(option);
      items.filter(c => !c.es_default).forEach(category => {
        const option = new Option(category.nombre, category.id);
        option.dataset.color = validColor(category.color);
        select.add(option);
      });
      select.value = Array.from(select.options).some(o => o.value === selected) ? selected : '';
    });
    window.plannerSetupCategoryPickers();
  }

  window.plannerLoadCategories = async function() {
    try {
      const response = await fetch('/api/categorias');
      if (!response.ok) throw new Error('No se pudieron cargar las categorías.');
      updateOptions(await response.json());
    } catch (_) {
      window.plannerSetupCategoryPickers(); // Mantener las opciones del HTML si falla la red.
    }
  };

  async function loadManager() {
    const response = await fetch('/categorias?fragment=1');
    if (!response.ok || response.redirected) throw new Error('No se pudieron cargar las categorías. Recarga la página para volver a intentarlo.');
    dialog.querySelector('.category-dialog-body').innerHTML = await response.text();
    window.plannerApplyReadOnly?.(dialog);
    dialog.querySelector('input[placeholder="Nueva categoría"]')?.focus();
  }

  window.plannerOpenCategories = async function() {
    if (dialog?.open) return;
    if (!dialog) {
      dialog = document.createElement('dialog');
      dialog.className = 'category-dialog';
      dialog.setAttribute('aria-labelledby', 'category-dialog-title');
      dialog.innerHTML = '<header><div><h2 id="category-dialog-title">Categorías de eventos</h2><p>Nombres y colores a tu manera.</p></div><button type="button" aria-label="Cerrar categorías"><span class="material-symbols-outlined" aria-hidden="true">close</span></button></header><p class="category-dialog-status" role="status" aria-live="polite"></p><div class="category-dialog-body"></div>';
      document.body.append(dialog);
      dialog.querySelector('[aria-label="Cerrar categorías"]').addEventListener('click', () => dialog.close());
      dialog.addEventListener('click', event => { if (event.target === dialog) { const r=dialog.getBoundingClientRect(); if(event.clientX<r.left || event.clientX>r.right || event.clientY<r.top || event.clientY>r.bottom) dialog.close(); } });
      dialog.addEventListener('close', () => { if (window.calendar) window.calendar.refetchEvents(); });
      dialog.addEventListener('submit', async event => {
        event.preventDefault();
        const form = event.target;
        const data = new FormData(form);
        if (event.submitter?.name) data.set(event.submitter.name, event.submitter.value);
        const status = dialog.querySelector('[role="status"]');
        const buttons = Array.from(dialog.querySelectorAll('button[type="submit"]'));
        buttons.forEach(b => b.disabled = true);
        try {
          // Un control llamado «action» oculta form.action en el DOM.
          const response = await fetch(form.getAttribute('action'), {method:'POST', headers:{Accept:'application/json'}, body:data});
          if (response.redirected) throw new Error('Tu sesión ha caducado. Recarga la página.');
          if (!response.headers.get('Content-Type')?.includes('application/json')) {
            throw new Error(response.status === 400
              ? 'El formulario ha caducado. Recarga la página e inténtalo de nuevo.'
              : 'No se pudo guardar la categoría. Inténtalo de nuevo.');
          }
          const result = await response.json();
          if (!response.ok) throw new Error(result.error || 'No se pudo guardar la categoría.');
          updateOptions(result.categories);
          await loadManager();
          status.textContent = result.message;
          if (window.calendar) window.calendar.refetchEvents();
        } catch (error) { status.textContent = error.message || 'No se pudo guardar. Inténtalo otra vez.'; }
        finally { buttons.forEach(b => b.disabled = false); }
      });
    }
    dialog.querySelector('[role="status"]').textContent = '';
    dialog.querySelector('.category-dialog-body').textContent = 'Cargando categorías…';
    dialog.showModal();
    try { await loadManager(); } catch(error) { dialog.querySelector('[role="status"]').textContent = error.message; }
  };

  document.addEventListener('click', event => {
    if (event.target.closest('[data-manage-categories]')) {
      event.preventDefault();
      window.plannerOpenCategories();
    }
    document.querySelectorAll('.category-picker').forEach(wrapper => {
      if (!wrapper.contains(event.target)) { wrapper.querySelector('[role="listbox"]').hidden=true; wrapper.querySelector('button').setAttribute('aria-expanded','false'); }
    });
  });
  document.addEventListener('DOMContentLoaded', () => {
    window.plannerSetupCategoryPickers();
    const params = new URLSearchParams(location.search);
    if (params.get('categorias') === '1') {
      params.delete('categorias');
      history.replaceState(null,'',location.pathname+(params.size?'?'+params:'')+location.hash);
      window.plannerOpenCategories();
    }
  });
})();
