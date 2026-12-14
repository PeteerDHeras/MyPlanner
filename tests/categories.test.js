const assert = require('node:assert/strict');
const vm = require('node:vm');
const fs = require('node:fs');

// Reproduce el formulario real: el botón name="action" oculta form.action.
const handlers = {};
const status = {textContent: ''};
const body = {textContent: '', innerHTML: ''};
const submitButton = {disabled: false};
const dialog = {
  setAttribute() {},
  addEventListener(name, callback) { handlers[name] = callback; },
  querySelector(selector) {
    if (selector === '[role="status"]') return status;
    if (selector === '.category-dialog-body') return body;
    if (selector === '[aria-label="Cerrar categorías"]') return {addEventListener() {}};
    return null;
  },
  querySelectorAll() { return [submitButton]; },
  showModal() { this.open = true; }
};
const document = {
  createElement() { return dialog; },
  body: {append() {}},
  addEventListener() {},
  querySelectorAll() { return []; }
};
const requests = [];
let response = {
  ok: true, status: 200, redirected: false,
  headers: {get: () => 'application/json'},
  json: async () => ({categories: [], message: 'Categorías actualizadas.'})
};
const window = {};
vm.runInNewContext(fs.readFileSync('static/js/categories.js', 'utf8'), {
  document, window,
  FormData: class extends Map { constructor() { super(); } },
  fetch: async (url, options) => {
    if (!options) return {ok: true, text: async () => '<form>Categorías</form>'};
    requests.push({url, options});
    return response;
  }
});
const form = {
  action: {name: 'action', value: 'delete'},
  getAttribute: name => name === 'action' ? '/ajustes/categorias/42' : null
};
const submit = submitter => handlers.submit({preventDefault() {}, target: form, submitter});

(async () => {
  await window.plannerOpenCategories();
  await submit({name: '', value: ''});
  assert.equal(requests[0].url, '/ajustes/categorias/42');
  assert.equal(requests[0].options.headers.Accept, 'application/json');
  assert.equal(requests[0].options.body.has('action'), false);
  assert.equal(status.textContent, 'Categorías actualizadas.');
  assert.equal(submitButton.disabled, false);

  await submit({name: 'action', value: 'delete'});
  assert.equal(requests[1].url, '/ajustes/categorias/42');
  assert.equal(requests[1].options.body.get('action'), 'delete');

  response = {
    ok: false, status: 404, headers: {get: () => 'text/html'},
    json() { throw new Error('No debe intentar leer HTML como JSON'); }
  };
  await submit();
  assert.equal(status.textContent, 'No se pudo guardar la categoría. Inténtalo de nuevo.');
  response.status = 400;
  await submit();
  assert.match(status.textContent, /El formulario ha caducado/);
  response.redirected = true;
  await submit();
  assert.match(status.textContent, /Tu sesión ha caducado/);
  assert.equal(submitButton.disabled, false);
  console.log('OK: URL de categorías con botón action y errores HTML/sesión');
})().catch(error => { console.error(error); process.exitCode = 1; });
