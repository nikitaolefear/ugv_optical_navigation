'use strict';
(() => {
  const panel = document.getElementById('mission-panel');
  if (!panel || typeof window.hmiFetch !== 'function') return;
  const fields = [
    'task', 'motion', 'phase', 'ready', 'start_block', 'optical', 'connection',
    'owner', 'brakes', 'result', 'reverse_text', 'live_mission', 'power1',
    'hardware_acceptance', 'stop_request', 'stop_delivery', 'still', 'stop_tablet'
  ];
  const start = document.getElementById('mission-start');
  const stop = document.getElementById('mission-stop');
  let token = '';
  let busy = false;

  function text(id, value) {
    const node = document.getElementById('mission-' + id);
    if (node) node.textContent = value == null ? '' : String(value);
  }

  function render(view) {
    fields.forEach((key) => text(key, view[key]));
    text('route', view.route_complete ? 'Маршрут підтверджено сервером' : 'Повний маршрут не підтверджено');
    token = view.confirm_token || '';
    if (start) {
      start.textContent = view.start_label || 'START';
      start.disabled = !view.start_allowed || busy;
    }
    if (stop) stop.disabled = !view.stop_allowed || busy;
  }

  function offline() {
    text('connection', 'Зв’язок втрачено');
    text('owner', 'Owner: недоступний');
    text('stop_tablet', 'STOP з планшета недоступний');
    text('start_block', 'Зв’язок втрачено');
    text('brakes', 'Стан гальм: UNKNOWN');
    if (start) start.disabled = true;
    if (stop) stop.disabled = true;
  }

  async function post(path, body) {
    const reply = await window.hmiFetch(path, {
      method: 'POST',
      headers: {'Content-Type': 'application/json', 'X-CSRF': window.__csrf || ''},
      body: JSON.stringify(body || {})
    });
    const payload = await reply.json();
    if (!reply.ok) {
      text('start_block', payload.error || 'Результат не підтверджено');
      await refresh();
      return null;
    }
    render(payload);
    return payload;
  }

  async function refresh() {
    try {
      const reply = await window.hmiFetch('/api/mission/status');
      if (!reply.ok) {
        offline();
        return;
      }
      render(await reply.json());
    } catch (error) {
      offline();
    }
  }

  async function click(action) {
    if (busy) return;
    busy = true;
    try {
      if (action === 'start') await post('/api/mission/start', {confirm_token: token});
      else if (action === 'prepare') await post('/api/mission/prepare', {});
      else if (action === 'confirm') await post('/api/mission/confirm', {});
      else if (action === 'cancel') await post('/api/mission/cancel', {});
      else if (action === 'stop') await post('/api/mission/stop', {});
    } finally {
      busy = false;
      await refresh();
    }
  }

  document.getElementById('mission-prepare')?.addEventListener('click', () => click('prepare'));
  start?.addEventListener('click', () => click(token ? 'start' : 'confirm'));
  document.getElementById('mission-cancel')?.addEventListener('click', () => click('cancel'));
  stop?.addEventListener('click', () => click('stop'));
  refresh();
  setInterval(refresh, 1000);
})();
