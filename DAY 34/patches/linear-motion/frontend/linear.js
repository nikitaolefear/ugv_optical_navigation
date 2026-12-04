'use strict';
/** Linear-mission DEMO controls. Talks to /api/status + /api/command (LinearSimulator). */
(function () {
  const el = (id) => document.getElementById(id);
  if (!el('linear-mission')) return;

  let current = null;
  let busy = false;
  let online = false;
  let confirmedRevision = null;

  function render(s) {
    current = s;
    el('linear-state').textContent = s.state;
    el('linear-phase').textContent = s.phase || '—';
    el('linear-goal').textContent = s.goal_reached ? 'ДОСЯГНУТО' : 'в процесі / очікування';
    el('linear-position').textContent = `${Number(s.position_m).toFixed(2)} м`;
    el('linear-target').textContent = s.target_position_m == null ? '—' : `${Number(s.target_position_m).toFixed(2)} м`;
    el('linear-remaining').textContent = `${Number(s.remaining_m || 0).toFixed(2)} м`;
    el('linear-direction').textContent = s.direction || 'HOLD';
    el('linear-progress').textContent = `${Number(s.progress || 0).toFixed(1)} %`;
    el('linear-duty').textContent = `${(100 * Number(s.duty_cmd || 0)).toFixed(2)} %`;
    el('linear-bar').value = Number(s.progress || 0);
    if (s.waypoint_text && document.activeElement !== el('waypoints')) {
      el('waypoints').value = s.waypoint_text;
    }
    el('cyclic').checked = !!s.cyclic;
    controls();
  }

  function controls() {
    const can = document.body.dataset.control === 'yes';
    const blocked = !can || !online || busy || !current;
    el('linear-stop').disabled = !can;
    el('waypoints').disabled = blocked || !['READY', 'STOPPED', 'COMPLETE', 'HOLD'].includes(current?.state);
    el('cyclic').disabled = el('waypoints').disabled;
    el('apply-route').disabled = el('waypoints').disabled;
    el('linear-start').disabled = blocked || !['READY', 'COMPLETE'].includes(current?.state);
    el('linear-reset').disabled = blocked;
  }

  async function command(action, extra = {}) {
    if (busy && action !== 'stop') return;
    busy = true;
    controls();
    const body = {
      action,
      revision: current?.revision,
      request_id: crypto.randomUUID ? crypto.randomUUID() : `${Date.now()}-${Math.random()}`,
      ...extra,
    };
    try {
      const response = await hmiFetch('/api/command', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      });
      const data = await response.json();
      online = true;
      if (!response.ok) {
        if (data.status) render(data.status);
        throw new Error(data.error || 'Помилка сервера');
      }
      render(data);
      el('linear-notice').textContent = data.note || 'OK';
    } catch (error) {
      el('linear-notice').textContent = `${error.message}`;
    } finally {
      busy = false;
      controls();
    }
  }

  async function poll() {
    if (!busy) {
      try {
        const response = await hmiFetch('/api/status');
        if (!response.ok) throw new Error();
        online = true;
        render(await response.json());
      } catch (_) {
        online = false;
        controls();
        el('linear-state').textContent = 'НЕМАЄ ЗВ’ЯЗКУ';
      }
    }
    setTimeout(poll, 400);
  }

  el('apply-route').onclick = () =>
    command('configure', { waypoints: el('waypoints').value, cyclic: el('cyclic').checked });
  el('linear-start').onclick = () => {
    confirmedRevision = current.revision;
    if (el('linear-confirm')) {
      el('linear-route').textContent = el('waypoints').value + (el('cyclic').checked ? ' · цикл' : '');
      el('linear-confirm').showModal();
    } else {
      command('start', { confirmed: true, revision: confirmedRevision });
    }
  };
  if (el('linear-yes')) {
    el('linear-yes').onclick = () => {
      el('linear-confirm').close();
      command('start', { confirmed: true, revision: confirmedRevision });
    };
  }
  if (el('linear-cancel')) {
    el('linear-cancel').onclick = () => el('linear-confirm').close();
  }
  el('linear-stop').onclick = () => {
    if (el('linear-confirm')) el('linear-confirm').close();
    command('stop');
  };
  el('linear-reset').onclick = () => command('reset');

  if (document.body.dataset.status === 'yes') poll();
  controls();
})();
