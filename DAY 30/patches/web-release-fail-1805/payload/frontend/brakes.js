'use strict';
(() => {
  const panel = document.getElementById('brake-panel');
  if (!panel) return;
  const apply = document.getElementById('brake-apply');
  const release = document.getElementById('brake-release');
  const status = document.getElementById('brake-status');
  const command = document.getElementById('brake-command');
  const pwm = document.getElementById('brake-pwm');
  const mode = document.getElementById('brake-mode');
  const blocker = document.getElementById('brake-blocker');
  const permit = document.getElementById('brake-permit');
  // Visible runtime diagnostics (does not weaken gates).
  let diag = document.getElementById('brake-diag');
  if (!diag) {
    diag = document.createElement('p');
    diag.id = 'brake-diag';
    diag.setAttribute('role', 'status');
    panel.appendChild(diag);
  }
  const JS_VER = 'day30-hmi-timing-1827+strict-fix';
  const modes = { UNKNOWN: 'Невідомо', UNAVAILABLE: 'Недоступний', INACTIVE: 'Неактивний',
                  CH8: 'CH8', WEB_CH8: 'WEB із підтвердженням CH8', WEB: 'WEB без CH8' };
  const permitStates = { BENCH_WAIT_APPLY: 'Очікування APPLY', BENCH_READY: 'Готовий до запиту',
                         BENCH_RELEASE: 'Дозвіл активний', BENCH_FINISHED: 'Цикл завершено' };
  const reasons = {
    BRAKE_PERMISSION_REQUIRED: 'Потрібен дозвіл «Сервісне керування гальмами».',
    BRAKE_SERVICE_REQUIRED: 'Owner не запущений у сервісному режимі.',
    BRAKE_CONTROL_UNAVAILABLE: 'Стан Owner недоступний.',
    BRAKE_SERVICE_CH8_ONLY: 'У цьому циклі RELEASE доступний через CH8.',
    BRAKE_CH8_APPLY_REQUIRED: 'Переведіть CH8 угору в APPLY.',
    BRAKE_HOLD_LEASE_UNAVAILABLE: 'Сервісний цикл ще не готовий або дозвіл Owner сплив.',
    BRAKE_RELEASE_ALREADY_REQUESTED: 'Запит уже прийнято. Потрібне підтвердження через CH8.',
    BRAKE_PWM_UNCONFIRMED: 'Потрібна свіжа узгоджена команда APPLY.',
    BRAKE_RC_LINK_UNAVAILABLE: 'Немає свіжого валідного сигналу ELRS.',
    BRAKE_RC_CHANNEL_INVALID: 'Некоректні дані RC.',
    BRAKE_CH8_POSITION_INVALID: 'Невизначене положення CH8.',
    BRAKE_RC_PROFILE_UNVERIFIED: 'Профіль RC або Pixhawk не підтверджено.',
    BRAKE_THROTTLE_NOT_NEUTRAL: 'CH3 поза нейтраллю.',
    BRAKE_OWNER_LINK_UNAVAILABLE: 'Немає свіжого зв’язку з Pixhawk.',
    BRAKE_OWNER_LEASE_LOST: 'Дозвіл Owner сплив.',
    BRAKE_STORAGE_FAULT: 'Журнал Owner недоступний.',
    BRAKE_STATUS_UNAVAILABLE: 'HMI не отримав стан гальм (API/мережа).',
    BENCH_WINDOW_EXPIRED: 'Вікно сервісного циклу завершено.',
    BENCH_GPIO_UNAVAILABLE: 'Немає свіжого сигналу GPIO17.',
    BENCH_GPIO_STOP: 'Сервісний цикл зупинено через GPIO17.',
    BENCH_GPIO_UNKNOWN: 'Втрачено сигнал GPIO17.',
    BENCH_PRECONDITION_LOST: 'Втрачено умову ізольованого сервісу.',
    BENCH_STOP: 'Сервісний цикл скасовано командою APPLY або STOP.',
    BENCH_CH8_LEFT_RELEASE: 'CH8 вийшов із положення RELEASE.',
    BENCH_HEARTBEAT_LOST: 'Втрачено heartbeat Pixhawk.',
    BENCH_WEB_LEASE_LOST: 'Втрачено підтвердження WEB-сеансу.',
    BENCH_OWNER_LOST: 'Втрачено зв’язок з Owner.',
    BENCH_DISARM_REQUEST: 'Сервісний цикл скасовано запитом DISARM.'
  };
  let applying = false;
  let releasing = false;
  let sequence = 0;
  let current = null;
  let grant = null;

  let lastHttp = '—';
  let lastErr = '—';
  let lastOkAt = '—';

  function reason(code) {
    return Object.prototype.hasOwnProperty.call(reasons, code) ? reasons[code] : (code || 'Причина недоступна.');
  }

  function paintDiag() {
    diag.textContent = `JS ${JS_VER} · HTTP ${lastHttp} · остання помилка: ${lastErr} · останній OK: ${lastOkAt}`;
  }

  function fmtRemain(seconds) {
    if (typeof seconds !== 'number' || !Number.isFinite(seconds)) return null;
    return `${Math.max(0, seconds).toFixed(1)} с`;
  }

  function releaseDisabledReason(data) {
    if (!data) return 'BRAKE_STATUS_UNAVAILABLE';
    if (data.release_blocker != null) return data.release_blocker;
    return null;
  }

  function applyDisabledReason(data) {
    if (!data) return 'BRAKE_STATUS_UNAVAILABLE';
    if (data.apply_available === true) return null;
    // app.py may only set release_blocker=BRAKE_PERMISSION_REQUIRED for both buttons.
    return data.apply_blocker || data.release_blocker || 'BRAKE_CONTROL_UNAVAILABLE';
  }

  function render(data) {
    current = data;
    command.textContent = data?.command || 'UNKNOWN';
    pwm.textContent = data?.pwm ? `(${data.pwm.join('/')} мкс)` : '';
    mode.textContent = modes[data?.service_mode] || modes.UNKNOWN;
    permit.textContent = permitStates[data?.permit] || (data?.service_mode === 'INACTIVE' ? 'Вимкнений' : 'Невідомо');
    const relWhy = releaseDisabledReason(data);
    const appWhy = applyDisabledReason(data);
    const setupLeft = fmtRemain(data?.setup_remaining_s);
    const relLeft = fmtRemain(data?.release_remaining_s);
    const clock = relLeft ? `RELEASE-вікно: ${relLeft}.`
      : (setupLeft ? `Сервісне вікно: ${setupLeft}.` : '');
    const releaseLine = relWhy == null
      ? (data.service_mode === 'WEB'
        ? 'RELEASE доступний через WEB (без діалогу).'
        : 'RELEASE доступний із підтвердженням CH8.')
      : `RELEASE недоступний: ${reason(relWhy)}`;
    const applyLine = appWhy == null
      ? 'APPLY/STOP доступні незалежно від готовності RELEASE.'
      : `APPLY недоступний: ${reason(appWhy)}`;
    blocker.textContent = [releaseLine, applyLine, clock].filter(Boolean).join(' ');
    // APPLY is never gated on release_blocker; server gates stay authoritative.
    if (apply) apply.disabled = applying || appWhy != null;
    if (release) release.disabled = applying || releasing || relWhy != null;
  }

  function abortSignal(ms) {
    if (typeof AbortSignal !== 'undefined' && typeof AbortSignal.timeout === 'function') {
      return AbortSignal.timeout(ms);
    }
    if (typeof AbortController === 'undefined') return undefined;
    const c = new AbortController();
    window.setTimeout(() => c.abort(), ms);
    return c.signal;
  }

  async function refresh() {
    try {
      const reply = await hmiFetch('/api/pixhawk/brakes/status', {signal: abortSignal(1800)});
      lastHttp = String(reply.status);
      if (!reply.ok) {
        lastErr = `status ${reply.status}`;
        paintDiag();
        render(null);
      } else {
        lastErr = '—';
        lastOkAt = new Date().toLocaleTimeString('uk-UA', {hour12: false});
        paintDiag();
        render(await reply.json());
      }
    } catch (err) {
      lastHttp = lastHttp === '—' ? 'ERR' : lastHttp;
      lastErr = (err && err.name) ? err.name : 'fetch';
      paintDiag();
      render(null);
    } finally {
      window.setTimeout(refresh, 500);
    }
  }

  async function keep(expected) {
    if (grant !== expected || document.hidden) return;
    try {
      const reply = await hmiFetch('/api/pixhawk/brakes/keep', {
        method: 'POST', headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({request_id: expected}), signal: abortSignal(250)
      });
      if (reply.status !== 202) throw new Error('Grant expired');
    } catch (_) {
      if (grant === expected) grant = null;
      return;
    }
    if (grant === expected) window.setTimeout(() => keep(expected), 85);
  }

  document.addEventListener('visibilitychange', () => {
    if (document.hidden) grant = null;
  });

  async function send(action) {
    const order = ++sequence;
    const label = action.toUpperCase();
    status.textContent = `${label} · очікуємо відповідь Owner`;
    let message = 'Приймання запиту не підтверджено.';
    try {
      const body = {request_id: crypto.randomUUID()};
      if (action === 'release') body.confirmed = true;
      const reply = await hmiFetch(`/api/pixhawk/brakes/${action}`, {
        method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body),
        signal: abortSignal(2000)
      });
      const result = await reply.json();
      if (result.request_id === body.request_id && reply.status === 202 && result.state === 'REQUESTED') {
        if (action === 'release' && result.mode === 'WEB') {
          message = 'Запит прийнято. До 15 с для WEB APPLY. Перевірте обидва механізми.';
          if (order === sequence && !document.hidden) {
            grant = body.request_id;
            void keep(grant);
          }
        } else {
          message = action === 'release' ? 'Запит прийнято. Переведіть CH8 униз протягом 3 с.'
            : 'Owner прийняв команду APPLY. Перевірте обидва механізми.';
        }
      } else if (result.reason) {
        message = reason(result.reason);
      }
    } catch (_) {}
    if (order === sequence) status.textContent = `${label} · ${message}`;
  }

  // APPLY/STOP: immediate, never blocked by a dialog or an open RELEASE confirm.
  apply?.addEventListener('click', async () => {
    grant = null;
    applying = true;
    render(current);
    await send('apply');
    applying = false;
    render(current);
  });
  release?.addEventListener('click', async () => {
    if (releaseDisabledReason(current) != null) return;
    // Isolated WEB service mode is already explicitly authorized — no second popup.
    // CH8 / WEB_CH8 keep a confirm because the switch still has to move.
    if (current.service_mode !== 'WEB') {
      const prompt = 'Запитати RELEASE? Для відпускання потрібне перемикання CH8.';
      if (!window.confirm(prompt)) return;
    }
    releasing = true;
    render(current);
    await send('release');
    releasing = false;
    render(current);
  });
  paintDiag();
  refresh();
})();
