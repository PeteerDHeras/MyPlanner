/* Weekly repeat controls shared by the full form and quick calendar form. */
window.plannerSetupRecurrence = function(root = document) {
  root.querySelectorAll('.event-recurrence').forEach(group => {
    if (group.dataset.bound) return;
    group.dataset.bound = '1';
    const form = group.closest('form');
    const toggle = group.querySelector('[name="repetir_semanal"]');
    const options = group.querySelector('.recurrence-options');
    const days = Array.from(group.querySelectorAll('[name="repetir_dias"]'));
    const endMode = group.querySelector('[name="repetir_fin"]');
    const until = group.querySelector('[name="repetir_hasta"]');
    const start = form.querySelector('[name="fecha_evento"]');
    const sync = () => {
      options.hidden = !toggle.checked;
      options.querySelectorAll('input, select').forEach(input => { input.disabled = !toggle.checked; });
      const hasEnd = toggle.checked && endMode.value === 'until';
      group.querySelector('.recurrence-until').hidden = !hasEnd;
      until.disabled = !hasEnd;
      until.required = hasEnd;
      until.min = start?.value || '';
      const selected = days.filter(day => day.checked).map(day => Number(day.value));
      toggle.setCustomValidity(toggle.checked && !selected.length ? 'Selecciona al menos un día de la semana.' : '');
      const names = ['lunes','martes','miércoles','jueves','viernes','sábado','domingo'];
      group.querySelector('.recurrence-summary').textContent = selected.length
        ? 'Cada semana: ' + selected.map(day => names[day]).join(', ') + (hasEnd && until.value ? ' · hasta ' + until.value.split('-').reverse().join('/') : ' · sin fecha de fin')
        : 'Selecciona los días que se repiten.';
    };
    toggle.addEventListener('change', () => {
      if (toggle.checked && !days.some(day => day.checked) && start?.value) {
        const date = new Date(start.value + 'T12:00:00');
        const day = (date.getDay() + 6) % 7;
        if (days[day]) days[day].checked = true;
      }
      sync();
    });
    group.addEventListener('change', sync);
    start?.addEventListener('change', sync);
    sync();
  });
};
window.plannerRecurrenceData = function(form) {
  if (!form.querySelector('[name="repetir_semanal"]')?.checked) return null;
  return {
    frecuencia: 'semanal',
    dias: Array.from(form.querySelectorAll('[name="repetir_dias"]:checked')).map(day => Number(day.value)),
    hasta: form.querySelector('[name="repetir_fin"]').value === 'until' ? form.querySelector('[name="repetir_hasta"]').value : null
  };
};
window.plannerChooseRecurrenceScope = function(action) {
  return new Promise(resolve => {
    const previousFocus = document.activeElement;
    const dialog = document.createElement('dialog');
    dialog.className = 'recurrence-scope-dialog';
    dialog.setAttribute('aria-labelledby', 'recurrence-scope-title');
    const deleting = action === 'eliminar';
    dialog.innerHTML = '<form><h2 id="recurrence-scope-title"></h2><p class="recurrence-scope-hint"></p>' +
      '<label><input type="radio" name="scope" value="one" checked> Solo esta sesión</label>' +
      '<label><input type="radio" name="scope" value="future"> Esta y las siguientes</label>' +
      '<p class="auth-hint"></p><div class="recurrence-scope-actions"><button type="button" class="scope-cancel">Cancelar</button><button type="submit" class="account-primary"></button></div></form>';
    dialog.querySelector('h2').textContent = deleting ? '¿Qué sesiones quieres eliminar?' : '¿A qué sesiones aplicamos los cambios?';
    dialog.querySelector('.recurrence-scope-hint').textContent = deleting ? 'Las sesiones seleccionadas se eliminarán del calendario.' : 'Las sesiones anteriores se conservarán.';
    dialog.querySelector('.auth-hint').textContent = deleting ? 'Esta acción no se puede deshacer.' : 'Si cambias la fecha para esta y las siguientes, también se desplazarán sus días de la semana.';
    dialog.querySelector('[type="submit"]').textContent = deleting ? 'Eliminar' : 'Guardar cambios';
    dialog.querySelector('[type="submit"]').classList.toggle('scope-delete', deleting);
    const finish = value => {
      dialog.close(); dialog.remove();
      if (previousFocus?.isConnected) previousFocus.focus();
      resolve(value);
    };
    dialog.querySelector('.scope-cancel').addEventListener('click', () => finish(null));
    dialog.addEventListener('cancel', event => { event.preventDefault(); finish(null); });
    dialog.querySelector('form').addEventListener('submit', event => {
      event.preventDefault();
      finish(dialog.querySelector('[name="scope"]:checked').value);
    });
    document.body.append(dialog);
    dialog.showModal();
  });
};
document.addEventListener('DOMContentLoaded', () => window.plannerSetupRecurrence());
