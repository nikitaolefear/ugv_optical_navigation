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
  let banner = document.getElementById('brake-test-banner');
  if (!banner) {
    banner = document.createElement('div');
    banner.id = 'brake-test-banner';
    banner.setAttribute('role', 'status');
    banner.setAttribute('aria-live', 'assertive');
    banner.hidden = true;
    panel.insertBefore(banner, panel.firstChild);
  }
  if (!document.getElementById('brake-test-banner-style')) {
    const style = document.createElement('style');
    style.id = 'brake-test-banner-style';
    style.textContent = [
      '#brake-test-banner{margin:0 0 .75rem;padding:.9rem 1rem;border:2px solid #333;font-weight:700;line-height:1.35}',
      '#brake-test-banner[data-phase="WAIT_START"]{background:#fff3cd;border-color:#856404;color:#856404}',
      '#brake-test-banner[data-phase="GO_OPEN"]{background:#198754;border-color:#0f5132;color:#fff;font-size:1.6rem;text-align:center}',
      '#brake-test-banner[data-phase="RELEASE_ACTIVE"]{background:#cff4fc;border-color:#055160;color:#055160}',
      '#brake-test-banner[data-phase="RECORDING"]{background:#e7e7ff;border-color:#3d3d8f;color:#3d3d8f}',
      '#brake-test-banner[data-phase="DONE"]{background:#d1e7dd;border-color:#0f5132;color:#0f5132}',
      '#brake-test-banner[data-phase="ABORTED"]{background:#f8d7da;border-color:#842029;color:#842029}'
    ].join('');
    document.head.appendChild(style);
  }
  if (!document.getElementById('brake-manual-style')) {
    const style = document.createElement('style');
    style.id = 'brake-manual-style';
    // Sigma Tab A1035 Basic is 1280×800 CSS px in landscape. Buttons stay full width.
    style.textContent = [
      '#brake-panel{box-sizing:border-box;width:100%;max-width:none;padding:0 .75rem 1rem}',
      '#brake-panel *{box-sizing:border-box}',
      '#brake-apply,#brake-release{display:block;width:100%;min-height:4.5rem;margin:0 0 .75rem;',
      'font-size:1.5rem;font-weight:800;letter-spacing:.02em;border-radius:.4rem;border:3px solid #111}',
      '#brake-apply{background:#7f1d1d;color:#fff}',
      '#brake-release{background:#1e3a5f;color:#fff}',
      '#brake-apply:disabled,#brake-release:disabled{opacity:.45}',
      '#brake-mode-line,#brake-server-line,#brake-owner-line,#brake-pixhawk-line,#brake-telemetry-line,',
      '#brake-command-line,#brake-motion-line,#brake-traction-line,#brake-isolation-line,#brake-block-line{margin:.35rem 0;font-size:1.2rem;line-height:1.35}',
      '#brake-server-line[data-state="down"],#brake-owner-line[data-state="down"],#brake-pixhawk-line[data-state="down"],#brake-telemetry-line[data-state="down"]{color:#7f1d1d;font-weight:800}',
      '#brake-server-line[data-state="up"],#brake-owner-line[data-state="up"],#brake-telemetry-line[data-state="up"]{color:#0f5132;font-weight:800}'
    ].join('');
    document.head.appendChild(style);
  }
  function line(id, before) {
    let node = document.getElementById(id);
    if (!node) {
      node = document.createElement('p');
      node.id = id;
      panel.insertBefore(node, before || panel.firstChild);
    }
    return node;
  }
  const modeLine = line('brake-mode-line', apply);
  const serverLine = line('brake-server-line', apply);
  const ownerLine = line('brake-owner-line', apply);
  const pixhawkLine = line('brake-pixhawk-line', apply);
  const telemetryLine = line('brake-telemetry-line', apply);
  const commandLine = line('brake-command-line', apply);
  const motionLine = line('brake-motion-line', apply);
  const tractionLine = line('brake-traction-line', apply);
  const isolationLine = line('brake-isolation-line', apply);
  const blockLine = line('brake-block-line', apply);
  if (apply) {
    apply.textContent = 'ЗАТИСНУТИ · APPLY';
    apply.setAttribute('aria-label', 'Затиснути механічні гальма');
  }
  if (release) {
    release.textContent = 'ВІДПУСТИТИ · RELEASE';
    release.setAttribute('aria-label', 'Відпустити гальма для ручного переміщення.');
  }
  const JS_VER = 'day31-hmi-status';
  const modes = { UNKNOWN: 'Невідомо', UNAVAILABLE: 'Недоступний', INACTIVE: 'Неактивний',
                  CH8: 'CH8', WEB_CH8: 'WEB із підтвердженням CH8', WEB: 'WEB без CH8',
                  WEB_MANUAL: 'WEB ручне переміщення' };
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
    TELEMETRY_STALE: 'Телеметрія не свіжа. RELEASE заблоковано.',
    BRAKE_TEST_GO_CLOSED: 'RELEASE до серверного GO заборонено. Очікуйте СТАРТ на банері.',
    BRAKE_TEST_PHASE_INVALID: 'Фаза тесту відсутня, пошкоджена, застаріла або test_id не збігається.',
    BRAKE_DIAGNOSTIC_ARMED: 'Діагностичний цикл GO ще відкритий. Ручний RELEASE заблоковано.',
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
  let grantEpoch = 0;
  let current = null;
  let serverReached = false;
  let grant = null;
  const OWNER_DOWN = new Set(['BRAKE_CONTROL_UNAVAILABLE', 'BRAKE_SERVICE_REQUIRED', 'BRAKE_STORAGE_FAULT', 'BENCH_OWNER_LOST']);
  const PIXHAWK_DOWN = new Set(['BRAKE_OWNER_LINK_UNAVAILABLE', 'BENCH_HEARTBEAT_LOST', 'BRAKE_HEARTBEAT_UNAVAILABLE']);
  const OWNER_MODES = new Set(['WEB_MANUAL', 'WEB', 'WEB_CH8', 'CH8', 'INACTIVE']);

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

  function telemetryFresh(data) {
    return data?.telemetry_fresh !== false && Array.isArray(data?.pwm) && data.pwm.length === 2
      && data.pwm.every((value) => Number.isInteger(value));
  }

  function ownerAvailable(data) {
    if (!data) return false;
    if (typeof data.owner_available === 'boolean') return data.owner_available;
    const blocker = data.release_blocker || data.apply_blocker;
    if (!data.service_mode || data.service_mode === 'UNKNOWN' || data.service_mode === 'UNAVAILABLE'
        || OWNER_DOWN.has(blocker)) return false;
    return OWNER_MODES.has(data.service_mode);
  }

  function releaseDisabledReason(data) {
    if (!data) return 'BRAKE_STATUS_UNAVAILABLE';
    if (!ownerAvailable(data)) return data.release_blocker || data.apply_blocker || 'BRAKE_CONTROL_UNAVAILABLE';
    // Manual reposition must not ride a diagnostic GO banner. Server remains authoritative.
    if (data.service_mode === 'WEB_MANUAL' && data.test_phase) {
      return data.release_blocker || 'BRAKE_DIAGNOSTIC_ARMED';
    }
    if (data.release_blocker != null) return data.release_blocker;
    if (data.pixhawk_available === false) return 'BRAKE_OWNER_LINK_UNAVAILABLE';
    if (!telemetryFresh(data)) return 'TELEMETRY_STALE';
    return null;
  }

  function applyDisabledReason(data) {
    if (!data) return 'BRAKE_STATUS_UNAVAILABLE';
    if (data.apply_available === true) return null;
    // app.py may only set release_blocker=BRAKE_PERMISSION_REQUIRED for both buttons.
    return data.apply_blocker || data.release_blocker || 'BRAKE_CONTROL_UNAVAILABLE';
  }

  function paintBanner(data) {
    const phase = data && data.test_phase;
    if (!phase) {
      banner.hidden = true;
      banner.textContent = '';
      banner.removeAttribute('data-phase');
      return;
    }
    banner.hidden = false;
    banner.setAttribute('data-phase', phase);
    const goLeft = fmtRemain(data.go_remaining_s);
    const relLeft = fmtRemain(data.release_remaining_s);
    const recLeft = fmtRemain(data.record_remaining_s);
    let text = '';
    if (phase === 'WAIT_START') {
      text = goLeft ? `ОЧІКУЙТЕ СТАРТУ · залишок ${goLeft}` : 'ОЧІКУЙТЕ СТАРТУ';
    } else if (phase === 'GO_OPEN') {
      text = 'СТАРТ';
    } else if (phase === 'RELEASE_ACTIVE') {
      text = relLeft ? `RELEASE АКТИВНИЙ · залишок ${relLeft}` : 'RELEASE АКТИВНИЙ';
    } else if (phase === 'RECORDING') {
      text = recLeft ? `APPLY · запис ще ${recLeft}` : 'APPLY · запис';
    } else if (phase === 'DONE') {
      text = data.test_reason ? `ТЕСТ ЗАВЕРШЕНО · ${data.test_reason}` : 'ТЕСТ ЗАВЕРШЕНО';
    } else if (phase === 'ABORTED') {
      text = data.test_reason ? `ТЕСТ ПЕРЕРВАНО · ${reason(data.test_reason)}` : 'ТЕСТ ПЕРЕРВАНО';
    } else {
      text = String(phase);
    }
    banner.textContent = text;
  }

  function render(data) {
    current = data;
    // Telemetry command/PWM only — not a confirmed physical clamp fact.
    command.textContent = data?.command || 'UNKNOWN';
    pwm.textContent = data?.pwm
      ? `(телеметрія PWM ${data.pwm.join('/')} мкс; не підтвердження фізики)`
      : '';
    mode.textContent = modes[data?.service_mode] || modes.UNKNOWN;
    permit.textContent = permitStates[data?.permit] || (data?.service_mode === 'INACTIVE' ? 'Вимкнений' : 'Невідомо');
    paintBanner(data);
    const relWhy = releaseDisabledReason(data);
    const appWhy = applyDisabledReason(data);
    const manual = data?.service_mode === 'WEB_MANUAL';
    const setupLeft = fmtRemain(data?.setup_remaining_s);
    const relLeft = fmtRemain(data?.release_remaining_s);
    const clock = manual
      ? (data?.permit === 'BENCH_RELEASE'
        ? 'Дозвіл тримається, поки ця сторінка видима. Втрата сеансу затискає гальма.'
        : 'Без вікна 15 с і без банера СТАРТ.')
      : (relLeft ? `RELEASE-вікно: ${relLeft}.`
        : (setupLeft ? `Сервісне вікно: ${setupLeft}.` : ''));
    const releaseLine = relWhy == null
      ? (manual
        ? 'RELEASE доступний з планшета. ELRS не потрібен.'
        : (data.service_mode === 'WEB'
          ? 'RELEASE доступний через WEB (без діалогу).'
          : 'RELEASE доступний із підтвердженням CH8.'))
      : `RELEASE недоступний: ${reason(relWhy)}`;
    const applyLine = appWhy == null
      ? 'APPLY/STOP доступні незалежно від GO та готовності RELEASE.'
      : `APPLY недоступний: ${reason(appWhy)}`;
    blocker.textContent = [releaseLine, applyLine, clock].filter(Boolean).join(' ');
    const reached = serverReached;
    const ownerUp = reached && ownerAvailable(data);
    modeLine.textContent = `Режим: ${modes[data?.service_mode] || modes.UNKNOWN}`;
    serverLine.textContent = reached ? 'Сервер: є' : 'Сервер: немає';
    serverLine.dataset.state = reached ? 'up' : 'down';
    ownerLine.textContent = !reached ? 'Owner: невідомо' : (ownerUp ? 'Owner: доступний' : 'Owner: недоступний');
    ownerLine.dataset.state = ownerUp ? 'up' : (reached ? 'down' : 'unknown');
    const pixhawkBlocker = data?.release_blocker || data?.apply_blocker;
    const pixhawkText = !ownerUp ? 'Pixhawk: не підтверджено'
      : (data?.pixhawk_available === true ? 'Pixhawk: доступний'
        : (data?.pixhawk_available === false || PIXHAWK_DOWN.has(pixhawkBlocker)
          ? 'Pixhawk: недоступний' : 'Pixhawk: не підтверджено'));
    pixhawkLine.textContent = pixhawkText;
    pixhawkLine.dataset.state = pixhawkText.endsWith('недоступний') ? 'down' : 'unknown';
    const fresh = reached && telemetryFresh(data);
    telemetryLine.textContent = !reached || !data ? 'Телеметрія: немає'
      : (fresh ? 'Телеметрія: свіжа' : 'Телеметрія: застаріла або відсутня');
    telemetryLine.dataset.state = fresh ? 'up' : 'down';
    const commandName = data?.command === 'APPLY' ? 'ЗАТИСНУТО'
      : data?.command === 'RELEASE' ? 'ВІДПУЩЕНО' : 'НЕВІДОМО';
    commandLine.textContent = `Команда гальм: ${commandName}`;
    motionLine.textContent = typeof data?.movement_allowed !== 'boolean'
      ? 'Програмний дозвіл руху: не підтверджено'
      : (data.movement_allowed === true
        ? 'Програмний дозвіл руху: дозволено' : 'Програмний дозвіл руху: заборонено');
    const readiness = data?.traction_readiness;
    tractionLine.textContent = readiness && readiness.ready === false ? 'Програмне блокування тяги: активне'
      : (data && data.movement_allowed === false ? 'Програмне блокування тяги: активне'
        : (readiness && readiness.ready === true ? 'Програмне блокування тяги: зняте'
          : 'Програмне блокування тяги: не підтверджено'));
    isolationLine.textContent = data?.physical_drive_interlocked === true
      ? 'Фізична ізоляція: підтверджена' : 'Фізична ізоляція: не підтверджена';
    blockLine.textContent = data
      ? `Блокування: ${releaseLine} ${applyLine}`
      : 'Блокування: немає свіжого стану. RELEASE не надсилається.';
    // APPLY is never gated on release_blocker / GO; server gates stay authoritative.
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
      serverReached = true;
      let body = null;
      try {
        body = await reply.json();
      } catch (_) {
        body = null;
      }
      if (!reply.ok || !body || typeof body !== 'object') {
        dropGrant();
        lastErr = reply.ok ? 'empty' : `status ${reply.status}`;
        paintDiag();
        render(null);
      } else {
        lastErr = '—';
        lastOkAt = new Date().toLocaleTimeString('uk-UA', {hour12: false});
        paintDiag();
        if (!ownerAvailable(body)) dropGrant();
        render(body);
      }
    } catch (err) {
      dropGrant();
      serverReached = false;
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

  function dropGrant() {
    grantEpoch += 1;
    grant = null;
  }
  document.addEventListener('visibilitychange', () => {
    if (document.hidden) dropGrant();
  });
  // Close, screen lock and tab discard. A later pageshow or online event must not RELEASE.
  window.addEventListener('pagehide', dropGrant);
  window.addEventListener('offline', () => {
    dropGrant();
    serverReached = false;
    lastHttp = 'ERR';
    lastErr = 'offline';
    paintDiag();
    render(null);
  });
  window.addEventListener('pageshow', () => {
    // Reload and return from the lock screen only resume the status poll.
  });
  window.addEventListener('online', () => {
    // Wi-Fi return does not send RELEASE. The next poll stays APPLY until a new tap.
  });

  async function send(action) {
    const order = ++sequence;
    const epoch = grantEpoch;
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
        const accepted = result.mode || current?.service_mode;
        if (action === 'release' && (accepted === 'WEB' || accepted === 'WEB_MANUAL')) {
          message = accepted === 'WEB_MANUAL'
            ? 'Запит прийнято. Дозвіл тримається, поки сторінка видима. APPLY затискає одразу. Перевірте обидва механізми.'
            : 'Запит прийнято. До 15 с для WEB APPLY. Перевірте обидва механізми.';
          // KEEP only after this explicit 202. Reload and a restored link do not send RELEASE.
          if (order === sequence && epoch === grantEpoch && !document.hidden) {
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

  // APPLY/STOP: immediate, never blocked by GO or a RELEASE confirm.
  apply?.addEventListener('click', async () => {
    dropGrant();
    applying = true;
    render(current);
    await send('apply');
    applying = false;
    render(current);
  });
  release?.addEventListener('click', async () => {
    if (releaseDisabledReason(current) != null) return;
    // WEB and WEB_MANUAL are explicit tablet requests. CH8 / WEB_CH8 still confirm the switch.
    if (current.service_mode !== 'WEB' && current.service_mode !== 'WEB_MANUAL') {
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
