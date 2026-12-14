/* Shared calendar navigation and date validation for every entry point. */
window.plannerCalendarState = function () {
  try { return JSON.parse(localStorage.getItem('myplanner.calendar.' + document.body.dataset.userId) || '{}'); }
  catch (_) { return {}; }
};
window.plannerSaveCalendar = function (view, date) {
  try { localStorage.setItem('myplanner.calendar.' + document.body.dataset.userId, JSON.stringify({view, date})); }
  catch (_) { /* El calendario sigue funcionando si el navegador bloquea el almacenamiento. */ }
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
  });
}
