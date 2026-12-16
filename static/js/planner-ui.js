/* Shared calendar navigation and date validation for every entry point. */
window.plannerCalendarState = function () {
  try { return JSON.parse(localStorage.getItem('myplanner.calendar.' + document.body.dataset.userId) || '{}'); }
  catch (_) { return {}; }
};
window.plannerSaveCalendar = function (view, date) {
  try { localStorage.setItem('myplanner.calendar.' + document.body.dataset.userId, JSON.stringify({...window.plannerCalendarState(), view, date})); }
  catch (_) { /* El calendario sigue funcionando si el navegador bloquea el almacenamiento. */ }
};
window.plannerCalendarScale = function(value = window.plannerCalendarState().scale) {
  return [75, 90, 100, 110, 125, 150].includes(Number(value)) ? Number(value) : 100;
};
window.plannerSaveCalendarScale = function(value) {
  const scale = window.plannerCalendarScale(value);
  try { localStorage.setItem('myplanner.calendar.' + document.body.dataset.userId, JSON.stringify({...window.plannerCalendarState(), scale})); }
  catch (_) { /* La escala sigue funcionando sin almacenamiento. */ }
  return scale;
};
window.plannerCalendarHeight = height => Math.round(Math.max(420, Math.min(1600, height * .74)));
window.plannerIsReadOnly = () => document.body.dataset.viewAs === 'true';
window.plannerApplyReadOnly = function(root = document) {
  if (!window.plannerIsReadOnly()) return;
  root.querySelectorAll('form').forEach(form => {
    if (form.hasAttribute('data-view-as-return') || form.getAttribute('method')?.toLowerCase() === 'get') return;
    form.querySelectorAll('input, textarea, select, button').forEach(control => { control.disabled = true; });
  });
  root.querySelectorAll('.tarea-checkbox').forEach(control => { control.disabled = true; });
  root.querySelectorAll('.category-picker-trigger').forEach(control => { control.disabled = true; });
};
window.volverAlCalendario = function () {
  if (window.location.pathname === '/dashboard') {
    window.location.hash = 'calendar';
    window.location.reload();
  } else window.location.assign('/dashboard#calendar');
};
window.plannerRangeValid = function (fi, hi, ff, hf) {
  if (!ff && !hf) return true;
  return (ff || fi) + 'T' + (hf || hi || '00:00') > fi + 'T' + (hi || '00:00');
};

window.plannerSetupAllDay = function (form) {
  const checkbox = form.querySelector('input[name="todo_el_dia"]');
  if (!checkbox || checkbox.dataset.bound) return;
  checkbox.dataset.bound = '1';
  const sync = () => {
    ['hora_evento','hora_fin'].forEach((name, index) => {
      const input = form.querySelector('input[name="' + name + '"]');
      if (!input) return;
      if (checkbox.checked) {
        if (!input.disabled) input.dataset.previousValue = input.value;
        input.value = index ? '23:59' : '00:00';
      } else if (input.disabled) input.value = input.dataset.previousValue || '';
      input.disabled = checkbox.checked;
      if (name === 'hora_evento') input.required = !checkbox.checked;
    });
  };
  checkbox.addEventListener('change', sync);
  sync();
};
if (typeof document.addEventListener === 'function') {
  document.addEventListener('DOMContentLoaded', () => {
    document.querySelectorAll('form').forEach(window.plannerSetupAllDay);
    window.plannerApplyReadOnly();
  });
}
