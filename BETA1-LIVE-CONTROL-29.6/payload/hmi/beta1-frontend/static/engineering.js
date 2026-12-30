'use strict';

window.UgvEngineering = (() => {
  const STEPS = [1, 5, 10, 50];
  const CHANNELS = ['L', 'R'];
  const ERROR_UK = {
    forbidden: 'Інженерний доступ відхилено.',
    unauthorized: 'Потрібна інженерна авторизація.',
    blocked: 'Команду заблоковано поточним станом.',
    engineering: 'Активний інженерний режим гальм.',
    revision: 'Ревізія калібрування змінилася. Профіль перечитано.',
    apply_required: 'Спочатку виконайте BOTH / APPLY.',
    duplicate_request: 'Цей request_id уже прийнято. Повтор не надсилається.',
    limits: 'PWM поза межами demo profile.',
    step: 'Неприпустимий крок.',
    invalid: 'Некоректні дані.',
    owner_unavailable: 'Owner недоступний.',
    transport_unavailable: 'Транспорт недоступний.',
    storage: 'Сховище калібрування недоступне.',
    backend_unavailable: 'Немає зв’язку з локальним API.',
    too_large: 'Запит завеликий.',
    http_401: 'Потрібна інженерна авторизація.',
    http_403: 'Операторський доступ не дає інженерних прав.',
    http_409: 'Конфлікт стану або ревізії.',
    http_503: 'API недоступний.'
  };

  let visible = false;
  let authorized = false;
  let loginAvailable = false;
  let pollTimer = null;
  let operatorState = null;
  let operatorOnline = false;
  let brakeState = null;
  let calibration = null;
  let lastRequestId = '';
  let localPending = false;
  let commandNote = 'Команд ще не було.';
  let ackNote = 'ACK: немає';
  let lastError = '';
  let proposed = {L: null, R: null};
  let dragging = {L: false, R: false};
  let draftDirty = false;
  let finishing = false;

  const el = (id) => document.getElementById(id);

  function errorText(err) {
    const code = err && err.message;
    if (code && ERROR_UK[code]) return ERROR_UK[code];
    if (err && err.status && ERROR_UK['http_' + err.status]) return ERROR_UK['http_' + err.status];
    return code ? ('Помилка: ' + code) : 'Невідома помилка';
  }

  function fail(code, status, payload) {
    const err = new Error(code);
    err.status = status;
    err.payload = payload || {error: {code}};
    return err;
  }

  async function hmi(path, options) {
    const response = await fetch(path, Object.assign({cache: 'no-store', credentials: 'same-origin'}, options || {}));
    const data = await response.json().catch(() => ({}));
    if (!response.ok) {
      const code = (data && data.error && data.error.code) || ('http_' + response.status);
      throw fail(code, response.status, data);
    }
    return data;
  }

  async function api(path, options) {
    const headers = Object.assign({'Accept': 'application/json'}, options && options.headers || {});
    let response;
    try {
      response = await fetch('/api/beta1' + path, Object.assign({cache: 'no-store', credentials: 'same-origin'}, options || {}, {headers}));
    } catch (_) {
      throw fail('backend_unavailable', 503);
    }
    const data = await response.json().catch(() => ({}));
    if (!response.ok) {
      const code = (data && data.error && data.error.code) || ('http_' + response.status);
      throw fail(code, response.status, data);
    }
    return data;
  }

  function newRequestId() {
    const rand = Math.random().toString(36).slice(2, 10);
    return 'hmi-' + Date.now().toString(36) + '-' + rand;
  }

  function pwmText(value) {
    return value == null ? 'НЕВІДОМО' : (value + ' мкс');
  }

  function yn(value) {
    if (value === true) return 'ТАК';
    if (value === false) return 'НІ';
    return 'НЕВІДОМО';
  }

  function profileOf(side) {
    return calibration && calibration[side] ? calibration[side] : null;
  }

  function clampProposed(side, value) {
    const p = profileOf(side);
    if (!p || value == null || Number.isNaN(value)) return value;
    return Math.min(p.max_us, Math.max(p.min_us, Math.round(value)));
  }

  function channelStatus(side) {
    const ch = brakeState && brakeState[side];
    if (!brakeState) return {text: 'НЕВІДОМО', cls: 'unknown'};
    if (brakeState.pending) return {text: 'ОЧІКУВАННЯ ACK', cls: 'unknown'};
    if (brakeState.stop) return {text: 'STOP', cls: 'stale'};
    if (!brakeState.fresh) return {text: 'ЗАСТАРІЛО', cls: 'stale'};
    if (!ch || ch.reported_us == null) return {text: 'НЕВІДОМО', cls: 'unknown'};
    if (ch.mismatch === true) return {text: 'РОЗБІЖНІСТЬ', cls: 'stale'};
    if (brakeState.ack && brakeState.ack.ok === false) return {text: 'ВІДМОВА', cls: 'stale'};
    if (brakeState.available === false) return {text: 'ЗАБЛОКОВАНО', cls: 'unknown'};
    return {text: 'УЗГОДЖЕНО', cls: ''};
  }

  function blockReasons() {
    const reasons = [];
    if (!authorized) reasons.push('немає інженерної сесії');
    if (!operatorOnline) reasons.push('немає зв’язку з Backend');
    if (operatorState) {
      if (operatorState.armed === true) reasons.push('стан ARMED');
      if (operatorState.service) reasons.push('активний SERVICE MODE');
      if (operatorState.traction_allowed) reasons.push('тяга дозволена');
      if (operatorState.phase && ['RUNNING', 'PAUSED', 'STOPPING'].includes(operatorState.phase)) {
        reasons.push('місія в роботі');
      }
      if (operatorState.pending && operatorState.pending.action !== 'ENGINEERING') {
        reasons.push('pending ' + operatorState.pending.action);
      }
    }
    if (brakeState) {
      if (!brakeState.fresh) reasons.push('телеметрія Owner застаріла');
      if (brakeState.stop) reasons.push('активний STOP');
      if (brakeState.apply_required) reasons.push('потрібен BOTH / APPLY');
      if (brakeState.pending) reasons.push('очікування ACK');
      if (brakeState.available === false && !reasons.length) reasons.push('команди недоступні');
    } else if (authorized) {
      reasons.push('немає інженерного стану');
    }
    return reasons;
  }

  function liveReadonly() {
    const adapter = (typeof UgvAdapter !== 'undefined') ? UgvAdapter : window.UgvAdapter;
    return !!(adapter && typeof adapter.isLiveReadonly === 'function' && adapter.isLiveReadonly());
  }

  function liveControl() {
    const adapter = (typeof UgvAdapter !== 'undefined') ? UgvAdapter : window.UgvAdapter;
    return !!(adapter && typeof adapter.isLiveControl === 'function' && adapter.isLiveControl());
  }

  function engineeringLocked() {
    return liveReadonly() || liveControl();
  }

  function canCommand(channel, action) {
    if (engineeringLocked()) return false;
    if (!authorized || localPending || finishing) return false;
    if (!brakeState || brakeState.pending) return false;
    if (brakeState.stop && action !== 'STOP') return false;
    if (brakeState.apply_required) return channel === 'BOTH' && action === 'APPLY';
    return brakeState.available === true && brakeState.fresh === true && brakeState.stop === false;
  }

  function canSave() {
    if (engineeringLocked()) return false;
    if (!authorized || localPending || finishing) return false;
    if (!brakeState || brakeState.pending) return false;
    return brakeState.available === true && brakeState.fresh === true && brakeState.stop === false;
  }

  function stopLease() {
    if (pollTimer) {
      clearInterval(pollTimer);
      pollTimer = null;
    }
  }

  function startLease() {
    stopLease();
    if (!visible || !authorized || document.hidden) return;
    pollTimer = setInterval(() => { refreshEngineering(true); }, 400);
    refreshEngineering(true);
  }

  function syncProposedFromState() {
    CHANNELS.forEach(side => {
      if (dragging[side]) return;
      const ch = brakeState && brakeState[side];
      if (proposed[side] == null) {
        const seed = ch && (ch.target_us != null ? ch.target_us : ch.reported_us);
        proposed[side] = seed;
      }
    });
  }

  function fillCalibrationForm(force) {
    if (!calibration) return;
    if (draftDirty && !force) return;
    CHANNELS.forEach(side => {
      const p = calibration[side] || {};
      ['min_us', 'max_us', 'apply_us', 'release_us', 'step_us', 'tolerance_us'].forEach(key => {
        const node = el('cal-' + side + '-' + key);
        if (node && p[key] != null) node.value = p[key];
      });
    });
    draftDirty = false;
    el('eng-cal-rev').textContent = 'Ревізія калібрування: ' + (calibration.revision ?? 'НЕВІДОМО');
  }

  function readChannelDraft(side) {
    const out = {};
    ['min_us', 'max_us', 'apply_us', 'release_us', 'step_us', 'tolerance_us'].forEach(key => {
      out[key] = Number(el('cal-' + side + '-' + key).value);
    });
    return out;
  }

  function renderChannel(side) {
    const ch = (brakeState && brakeState[side]) || {};
    const st = channelStatus(side);
    const mech = (ch.mechanical_state === 'UNKNOWN' || !ch.mechanical_state) ? 'НЕВІДОМО' : String(ch.mechanical_state);
    el('ch-' + side + '-status').textContent = st.text;
    el('ch-' + side + '-status').className = 'metric ' + st.cls;
    el('ch-' + side + '-target').textContent = pwmText(ch.target_us);
    el('ch-' + side + '-reported').textContent = brakeState && brakeState.fresh ? pwmText(ch.reported_us) : (brakeState ? 'ЗАСТАРІЛО' : 'НЕВІДОМО');
    el('ch-' + side + '-fresh').textContent = !brakeState ? 'НЕВІДОМО' : (brakeState.fresh ? 'СВІЖЕ' : 'ЗАСТАРІЛО');
    el('ch-' + side + '-fresh').className = 'sub ' + (!brakeState || !brakeState.fresh ? 'stale' : '');
    el('ch-' + side + '-mech').textContent = mech;
    const p = profileOf(side);
    el('ch-' + side + '-cal').textContent = p
      ? ('APPLY ' + p.apply_us + ' · RELEASE ' + p.release_us + ' · крок ' + p.step_us)
      : 'НЕВІДОМО';
    el('ch-' + side + '-mismatch').textContent = ch.mismatch === true ? 'РОЗБІЖНІСТЬ ІЗ ЗАДАНОЮ ПОЗИЦІЄЮ' :
      ch.mismatch === false ? 'Збіг із заданою позицією каналу' : 'НЕВІДОМО';
    const slider = el('ch-' + side + '-slider');
    const exact = el('ch-' + side + '-exact');
    if (p) {
      slider.min = p.min_us;
      slider.max = p.max_us;
    }
    const shown = proposed[side];
    if (shown != null) {
      if (!dragging[side]) slider.value = shown;
      if (document.activeElement !== exact) exact.value = shown;
    }
    el('ch-' + side + '-proposed').textContent = shown == null ? 'НЕВІДОМО' : (shown + ' мкс · локально, ще не POSITION');
    const applyBtn = el('ch-' + side + '-apply');
    const releaseBtn = el('ch-' + side + '-release');
    const posBtn = el('ch-' + side + '-position');
    applyBtn.disabled = !canCommand(side, 'APPLY');
    releaseBtn.disabled = !canCommand(side, 'RELEASE');
    posBtn.disabled = !canCommand(side, 'POSITION') || shown == null;
    slider.disabled = !authorized || localPending;
    exact.disabled = !authorized || localPending;
    document.querySelectorAll('[data-nudge="' + side + '"]').forEach(btn => {
      btn.disabled = !canCommand(side, 'NUDGE');
    });
    el('ch-' + side + '-use-apply').disabled = !authorized || !brakeState || !brakeState.fresh || ch.reported_us == null;
    el('ch-' + side + '-use-release').disabled = !authorized || !brakeState || !brakeState.fresh || ch.reported_us == null;
  }

  function render() {
    const login = el('eng-login');
    const panel = el('eng-panel');
    login.classList.toggle('hidden', authorized);
    panel.classList.toggle('hidden', !authorized);
    el('eng-login-hint').textContent = liveReadonly()
      ? 'LIVE_READONLY: інженерний вхід заблоковано. Показано лише стан.'
      : liveControl()
        ? 'LIVE_CONTROL: інженерний вхід і PWM закриті до окремого контракту.'
        : (loginAvailable
          ? 'Введіть інженерний код локального DEMO. Код не зберігається в браузері.'
          : 'Інженерний код зараз недоступний у проксі. Операторський токен інженерних прав не дає.');
    el('eng-login-btn').disabled = !loginAvailable || engineeringLocked();
    if (el('eng-open-brakes')) el('eng-open-brakes').disabled = engineeringLocked();
    if (el('eng-live-lock')) el('eng-live-lock').classList.toggle('hidden', !liveReadonly());
    if (el('eng-live-control-lock')) el('eng-live-control-lock').classList.toggle('hidden', !liveControl());

    const observer = liveReadonly();
    const role = authorized && visible ? 'ІНЖЕНЕР' : (observer ? 'СПОСТЕРІГАЧ' : 'ОПЕРАТОР');
    if (visible) el('role-badge').textContent = role;

    const st = operatorState || {};
    el('eng-demo').textContent = observer ? 'LIVE_READONLY' : liveControl() ? 'LIVE_CONTROL' :
      ((st.transport === 'DEMO' || (brakeState && brakeState.transport === 'DEMO')) ? 'DEMO' : (st.transport || 'НЕВІДОМО'));
    el('eng-role').textContent = authorized ? 'ІНЖЕНЕР' : (observer ? 'СПОСТЕРІГАЧ' : 'ОПЕРАТОР');
    el('eng-arm').textContent = st.armed === true ? 'ARMED' : st.armed === false ? 'DISARMED' : 'НЕВІДОМО';
    el('eng-owner').textContent = brakeState ? (brakeState.fresh ? 'OWNER ДОСТУПНИЙ' : 'OWNER НЕДОСТУПНИЙ') : (st.fresh ? 'OWNER ДОСТУПНИЙ' : 'НЕВІДОМО');
    el('eng-fresh').textContent = brakeState ? (brakeState.fresh ? 'СВІЖА' : 'ЗАСТАРІЛА') : (st.fresh ? 'СВІЖА' : 'НЕВІДОМО');
    el('eng-mode').textContent = brakeState ? (brakeState.active ? 'АКТИВНИЙ' : 'ВИМКНЕНИЙ') : (st.engineering_active ? 'АКТИВНИЙ' : 'НЕВІДОМО');
    el('eng-traction').textContent = st.traction_allowed === true ? 'TRACTION_ALLOWED' : st.traction_allowed === false ? 'ТЯГА ЗАБОРОНЕНА' : 'НЕВІДОМО';
    const reasons = blockReasons();
    el('eng-blocks').textContent = reasons.length ? reasons.join(' · ') : 'Блокувань немає';
    el('eng-lease').textContent = brakeState && brakeState.active ? ('Строк зв’язку з екраном: ' + Math.max(0, brakeState.lease_ms || 0) + ' мс') : 'Інженерний режим неактивний';
    el('eng-apply-req').textContent = brakeState && brakeState.apply_required ? 'Потрібен BOTH / APPLY' : 'BOTH / APPLY не вимагається';
    el('eng-cmd').textContent = commandNote;
    el('eng-ack').textContent = ackNote;
    el('eng-error').textContent = lastError;
    el('eng-rev').textContent = 'Ревізія: ' + ((brakeState && brakeState.revision) || (calibration && calibration.revision) || 'НЕВІДОМО');

    CHANNELS.forEach(renderChannel);
    el('both-apply').disabled = !canCommand('BOTH', 'APPLY');
    el('both-release').disabled = !canCommand('BOTH', 'RELEASE');
    document.querySelectorAll('[data-nudge="BOTH"]').forEach(btn => {
      btn.disabled = !canCommand('BOTH', 'NUDGE');
    });
    el('eng-save-cal').disabled = !canSave();
    el('eng-cancel-cal').disabled = !authorized || !draftDirty;
    el('eng-finish').disabled = !authorized || localPending || !(brakeState && brakeState.active) || !!((brakeState && brakeState.pending));
    el('eng-logout').disabled = !authorized;
    if (brakeState && brakeState.pending) {
      commandNote = 'Команда ' + (brakeState.pending.action || '') + ' / ' + (brakeState.pending.channel || '') + ' · очікування ACK';
      el('eng-cmd').textContent = commandNote;
    }
  }

  async function refreshSession() {
    try {
      const s = await hmi('/hmi/engineering/session');
      authorized = !!s.authorized;
      loginAvailable = !!s.engineer_login_available;
    } catch (_) {
      authorized = false;
    }
  }

  async function refreshEngineering(fromPoll) {
    if (!authorized) {
      brakeState = null;
      render();
      return;
    }
    try {
      const headers = {};
      if (visible && !document.hidden && lastRequestId) headers['X-Brake-Request'] = lastRequestId;
      brakeState = await api('/engineering/brakes/state', {headers});
      if (!fromPoll || !calibration) {
        calibration = await api('/engineering/brakes/calibration');
        fillCalibrationForm(false);
      }
      if (brakeState.ack) {
        const a = brakeState.ack;
        ackNote = 'ACK ' + (a.ok ? 'OK' : 'ВІДМОВА') + ' · ' + (a.action || '') + ' / ' + (a.channel || '') +
          (a.request_id ? ' · ' + a.request_id : '') + (a.reason ? ' · ' + a.reason : '');
      }
      lastError = '';
      syncProposedFromState();
    } catch (err) {
      lastError = errorText(err);
      if (err.status === 401 || err.status === 403) authorized = false;
    }
    render();
  }

  async function waitIdle() {
    const deadline = Date.now() + 4000;
    while (Date.now() < deadline) {
      await refreshEngineering(true);
      if (!brakeState || !brakeState.pending) return brakeState;
      await new Promise(r => setTimeout(r, 200));
    }
    return brakeState;
  }

  async function sendCommand(channel, action, extra) {
    const closing = channel === 'BOTH' && action === 'APPLY';
    if (!canCommand(channel, action) && !(closing && brakeState && !brakeState.pending && !localPending)) {
      lastError = 'Команду зараз надіслати не можна.';
      render();
      return null;
    }
    if (localPending || (brakeState && brakeState.pending)) {
      lastError = 'Дочекайтеся завершення попередньої команди. STOP лишається доступним.';
      render();
      return null;
    }
    const revision = (brakeState && brakeState.revision) || (calibration && calibration.revision);
    const body = Object.assign({
      request_id: newRequestId(),
      revision,
      channel,
      action
    }, extra || {});
    localPending = true;
    lastError = '';
    commandNote = 'Надіслано ' + action + ' / ' + channel;
    render();
    try {
      const accepted = await api('/engineering/brakes/commands', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify(body)
      });
      lastRequestId = accepted.request_id || body.request_id;
      commandNote = 'Прийнято ' + lastRequestId + ' · очікування ACK';
      const done = await waitIdle();
      if (done && done.ack && done.ack.request_id === lastRequestId) {
        commandNote = done.ack.ok ? ('ACK OK · ' + action + ' / ' + channel) : ('ACK ВІДМОВА · ' + (done.ack.reason || ''));
      } else if (done && done.pending) {
        lastError = 'Таймаут очікування ACK. Команда автоматично не повторюється.';
      }
      CHANNELS.forEach(side => {
        const ch = done && done[side];
        if (ch && ch.target_us != null && !dragging[side]) proposed[side] = ch.target_us;
      });
      return done;
    } catch (err) {
      lastError = errorText(err) + ' Автоматичного повтору немає.';
      if (err.message === 'revision') {
        try { calibration = await api('/engineering/brakes/calibration'); fillCalibrationForm(true); } catch (_) {}
      }
      return null;
    } finally {
      localPending = false;
      render();
    }
  }

  async function saveCalibration() {
    if (!canSave()) {
      lastError = 'Збереження калібрування зараз заблоковане.';
      render();
      return;
    }
    const reason = (el('eng-cal-reason').value || '').trim();
    if (!reason) {
      lastError = 'Вкажіть причину збереження калібрування.';
      render();
      return;
    }
    localPending = true;
    render();
    try {
      const before = {
        L: brakeState && brakeState.L ? brakeState.L.reported_us : null,
        R: brakeState && brakeState.R ? brakeState.R.reported_us : null
      };
      calibration = await api('/engineering/brakes/calibration', {
        method: 'PUT',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({
          expected_revision: calibration.revision,
          reason,
          L: readChannelDraft('L'),
          R: readChannelDraft('R')
        })
      });
      fillCalibrationForm(true);
      commandNote = 'Калібрування збережено. POSITION/RELEASE не надсилались.';
      await refreshEngineering(false);
      const afterL = brakeState && brakeState.L ? brakeState.L.reported_us : null;
      const afterR = brakeState && brakeState.R ? brakeState.R.reported_us : null;
      if (before.L !== afterL || before.R !== afterR) {
        commandNote += ' PWM змінено Owner незалежно від збереження.';
      }
    } catch (err) {
      lastError = errorText(err) + ' Автоматичного повтору немає.';
      if (err.message === 'revision' || err.status === 409) {
        try {
          calibration = await api('/engineering/brakes/calibration');
          fillCalibrationForm(true);
        } catch (_) {}
      }
    } finally {
      localPending = false;
      render();
    }
  }

  async function finishMode() {
    finishing = true;
    render();
    try {
      await sendCommand('BOTH', 'APPLY');
      const deadline = Date.now() + 4000;
      while (Date.now() < deadline) {
        await refreshEngineering(true);
        if (brakeState && brakeState.active === false && !brakeState.pending) break;
        await new Promise(r => setTimeout(r, 200));
      }
      if (brakeState && brakeState.active === false) {
        commandNote = 'Інженерний режим завершено. active=false.';
        lastRequestId = '';
      } else {
        lastError = 'Завершення не підтверджено. Автоматичного повтору немає.';
      }
    } finally {
      finishing = false;
      render();
    }
  }

  function bindChannel(side) {
    const slider = el('ch-' + side + '-slider');
    const exact = el('ch-' + side + '-exact');
    slider.addEventListener('pointerdown', () => { dragging[side] = true; });
    slider.addEventListener('pointerup', () => { dragging[side] = false; });
    slider.addEventListener('input', () => {
      proposed[side] = clampProposed(side, Number(slider.value));
      exact.value = proposed[side];
      el('ch-' + side + '-proposed').textContent = proposed[side] + ' мкс · локально, ще не POSITION';
    });
    exact.addEventListener('change', () => {
      proposed[side] = clampProposed(side, Number(exact.value));
      slider.value = proposed[side];
      renderChannel(side);
    });
    el('ch-' + side + '-apply').onclick = () => sendCommand(side, 'APPLY');
    el('ch-' + side + '-release').onclick = () => sendCommand(side, 'RELEASE');
    el('ch-' + side + '-position').onclick = () => sendCommand(side, 'POSITION', {pwm_us: proposed[side]});
    document.querySelectorAll('[data-nudge="' + side + '"]').forEach(btn => {
      btn.onclick = () => sendCommand(side, 'NUDGE', {delta_us: Number(btn.dataset.delta)});
    });
    el('ch-' + side + '-use-apply').onclick = () => {
      const v = brakeState && brakeState[side] && brakeState[side].reported_us;
      if (v == null) return;
      el('cal-' + side + '-apply_us').value = v;
      draftDirty = true;
      render();
    };
    el('ch-' + side + '-use-release').onclick = () => {
      const v = brakeState && brakeState[side] && brakeState[side].reported_us;
      if (v == null) return;
      el('cal-' + side + '-release_us').value = v;
      draftDirty = true;
      render();
    };
  }

  function bind() {
    el('eng-open-brakes').onclick = () => {
      if (engineeringLocked()) {
        lastError = liveControl()
          ? 'LIVE_CONTROL: інженерне керування PWM закрите.'
          : 'LIVE_READONLY: інженерне керування PWM закрите.';
        render();
        return;
      }
      document.querySelectorAll('.section').forEach(s => s.classList.toggle('active', s.id === 'section-brakes'));
      document.querySelectorAll('.nav-btn').forEach(b => b.setAttribute('aria-current', b.dataset.section === 'settings' ? 'page' : 'false'));
      onSection('brakes');
    };
    el('eng-back-settings').onclick = () => {
      document.querySelector('.nav-btn[data-section="settings"]').click();
    };
    el('eng-login-btn').onclick = async () => {
      if (engineeringLocked()) {
        lastError = liveControl()
          ? 'LIVE_CONTROL: інженерний вхід і PWM заблоковано.'
          : 'LIVE_READONLY: інженерний вхід і PWM заблоковано.';
        render();
        return;
      }
      const field = el('eng-secret');
      const secret = field.value;
      field.value = '';
      try {
        await hmi('/hmi/engineering/login', {
          method: 'POST',
          headers: {'Content-Type': 'application/json'},
          body: JSON.stringify({secret})
        });
        authorized = true;
        lastError = '';
        lastRequestId = '';
        proposed = {L: null, R: null};
        if (visible) startLease();
        await refreshEngineering(false);
      } catch (err) {
        authorized = false;
        lastError = errorText(err);
        render();
      }
    };
    el('eng-logout').onclick = async () => {
      stopLease();
      lastRequestId = '';
      try { await hmi('/hmi/engineering/logout', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: '{}'}); } catch (_) {}
      authorized = false;
      brakeState = null;
      render();
    };
    CHANNELS.forEach(bindChannel);
    document.querySelectorAll('[data-nudge="BOTH"]').forEach(btn => {
      btn.onclick = () => sendCommand('BOTH', 'NUDGE', {delta_us: Number(btn.dataset.delta)});
    });
    el('both-apply').onclick = () => sendCommand('BOTH', 'APPLY');
    el('both-release').onclick = () => sendCommand('BOTH', 'RELEASE');
    el('eng-save-cal').onclick = saveCalibration;
    el('eng-cancel-cal').onclick = () => { fillCalibrationForm(true); render(); };
    el('eng-finish').onclick = finishMode;
    ['L', 'R'].forEach(side => {
      ['min_us', 'max_us', 'apply_us', 'release_us', 'step_us', 'tolerance_us'].forEach(key => {
        el('cal-' + side + '-' + key).addEventListener('input', () => { draftDirty = true; render(); });
      });
    });
    document.addEventListener('visibilitychange', () => {
      if (document.hidden) stopLease();
      else if (visible && authorized) startLease();
    });
    window.addEventListener('pagehide', () => { stopLease(); lastRequestId = ''; });
  }

  function onSection(name) {
    visible = name === 'brakes';
    if (!visible) {
      stopLease();
      lastRequestId = '';
      if (el('role-badge')) el('role-badge').textContent = liveReadonly() ? 'СПОСТЕРІГАЧ' : 'ОПЕРАТОР';
    } else {
      refreshSession().then(() => {
        if (authorized) startLease();
        else render();
      });
    }
    render();
  }

  function onOperatorState(state, online) {
    operatorState = state;
    operatorOnline = online;
    if (visible) render();
  }

  async function boot() {
    bind();
    await refreshSession();
    render();
  }

  return {boot, onSection, onOperatorState, isVisible: () => visible};
})();
