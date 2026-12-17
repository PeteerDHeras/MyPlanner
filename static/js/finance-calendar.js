/* Calendario financiero independiente de eventos y tareas de la agenda. */
(() => {
  const start = () => {
    const element = document.getElementById('finance-calendar');
    if (!element || !window.FullCalendar) return;
    const status = document.getElementById('finance-calendar-status');
    const detail = document.getElementById('finance-calendar-detail');
    let kind = 'all';
    const calendar = new FullCalendar.Calendar(element,{
      locale:'es',firstDay:1,initialView:'dayGridMonth',initialDate:element.dataset.initialDate,
      headerToolbar:{left:'prev,next today',center:'title',right:'dayGridMonth,dayGridWeek,dayGridDay'},
      buttonText:{today:'Hoy',month:'Mes',week:'Semana',day:'Día'},
      height:'auto',dayMaxEvents:4,editable:false,selectable:false,
      events:async (range,success,failure) => {
        status.textContent = 'Cargando movimientos…';
        try {
          const url = new URL(element.dataset.endpoint,location.origin);
          url.search = new URLSearchParams({start:range.startStr,end:range.endStr,tipo:kind});
          const response = await fetch(url,{headers:{Accept:'application/json'}});
          if (response.redirected) throw new Error('Tu sesión ha caducado. Recarga la página para entrar.');
          if (!response.headers.get('Content-Type')?.includes('application/json')) throw new Error('No se pudo cargar el calendario.');
          const data = await response.json();
          if (!response.ok) throw new Error(data.error || 'No se pudo cargar el calendario.');
          success(data);
          status.textContent = `${data.length} ${data.length===1 ? 'movimiento' : 'movimientos'} · ${kind==='all' ? 'ingresos y gastos' : kind==='income' ? 'ingresos' : 'gastos'}`;
        } catch(error) {
          status.textContent = error.message;
          failure(error);
        }
      },
      eventDidMount:info => { info.el.title = `${info.event.title} · ${info.event.extendedProps.estado}`; },
      eventClick:info => {
        info.jsEvent.preventDefault();
        const data = info.event.extendedProps;
        detail.querySelector('h2').textContent = data.concepto;
        detail.querySelector('[data-detail-type]').textContent = data.tipo==='income' ? 'Ingreso' : 'Gasto';
        detail.querySelector('[data-detail-amount]').textContent = `${data.tipo==='income' ? '+' : '−'}${data.importe}`;
        detail.querySelector('[data-detail-amount]').className = data.tipo==='income' ? 'finance-positive' : 'finance-negative';
        detail.querySelector('[data-detail-date]').textContent = data.fecha;
        detail.querySelector('[data-detail-category]').textContent = data.categoria;
        detail.querySelector('[data-detail-state]').textContent = data.estado;
        const link = detail.querySelector('[data-detail-link]');
        const url = new URL('/finanzas',location.origin);
        url.search = new URLSearchParams({pestana:data.source==='entry' ? 'movimientos' : 'suscripciones',periodo:'mes',mes:data.month});
        url.hash = data.source==='entry' ? `finance-entry-${data.itemId}` : `finance-due-${data.itemId}`;
        link.href = url;
        link.textContent = data.source==='entry' ? 'Ver o editar movimiento' : 'Ver vencimiento recurrente';
        detail.showModal();
      }
    });
    document.querySelectorAll('[data-finance-calendar-type]').forEach(button => button.addEventListener('click',() => {
      kind = button.dataset.financeCalendarType;
      document.querySelectorAll('[data-finance-calendar-type]').forEach(other => other.setAttribute('aria-pressed',String(other===button)));
      calendar.refetchEvents();
    }));
    calendar.render();
  };
  if (document.readyState==='loading') document.addEventListener('DOMContentLoaded',start);
  else start();
})();
