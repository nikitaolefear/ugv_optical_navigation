'use strict';
(() => {
  const panel = document.getElementById('mission-panel');
  if (!panel || typeof hmiFetch !== 'function') return;
  const fields = [
    'task', 'motion', 'phase', 'ready', 'start_block', 'optical', 'connection', 'owner',
    'brakes', 'target_point', 'stop_request', 'optical_still', 'apply_request', 'pwm_both',
    'brake_physical', 'operator_wait', 'operator_recorded', 'return_blocked', 'completion',
    'scenario_a', 'scenario_b', 'scenario_c', 'result', 'stop_delivery', 'still',
    'stop_tablet', 'session_valid', 'live_mission', 'power1', 'hardware_acceptance',
    'target_distance', 'traveled_distance', 'motion_state', 'block_reasons',
    'stop_state', 'run_result', 'brake_line', 'real_output_line'
  ];
  const start = document.getElementById('mission-start');
  const stop = document.getElementById('mission-stop');
  let token = '';
  let missionId = '';
  let busy = false;

  function text(id, value) {
    const node = document.getElementById('mission-' + id);
    if (node) node.textContent = value == null ? '' : String(value);
  }

  function render(view) {
    fields.forEach((key) => text(key, view[key]));
    token = view.confirm_token || '';
    missionId = view.mission_id || '';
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
    text('brakes', 'Фізичний стан гальм: UNKNOWN');
    text('brake_physical', 'Фізичний стан гальм: UNKNOWN');
    if (start) start.disabled = true;
    if (stop) stop.disabled = true;
  }

  async function post(path, body) {
    const reply = await hmiFetch(path, {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify(body || {})
    });
    const payload = await reply.json();
    if (!reply.ok) text('start_block', payload.error || 'Результат не підтверджено');
    await refresh();
    return reply.ok ? payload : null;
  }

  async function refresh() {
    try {
      const reply = await hmiFetch('/api/mission/status');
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
      if (action === 'start') {
        if (token) await post('/api/mission/start', {confirm_token: token});
        else await post('/api/mission/confirm', {});
      } else if (action === 'prepare') await post('/api/mission/prepare', {});
      else if (action === 'cancel') await post('/api/mission/cancel', {});
      else if (action === 'stop') await post('/api/mission/stop', {});
    } finally {
      busy = false;
      await refresh();
    }
  }

  document.getElementById('mission-prepare').addEventListener('click', () => click('prepare'));
  start.addEventListener('click', () => click('start'));
  document.getElementById('mission-cancel').addEventListener('click', () => click('cancel'));
  stop.addEventListener('click', () => click('stop'));
  document.getElementById('mission-observation').addEventListener('submit', (event) => {
    event.preventDefault();
    const position = document.getElementById('mission-position').value;
    post('/api/mission/observation', {
      mission_id: missionId,
      checkpoint: document.getElementById('mission-checkpoint').value,
      left: document.getElementById('mission-left').checked,
      right: document.getElementById('mission-right').checked,
      position: position,
      fault_note: document.getElementById('mission-fault').value
    });
  });
  refresh();
  setInterval(refresh, 1000);
})();
