'use strict';

const el = (id) => document.getElementById(id);
const STORE = 'ugv-beta1-ui';
const PHASE_UK = {
  IDLE: 'Очікування', READY: 'Готово', RUNNING: 'Виконується', PAUSED: 'Пауза',
  STOPPING: 'Зупинка', COMPLETE: 'Завершено', CANCELLED: 'Скасовано', STOPPED: 'STOP'
};

const ui = loadUi();
const role = 'operator';
let state = null;
let telemetrySnap = null;
let missions = [];
let missionsSig = '';
let editingId = null;
let favOnly = false;
let confirmAction = null;
let online = false;

function loadUi() {
  try { return JSON.parse(localStorage.getItem(STORE) || '{}'); } catch (_) { return {}; }
}
function saveUi(patch) {
  Object.assign(ui, patch);
  localStorage.setItem(STORE, JSON.stringify(ui));
}
function notice(text) { el('notice').textContent = text || ''; }
function errText(err) { return UgvAdapter.errorText(err); }
function yn(value) {
  if (value === true) return 'ТАК';
  if (value === false) return 'НІ';
  return 'НЕВІДОМО';
}
function detailsText(details) {
  if (!details || typeof details !== 'object') return '';
  return Object.entries(details).map(([k, v]) => k + ': ' + (v && typeof v === 'object' ? JSON.stringify(v) : String(v))).join(' · ');
}
function fmt(value, digits, unit) {
  if (value === null || value === undefined || value === '') return 'НЕВІДОМО';
  if (typeof value === 'number') return value.toFixed(digits) + (unit ? ' ' + unit : '');
  return String(value);
}
function freshness(item) {
  if (!item) return {cls: 'unknown', text: 'НЕВІДОМО'};
  if (item.fresh === false || (typeof item.age_ms === 'number' && item.age_ms > 500)) {
    return {cls: 'stale', text: 'ЗАСТАРІЛО'};
  }
  return {cls: '', text: 'СВІЖЕ'};
}
function val(item, key, digits, unit) {
  const f = freshness(item);
  if (!item) return 'НЕВІДОМО';
  if (f.cls) return f.text;
  if (item[key] === null || item[key] === undefined) return 'НЕВІДОМО';
  return digits == null ? String(item[key]) : fmt(item[key], digits, unit);
}

const POWER_STATUS_UK = {
  UNKNOWN: 'Невідомо',
  STALE: 'Дані застаріли',
  OK: 'OK',
  FAULT: 'FAULT',
  IDLE: 'IDLE',
  ACTIVE: 'ACTIVE'
};
function ownSource(payload, name) {
  if (!payload || !name) return {view: null, item: null};
  const power = payload.power || (payload.telemetry && payload.telemetry.power) || null;
  const data = (payload.telemetry && payload.telemetry.data) || payload.data || null;
  const view = power && typeof power[name] === 'object' ? power[name] : null;
  const item = data && typeof data[name] === 'object' ? data[name] : null;
  return {view, item};
}
function powerSource(name) {
  // Use one coherent response, never combine status from one frame with
  // measurements from another. The state response is the authoritative
  // snapshot for this render; telemetry is only a fallback.
  const payload = state || telemetrySnap;
  const {view, item} = ownSource(payload, name);
  const raw = (view && view.status) || (item && item.status) || 'UNKNOWN';
  const reported = Object.prototype.hasOwnProperty.call(POWER_STATUS_UK, raw) ? raw : 'UNKNOWN';
  const status = !online && reported !== 'UNKNOWN' ? 'STALE' : reported;
  const measurements = Object.assign({}, item || {}, view || {});
  return {name, status, view: measurements, power: view, data: item};
}
function powerStatusText(status) {
  return POWER_STATUS_UK[status] || 'Невідомо';
}
function powerStatusCls(status) {
  if (status === 'FAULT') return 'fault';
  if (status === 'STALE') return 'stale';
  if (status === 'UNKNOWN' || !status) return 'unknown';
  if (status === 'ACTIVE') return 'active';
  if (status === 'OK' || status === 'IDLE') return 'ok';
  return 'unknown';
}
function powerMeasure(src, key, digits, unit) {
  if (!src) return 'Невідомо';
  if (src.status === 'STALE') return 'Дані застаріли';
  if (src.status === 'UNKNOWN') return 'Невідомо';
  const item = src.view;
  if (!item || item[key] === null || item[key] === undefined || item[key] === '') {
    return src.status === 'UNKNOWN' ? 'Невідомо' : 'НЕВІДОМО';
  }
  if (typeof item[key] === 'number' && digits != null) return item[key].toFixed(digits) + (unit ? ' ' + unit : '');
  return String(item[key]);
}
function powerFaultText(sources) {
  const faults = sources.filter(s => s.status === 'FAULT').map(s => {
    if (s.name === 'battery') return 'АКБ';
    if (s.name === 'vesc_c') return 'VESC C';
    return 'VESC D';
  });
  return faults.length ? ('УВАГА · FAULT: ' + faults.join(', ')) : '';
}
function applyFaultBanner(id, text) {
  const node = el(id);
  if (!node) return;
  node.textContent = text || '';
  node.classList.toggle('hidden', !text);
}
function applyPowerCard(cardId, metricId, src) {
  const metric = el(metricId);
  if (metric) {
    metric.textContent = powerStatusText(src.status);
    metric.className = 'metric ' + powerStatusCls(src.status);
    metric.dataset.status = src.status;
  }
  const card = cardId ? el(cardId) : null;
  if (card) card.classList.toggle('fault-card', src.status === 'FAULT');
}
function download(name, blob) {
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}
function ask(title, text, action) {
  confirmAction = action;
  el('confirm-title').textContent = title;
  el('confirm-text').textContent = text;
  el('confirm').showModal();
}

function applyTheme(theme) {
  document.documentElement.dataset.theme = theme;
  saveUi({theme});
}
function applyRole() {
  document.body.classList.remove('role-engineer');
  document.body.classList.add('role-operator');
  el('role-badge').textContent = 'ОПЕРАТОР';
}
function showSection(name) {
  document.querySelectorAll('.section').forEach(s => s.classList.toggle('active', s.id === 'section-' + name));
  document.querySelectorAll('.nav-btn').forEach(b => b.setAttribute('aria-current', b.dataset.section === name ? 'page' : 'false'));
  saveUi({section: name});
  if (window.UgvEngineering) UgvEngineering.onSection(name);
}
function showTel(tab) {
  document.querySelectorAll('[data-tel]').forEach(b => b.setAttribute('aria-selected', b.dataset.tel === tab ? 'true' : 'false'));
  document.querySelectorAll('#section-telemetry .tab-panel').forEach(p => p.classList.toggle('active', p.id === 'tel-' + tab));
  saveUi({telTab: tab});
}
function showSet(tab) {
  document.querySelectorAll('[data-set]').forEach(b => b.setAttribute('aria-selected', b.dataset.set === tab ? 'true' : 'false'));
  document.querySelectorAll('#section-settings .tab-panel').forEach(p => p.classList.toggle('active', p.id === 'set-' + tab));
  saveUi({setTab: tab});
}
function showLog(tab) {
  document.querySelectorAll('[data-log]').forEach(b => b.setAttribute('aria-selected', b.dataset.log === tab ? 'true' : 'false'));
  saveUi({logTab: tab});
  refreshLogs();
}

function draftFromForm() {
  const type = el('m-type').value;
  const params = {
    forward_mps: Number(el('m-fwd').value),
    reverse_mps: Number(el('m-rev').value),
    accel_mps2: Number(el('m-acc').value),
    decel_mps2: Number(el('m-dec').value),
    tolerance_m: Number(el('m-tol').value)
  };
  const body = {
    name: el('m-name').value.trim() || 'Чернетка',
    map_id: (state && state.profile && state.profile.map_id) || 'synthetic-test-only',
    type, favorite: el('m-fav').checked, params
  };
  if (type === 'GO_TO_MARKER') body.marker_id = Number(el('m-marker').value);
  if (type === 'GO_TO_DISTANCE') body.m = Number(el('m-distance').value);
  return body;
}
function saveDraft() { saveUi({draft: draftFromForm(), editingId}); }
function fillDraft(d) {
  if (!d) return;
  el('m-name').value = d.name || '';
  el('m-type').value = d.type || 'GO_TO_DISTANCE';
  if (d.marker_id != null) el('m-marker').value = String(d.marker_id);
  if (d.m != null) el('m-distance').value = d.m;
  const p = d.params || (state && state.defaults) || {};
  el('m-fwd').value = p.forward_mps ?? 0.5;
  el('m-rev').value = p.reverse_mps ?? 0.3;
  el('m-acc').value = p.accel_mps2 ?? 0.2;
  el('m-dec').value = p.decel_mps2 ?? 0.2;
  el('m-tol').value = p.tolerance_m ?? 0.05;
  el('m-fav').checked = !!d.favorite;
  syncTypeFields();
}
function syncTypeFields() {
  const type = el('m-type').value;
  el('m-marker-wrap').classList.toggle('hidden', type !== 'GO_TO_MARKER');
  el('m-dist-wrap').classList.toggle('hidden', type !== 'GO_TO_DISTANCE');
}

function drawCorridor(svg, profile, position, target) {
  if (!svg || !profile) return;
  const min = profile.min_m, max = profile.max_m;
  const x = (m) => 30 + ((m - min) / (max - min)) * 580;
  const marks = profile.markers.map(m =>
    `<g><line x1="${x(m.m)}" y1="40" x2="${x(m.m)}" y2="78" stroke="#7f93a8"/><text x="${x(m.m)}" y="98" text-anchor="middle" fill="currentColor" font-size="11">${m.id}</text><text x="${x(m.m)}" y="30" text-anchor="middle" fill="#9aabbc" font-size="10">${m.m}м</text></g>`
  ).join('');
  const pos = position == null ? '' : `<circle cx="${x(position)}" cy="59" r="8" fill="#2f6fed"/><text x="${x(position)}" y="76" text-anchor="middle" fill="#2f6fed" font-size="11">UGV</text>`;
  const tgt = target == null ? '' : `<polygon points="${x(target)},48 ${x(target)-7},36 ${x(target)+7},36" fill="#c4921a"/>`;
  svg.innerHTML = `<line x1="30" y1="59" x2="610" y2="59" stroke="#3a4a5c" stroke-width="6"/>${marks}${pos}${tgt}<text x="30" y="114" fill="currentColor" font-size="11">HOME 0 м</text>`;
}

function renderCycle() {
  const supported = state.transport === 'DEMO' && state.cycle_supported === true;
  const cycle = supported && state.cycle;
  el('m-cycle-card').classList.toggle('hidden', !supported);
  el('h-cycle-card').classList.toggle('hidden', !cycle);
  el('m-cycle-plan').disabled = !supported || !online || !state.fresh || state.stop ||
      !!state.pending || !!state.service || !!state.engineering_active ||
      ['RUNNING', 'PAUSED', 'STOPPING'].includes(state.phase);
  if (supported && state.profile) el('m-cycle-target').max = state.profile.max_m;
  if (!cycle) return;
  el('h-cycle-count').textContent = online && state.fresh ? cycle.completed + ' / ' + cycle.repeats : 'Дані застаріли';
  const labels = {READY: 'Готово', RUNNING: 'Виконується', COMPLETE: 'Завершено', STOPPED: 'STOP', CANCELLED: 'Скасовано'};
  el('h-cycle-status').textContent = online && state.fresh
    ? (state.phase === 'PAUSED' ? 'Пауза' : labels[cycle.status] || 'Невідомо') +
      (cycle.status === 'RUNNING' ? ' · ' + (cycle.leg === 'OUTBOUND' ? 'до цілі' : 'до HOME') : '')
    : 'Поточний стан не підтверджено';
}

const STOP_REASON_UK = {
  STOP: 'Команда STOP', estop: 'Аварійний STOP', lost_permit: 'Втрачено дозвіл',
  lost_position: 'Втрачено позицію', brake_interlock: 'Блокування гальм',
  unsafe: 'Небезпечний стан', timeout: 'Таймаут підтвердження',
  owner_restart: 'Перезапуск Owner', owner_stop: 'STOP від Owner',
  owner_rejected: 'Owner відхилив команду', overshoot: 'Вихід за ціль',
  outside_tolerance: 'Поза допуском', service_interlock: 'Блокування SERVICE',
  engineering_client_timeout: 'Таймаут інженерного клієнта',
  engineering_interlock: 'Інженерне блокування', engineering_rejected: 'Інженерну команду відхилено',
  cycle_interlock: 'Блокування циклу', restart: 'Перезапуск Backend'
};

function stopDiagnosticText(d) {
  const reason = Object.prototype.hasOwnProperty.call(STOP_REASON_UK, d.reason) ? STOP_REASON_UK[d.reason] : 'Невідома причина';
  const parts = [reason + ' (' + d.reason + ')'];
  if (Number.isFinite(d.age_ms)) parts.push('кадр ' + d.age_ms + ' мс');
  if (d.fresh === false) parts.push('кадр неактуальний');
  if (d.pending_action) parts.push('очікувалось ' + d.pending_action);
  if (d.rejection_code) parts.push('відмова ' + d.rejection_code);
  if (d.cycle) parts.push('цикли ' + d.cycle.completed + '/' + d.cycle.repeats);
  return parts.join(' · ');
}

function renderStopDiagnostic() {
  const current = state.stop && state.stop_diagnostic;
  const last = state.last_stop_diagnostic;
  const active = el('h-stop-diagnostic'), history = el('h-last-stop');
  active.classList.toggle('hidden', !current);
  active.textContent = current ? (online ? 'Причина STOP: ' : 'Збережена причина (без зв’язку): ') + stopDiagnosticText(current) : '';
  const showLast = !!last && (!current || current.ts_ms !== last.ts_ms || current.reason !== last.reason);
  history.classList.toggle('hidden', !showLast);
  history.textContent = showLast ? 'Останній інцидент: ' + stopDiagnosticText(last) : '';
}

function renderHome() {
  renderStopDiagnostic();
  renderCycle();
  const t = state.telemetry || {};
  const batt = powerSource('battery');
  const vescC = powerSource('vesc_c');
  const vescD = powerSource('vesc_d');
  const plan = state.plan;
  const mode = UgvAdapter.getMode();
  el('h-link').textContent = online ? 'Є ЗВ’ЯЗОК' : 'НЕМАЄ ЗВ’ЯЗКУ';
  el('h-link').className = 'metric ' + (online ? '' : 'stale');
  el('h-transport').textContent = 'API · ' + (state.transport || 'НЕВІДОМО') + (state.pending ? ' · pending ' + state.pending.action : '');
  el('h-mode').textContent = state.service ? 'SERVICE' : (PHASE_UK[state.phase] || state.phase || 'НЕВІДОМО');
  el('h-phase').textContent = 'Фаза: ' + (state.phase || 'НЕВІДОМО') + (state.stop ? ' · STOP активний' : '') + (state.ack ? ' · ACK ' + (state.ack.ok ? 'OK' : 'ВІДМОВА') : '');
  el('h-speed').textContent = state.fresh ? fmt(t.speed_mps, 2, 'м/с') : (state.age_ms == null ? 'НЕВІДОМО' : 'ЗАСТАРІЛО');
  el('h-speed').className = 'metric ' + (state.fresh ? '' : 'stale');
  if (batt.status === 'UNKNOWN' && (!batt.view || batt.view.soc_pct == null)) {
    el('h-batt').textContent = 'Невідомо';
  } else if (batt.status === 'STALE') {
    el('h-batt').textContent = 'Дані застаріли';
  } else {
    el('h-batt').textContent = powerMeasure(batt, 'soc_pct', 0, '%');
  }
  el('h-batt').className = 'metric ' + powerStatusCls(batt.status);
  el('h-batt-sub').textContent = powerMeasure(batt, 'voltage_v', 2, 'В') + ' · ' + powerMeasure(batt, 'current_a', 1, 'А');
  el('h-batt-status').textContent = 'Статус: ' + powerStatusText(batt.status);
  el('h-batt-card').classList.toggle('fault-card', batt.status === 'FAULT');
  applyPowerCard('h-vesc-c-card', 'h-vesc-c', vescC);
  applyPowerCard('h-vesc-d-card', 'h-vesc-d', vescD);
  applyFaultBanner('power-fault', powerFaultText([batt, vescC, vescD]));
  el('h-pos').textContent = state.fresh ? fmt(t.position_m, 2, 'м') : (state.age_ms == null ? 'НЕВІДОМО' : 'ЗАСТАРІЛО');
  el('h-pos').className = 'metric ' + (state.fresh ? '' : 'stale');
  el('h-mission').textContent = plan && plan.mission ? plan.mission.name : 'Немає';
  el('h-mission-sub').textContent = plan && plan.mission ? plan.mission.type : 'Місію не обрано';
  el('h-target').textContent = plan ? fmt(plan.target_m, 2, 'м') : '—';
  el('h-dir').textContent = plan ? ('Напрямок: ' + ({FORWARD: 'вперед', BACKWARD: 'назад', HERE: 'на місці'}[plan.direction] || 'НЕВІДОМО')) : '—';
  const remain = plan && plan.distance_m;
  el('h-dist').textContent = 'НЕВІДОМО / ' + (remain == null ? 'НЕВІДОМО' : fmt(remain, 2, 'м'));
  el('h-brake').textContent = state.confirmed_brake || 'НЕВІДОМО';
  el('h-pwm').textContent = state.pwm_us === 'MISMATCH' ? 'PWM: РОЗБІЖНІСТЬ КАНАЛІВ' : ('PWM: ' + (state.pwm_us == null ? 'НЕВІДОМО' : state.pwm_us + ' мкс'));
  const armed = state.armed;
  el('h-armed').textContent = armed === true ? 'ARMED' : armed === false ? 'DISARMED' : 'НЕВІДОМО';
  const btn = el('arm-toggle');
  btn.textContent = armed === true ? 'DISARM' : 'ARM';
  btn.className = 'btn arm-btn ' + (armed === true ? 'btn-danger' : 'btn-ok');
  const pending = !!state.pending;
  btn.disabled = !!state.service || !!state.engineering_active || !online || pending || (armed !== true && !state.fresh);
  el('btn-start').disabled = state.phase !== 'READY' || !online || pending || !state.fresh;
  el('btn-pause').disabled = state.phase !== 'RUNNING' || !online || pending;
  el('btn-resume').disabled = state.phase !== 'PAUSED' || !online || pending || !state.fresh;
  el('btn-cancel').disabled = !['READY', 'RUNNING', 'PAUSED', 'STOPPING'].includes(state.phase) || !online || pending;
}

function renderService() {
  el('s-state').textContent = state.service ? 'ON' : 'OFF';
  el('s-toggle').textContent = state.service ? 'Вимкнути SERVICE' : 'Увімкнути SERVICE';
  el('s-brake').textContent = state.confirmed_brake || 'НЕВІДОМО';
  el('s-brake-sub').textContent = 'Підтверджений стан Owner. Запит: ' + (state.brake || 'НЕВІДОМО');
  if (state.pwm_us === 'MISMATCH') {
    el('s-pwm').textContent = 'РОЗБІЖНІСТЬ';
    el('s-pwm').className = 'metric stale';
    el('s-pwm-sub').textContent = 'Канали гальм розходяться. Спільний PWM недійсний.';
  } else {
    el('s-pwm').textContent = state.pwm_us == null ? 'НЕВІДОМО' : (state.pwm_us + ' мкс');
    el('s-pwm').className = 'metric';
    el('s-pwm-sub').textContent = 'Одне спільне PWM обох каналів.';
  }
  const log = state.log || {};
  el('s-log').textContent = log.enabled === false ? 'ВИМКНЕНО' : 'АКТИВНЕ';
  el('s-log-sub').textContent = `втрачено ${log.lost ?? 0} · черга ${log.queued ?? 0}`;
  el('s-traction').textContent = state.traction_allowed === true ? 'ДОЗВОЛЕНА' : state.traction_allowed === false ? 'ЗАБОРОНЕНА' : 'НЕВІДОМО';
  el('s-traction-sub').textContent = state.traction_allowed === true
    ? 'Моторна тяга зараз дозволена. Інженерне PWM оператору недоступне.'
    : 'Моторна тяга з цього екрана недоступна. Інженерне PWM оператору недоступне.';
  el('s-toggle').disabled = !online || !!state.pending;
  el('s-apply').disabled = !state.service || !!state.pending;
  el('s-release').disabled = !state.service || !!state.pending;
}

function metricGrid(pairs) {
  return '<div class="grid">' + pairs.map(([k, v, cls]) =>
    `<article class="card"><h3>${k}</h3><div class="metric ${cls || ''}">${v}</div></article>`
  ).join('') + '</div>';
}
function renderTelemetry() {
  const payload = state || telemetrySnap || {};
  const t = payload.telemetry || {};
  const d = t.data || {};
  const batt = powerSource('battery');
  const vescC = powerSource('vesc_c');
  const vescD = powerSource('vesc_d');
  applyFaultBanner('tel-power-fault', powerFaultText([batt, vescC, vescD]));
  el('tel-overview').innerHTML = metricGrid([
    ['Зв’язок кадру', state.fresh ? 'СВІЖИЙ' : 'ЗАСТАРІЛИЙ', state.fresh ? '' : 'stale'],
    ['Вік, мс', fmt(state.age_ms, 0), ''],
    ['Режим Pixhawk', val(d.pixhawk, 'mode'), freshness(d.pixhawk).cls],
    ['Позиція', fmt(t.position_m, 2, 'м'), ''],
    ['Швидкість', fmt(t.speed_mps, 2, 'м/с'), ''],
    ['ARM', t.armed === true ? 'ARMED' : t.armed === false ? 'DISARMED' : 'НЕВІДОМО', ''],
    ['АКБ', powerStatusText(batt.status), powerStatusCls(batt.status)],
    ['VESC C', powerStatusText(vescC.status), powerStatusCls(vescC.status)],
    ['VESC D', powerStatusText(vescD.status), powerStatusCls(vescD.status)]
  ]);
  el('tel-battery').innerHTML = metricGrid([
    ['Статус АКБ', powerStatusText(batt.status), powerStatusCls(batt.status)],
    ['Напруга', powerMeasure(batt, 'voltage_v', 2, 'В'), powerStatusCls(batt.status)],
    ['Струм', powerMeasure(batt, 'current_a', 2, 'А'), powerStatusCls(batt.status)],
    ['Потужність', powerMeasure(batt, 'power_w', 1, 'Вт'), powerStatusCls(batt.status)],
    ['Заряд', powerMeasure(batt, 'soc_pct', 0, '%'), powerStatusCls(batt.status)],
    ['Температура', powerMeasure(batt, 'temp_c', 1, '°C'), powerStatusCls(batt.status)],
    ['Джерело', 'лише battery', '']
  ]);
  el('tel-vesc').innerHTML = '<div class="grid">' +
    vescCard('C · лівий · ID 2', vescC) + vescCard('D · правий · ID 1', vescD) + '</div>';
  const cam = d.camera, nav = d.externalnav;
  const markers = (cam && cam.markers) || (state.profile && state.profile.markers.map(m => m.id)) || [];
  el('camera-markers').innerHTML = markers.map(id => `<span class="mk">маркер ${id}</span>`).join('');
  el('camera-placeholder').textContent = cam && cam.stream ? 'Стрім камери' : 'Плейсхолдер камери · стрім недоступний у цьому DEMO';
  el('nav-metrics').innerHTML = metricGrid([
    ['Позиція', val(nav, 'position_m', 2, 'м'), freshness(nav).cls],
    ['Курс', val(nav, 'yaw_deg', 1, '°'), freshness(nav).cls],
    ['Локалізація', nav && nav.localized ? 'ТАК' : 'НЕВІДОМО', freshness(nav).cls],
    ['Маркери камери', markers.length ? markers.join(', ') : 'НЕВІДОМО', freshness(cam).cls]
  ]);
  drawCorridor(el('nav-corridor'), state.profile, t.position_m, state.plan && state.plan.target_m);
  el('tel-system').innerHTML = metricGrid([
    ['Pi', val(d.pi, 'temp_c', 1, '°C'), freshness(d.pi).cls],
    ['CAN', freshness(d.can).text, freshness(d.can).cls],
    ['MAVLink', freshness(d.mavlink).cls ? freshness(d.mavlink).text : yn(d.mavlink && d.mavlink.command_ack), freshness(d.mavlink).cls],
    ['ELRS', d.elrs ? (d.elrs.failsafe ? 'FAILSAFE' : 'OK') : 'НЕВІДОМО', freshness(d.elrs).cls],
    ['Wi-Fi RSSI', val(d.wifi, 'rssi', 0, 'дБм'), freshness(d.wifi).cls],
    ['Транспорт', state.transport || 'НЕВІДОМО', '']
  ]);
  el('tel-safety').innerHTML = metricGrid([
    ['E-STOP', t.estop ? 'АКТИВНИЙ' : t.estop === false ? 'НІ' : 'НЕВІДОМО', t.estop ? 'stale' : ''],
    ['Inhibit', t.inhibit ? 'ТАК' : t.inhibit === false ? 'НІ' : 'НЕВІДОМО', ''],
    ['Watchdog', t.watchdog_ok ? 'OK' : 'НЕВІДОМО', ''],
    ['STOP HMI', state.stop ? 'АКТИВНИЙ' : 'НІ', state.stop ? 'stale' : ''],
    ['Гальма', state.confirmed_brake || 'НЕВІДОМО', ''],
    ['Безпека кадру', t.safe ? 'SAFE' : t.safe === false ? 'UNSAFE' : 'НЕВІДОМО', '']
  ]);
}
function vescCard(title, src) {
  const item = src && src.view;
  const faultCls = src && src.status === 'FAULT' ? ' fault-card' : '';
  return `<article class="card${faultCls}"><h3>${title}</h3>
    <div class="metric ${powerStatusCls(src.status)}" data-status="${src.status}">${powerStatusText(src.status)}</div>
    <div class="sub">RPM: ${powerMeasure(src, 'rpm', 1)}</div>
    <div class="sub">Duty: ${powerMeasure(src, 'duty', 3)}</div>
    <div class="sub">Напруга: ${powerMeasure(src, 'voltage_v', 2, 'В')}</div>
    <div class="sub">Струм мотора: ${powerMeasure(src, 'motor_a', 2, 'А')}</div>
    <div class="sub">Струм батареї: ${powerMeasure(src, 'battery_a', 2, 'А')}</div>
    <div class="sub">Температура: ${powerMeasure(src, 'temp_c', 1, '°C')}</div>
    <div class="sub">Fault: ${powerMeasure(src, 'fault')}</div>
    <div class="sub">Вік: ${item && item.age_ms != null ? item.age_ms + ' мс' : 'Невідомо'}</div>
    <div class="sub">Джерело: лише ${src.name}</div>
  </article>`;
}

function renderSettings() {
  const d = state.defaults || {};
  const editingMotion = document.activeElement && document.activeElement.closest('#set-motion');
  if (!editingMotion) {
    el('set-fwd').value = d.forward_mps;
    el('set-rev').value = d.reverse_mps;
    el('set-acc').value = d.accel_mps2;
    el('set-dec').value = d.decel_mps2;
    el('set-tol').value = d.tolerance_m;
  }
  const p = state.profile || {};
  el('set-nav-info').innerHTML = `<p>Карта: <b>${p.map_id || 'НЕВІДОМО'}</b></p>
    <p>Коридор: ${fmt(p.min_m, 1, 'м')} … ${fmt(p.max_m, 1, 'м')}, HOME = 0, крок маркерів 2.5 м.</p>
    <p>Маркери: ${(p.markers || []).map(m => m.id + '@' + m.m + 'м').join(', ')}</p>`;
  el('set-sys-info').innerHTML = `<p>Режим адаптера: <b>${UgvAdapter.getMode()}</b></p>
    <p>Транспорт стану: <b>${state.transport || 'НЕВІДОМО'}</b></p>
    <p>Роль клієнта: <b>operator</b></p>
    <p>${UgvAdapter.getError() || 'Дані читаються з локального Backend /api/beta1.'}</p>
    <p>Кадр Owner: <b>${state.fresh ? 'СВІЖИЙ' : (state.age_ms == null ? 'НЕМАЄ КАДРІВ' : 'ЗАСТАРІЛИЙ')}</b></p>`;
}

function renderLibrary() {
  const q = el('lib-q').value.trim().toLocaleLowerCase('uk');
  const rows = missions.filter(m => (!favOnly || m.favorite) && m.name.toLocaleLowerCase('uk').includes(q));
  el('lib-list').innerHTML = rows.map(m => `
    <div class="mission-item ${editingId === m.id ? 'selected' : ''}">
      <div>
        <b>${m.favorite ? '★ ' : ''}${m.name}</b>
        <div class="sub">${m.type}${m.marker_id != null ? ' · маркер ' + m.marker_id : ''}${m.m != null ? ' · ' + m.m + ' м' : ''}</div>
      </div>
      <div class="row">
        <button class="btn" data-act="select" data-id="${m.id}" type="button">Обрати</button>
        <button class="btn" data-act="edit" data-id="${m.id}" type="button">Редагувати</button>
        <button class="btn" data-act="copy" data-id="${m.id}" type="button">Копія</button>
        <button class="btn" data-act="rename" data-id="${m.id}" type="button">Назва</button>
        <button class="btn" data-act="fav" data-id="${m.id}" type="button">${m.favorite ? 'Зняти ★' : '★'}</button>
        <button class="btn btn-danger" data-act="del" data-id="${m.id}" type="button">Видалити</button>
      </div>
    </div>`).join('') || '<p class="sub">Немає місій за фільтром.</p>';
}

function renderPlanPreview() {
  try {
    const preview = UgvAdapter.previewPlan(draftFromForm());
    const dir = {FORWARD: 'вперед', BACKWARD: 'назад', HERE: 'на місці'}[preview.direction] || 'НЕВІДОМО';
    const dist = preview.distance_m == null ? 'НЕВІДОМО' : fmt(preview.distance_m, 2, 'м');
    el('m-plan').textContent = `Ціль ${fmt(preview.target_m, 2, 'м')} · ${dir} · ${dist}`;
    drawCorridor(el('corridor'), state && state.profile, state && state.telemetry && state.telemetry.position_m, preview.target_m);
  } catch (_) {
    el('m-plan').textContent = 'Перевірте параметри чернетки.';
  }
}

function renderChrome() {
  const mode = UgvAdapter.getMode();
  const transport = (state && state.transport) || 'НЕВІДОМО';
  el('demo-banner').textContent = transport === 'DEMO' ? 'DEMO · Backend' : ('API · ' + transport);
  el('link-status').textContent = 'Підключення: ' + (online ? 'є' : 'немає') + ' · ' + mode;
}

async function refresh() {
  try {
    state = await UgvAdapter.state();
    // State already contains power and telemetry from the same Owner frame.
    // Avoid a second asynchronous read that can mix different timestamps.
    telemetrySnap = state;
    online = true;
    missions = await UgvAdapter.missions('');
    fillMarkers();
    const sig = JSON.stringify(missions);
    renderChrome();
    renderHome();
    renderService();
    renderTelemetry();
    renderSettings();
    if (sig !== missionsSig) { missionsSig = sig; renderLibrary(); }
    renderPlanPreview();
    if (window.UgvEngineering) UgvEngineering.onOperatorState(state, online);
  } catch (err) {
    online = false;
    if (state) {
      // A rejected refresh must not leave cached power values looking current.
      state = {...state, fresh: false};
      telemetrySnap = state;
      renderHome();
      renderTelemetry();
    }
    renderChrome();
    notice(errText(err) + ' Дані можуть бути застарілими.');
    if (window.UgvEngineering) UgvEngineering.onOperatorState(state, online);
  }
}

async function send(action) {
  try {
    await UgvAdapter.command(action);
    notice('Команду ' + action + ' надіслано. Відображається підтверджений стан.');
    await refresh();
  } catch (err) {
    notice('Відмова: ' + errText(err));
    await refresh();
  }
}

async function refreshLogs() {
  const tab = ui.logTab || 'operator';
  const from = el('log-from').value ? Date.parse(el('log-from').value) : 0;
  const to = el('log-to').value ? Date.parse(el('log-to').value) : Date.now();
  try {
    const rows = await UgvAdapter.logs(tab, {
      from_ms: from, to_ms: to, category: el('log-cat').value, event: el('log-event').value.trim()
    });
    const list = Array.isArray(rows) ? rows : [];
    el('log-list').innerHTML = list.slice().reverse().slice(0, 200).map(r =>
      `<div class="log-line"><b>${new Date(r.ts_ms).toLocaleString('uk-UA')}</b> · ${r.actor} · ${r.category}<div class="sub">${detailsText(r.details)}</div></div>`
    ).join('') || '<p class="sub">Записів немає.</p>';
  } catch (err) {
    el('log-list').innerHTML = '<p class="stale">' + errText(err) + '</p>';
  }
}

async function exportLogs(format) {
  const tab = format === 'zip' ? 'engineering' : (ui.logTab || 'operator');
  const from = el('log-from').value ? Date.parse(el('log-from').value) : 0;
  const to = el('log-to').value ? Date.parse(el('log-to').value) : Date.now();
  try {
    const data = await UgvAdapter.logs(tab, {
      from_ms: from, to_ms: to, category: el('log-cat').value, event: el('log-event').value.trim(), format
    });
    if (data instanceof Blob) download('ugv-hmi-diag.zip', data);
    else download('ugv-hmi-log.' + (format === 'jsonl' ? 'jsonl' : 'csv'), new Blob([data], {type: 'text/plain;charset=utf-8'}));
  } catch (err) {
    notice('Експорт відхилено: ' + errText(err) + (format === 'zip' ? ' ZIP доступний лише ролі engineer.' : ''));
  }
}

function bind() {
  document.querySelectorAll('.nav-btn').forEach(b => b.onclick = () => showSection(b.dataset.section));
  document.querySelectorAll('[data-tel]').forEach(b => b.onclick = () => showTel(b.dataset.tel));
  document.querySelectorAll('[data-set]').forEach(b => b.onclick = () => showSet(b.dataset.set));
  document.querySelectorAll('[data-log]').forEach(b => b.onclick = () => showLog(b.dataset.log));
  el('theme-toggle').onclick = () => applyTheme(document.documentElement.dataset.theme === 'light' ? 'dark' : 'light');
  el('ui-dark').onclick = () => applyTheme('dark');
  el('ui-light').onclick = () => applyTheme('light');
  const stop = () => send('STOP');
  el('stop-top').onclick = stop;
  el('stop-bottom').onclick = stop;
  el('arm-toggle').onclick = () => {
    const armed = state && state.armed === true;
    ask(armed ? 'Підтвердити DISARM?' : 'Підтвердити ARM?',
      'Кнопка зміниться лише після підтвердженого стану.',
      () => send(armed ? 'DISARM' : 'ARM'));
  };
  el('btn-start').onclick = () => {
    const cycle = state && state.transport === 'DEMO' && state.cycle_supported && state.cycle;
    const text = cycle && cycle.status === 'READY'
      ? 'DEMO: HOME → ' + fmt(cycle.target_m, 2, 'м') + ' → HOME, повторень: ' + cycle.repeats + '. Один START запускає всю серію.'
      : 'Місія стартує лише в DEMO або через наявний API.';
    ask('Підтвердити START?', text, () => send('START'));
  };
  el('btn-pause').onclick = () => send('PAUSE');
  el('btn-resume').onclick = () => send('RESUME');
  el('btn-cancel').onclick = () => send('CANCEL');
  el('s-toggle').onclick = () => send(state.service ? 'SERVICE_OFF' : 'SERVICE_ON');
  el('s-apply').onclick = () => send('APPLY');
  el('s-release').onclick = () => ask('Підтвердити RELEASE?', 'Гальма відпускаються лише в SERVICE і лише в DEMO/API.', () => send('RELEASE'));
  ['m-name','m-type','m-marker','m-distance','m-fwd','m-rev','m-acc','m-dec','m-tol','m-fav'].forEach(id => {
    el(id).addEventListener('input', () => { saveDraft(); syncTypeFields(); renderPlanPreview(); });
    el(id).addEventListener('change', () => { saveDraft(); syncTypeFields(); renderPlanPreview(); });
  });
  el('m-plan-btn').onclick = async () => {
    try {
      const body = draftFromForm();
      if (editingId) body.id = editingId;
      await UgvAdapter.plan(body);
      notice('Місію обрано. Автозапуск вимкнено — натисніть START на Головній.');
      await refresh();
    } catch (err) { notice('Неможливо обрати місію: ' + errText(err)); }
  };
  el('m-cycle-plan').onclick = async () => {
    try {
      if (!online || !state || state.transport !== 'DEMO' || state.cycle_supported !== true) return;
      const repeats = Number(el('m-cycle-repeats').value);
      const target = Number(el('m-cycle-target').value);
      if (!Number.isInteger(repeats) || repeats < 1 || repeats > 20 || !Number.isFinite(target) || target <= 0) {
        notice('Вкажіть коректну кінцеву точку та 1–20 повторень.'); return;
      }
      await UgvAdapter.cyclePlan({map_id: state.profile.map_id, target_m: target, repeats});
      notice('Циклічну DEMO-місію обрано. Окремо підтвердьте START на Головній.');
      await refresh();
    } catch (err) { notice('Циклічну місію відхилено: ' + errText(err)); }
  };
  el('m-save').onclick = async () => {
    try {
      const saved = await UgvAdapter.missionSave(draftFromForm(), editingId);
      editingId = saved.id;
      saveDraft();
      notice('Місію збережено.');
      await refresh();
    } catch (err) { notice('Збереження відхилено: ' + errText(err)); }
  };
  el('m-new').onclick = () => {
    editingId = null;
    fillDraft({name: '', type: 'GO_TO_DISTANCE', m: 2.5, params: state && state.defaults, favorite: false});
    saveDraft();
  };
  el('lib-q').oninput = renderLibrary;
  el('lib-fav-only').onclick = () => { favOnly = !favOnly; renderLibrary(); };
  el('lib-list').onclick = async (ev) => {
    const btn = ev.target.closest('button[data-act]');
    if (!btn) return;
    const item = missions.find(m => m.id === btn.dataset.id);
    if (!item) return;
    try {
      if (btn.dataset.act === 'select') {
        await UgvAdapter.plan(item);
        notice('Місію обрано без автозапуску.');
      } else if (btn.dataset.act === 'edit') {
        editingId = item.id; fillDraft(item); saveDraft(); showSection('missions');
      } else if (btn.dataset.act === 'copy') {
        await UgvAdapter.missionCopy(item.id);
      } else if (btn.dataset.act === 'rename') {
        const name = prompt('Нова назва', item.name);
        if (name) await UgvAdapter.missionSave({name}, item.id);
      } else if (btn.dataset.act === 'fav') {
        await UgvAdapter.missionSave({favorite: !item.favorite}, item.id);
      } else if (btn.dataset.act === 'del') {
        if (confirm('Видалити місію «' + item.name + '»?')) await UgvAdapter.missionDelete(item.id);
      }
      await refresh();
    } catch (err) { notice(errText(err)); }
  };
  el('lib-export').onclick = async () => {
    download('ugv-missions.json', new Blob([JSON.stringify(missions, null, 2)], {type: 'application/json'}));
  };
  el('lib-import').onclick = () => el('lib-file').click();
  el('lib-file').onchange = async () => {
    const file = el('lib-file').files[0];
    if (!file) return;
    const parsed = JSON.parse(await file.text());
    const list = Array.isArray(parsed) ? parsed : [parsed];
    for (const item of list) await UgvAdapter.missionImport(item);
    notice('Імпорт завершено.');
    await refresh();
  };
  el('set-save-motion').onclick = async () => {
    try {
      await UgvAdapter.defaultsPut({
        forward_mps: Number(el('set-fwd').value), reverse_mps: Number(el('set-rev').value),
        accel_mps2: Number(el('set-acc').value), decel_mps2: Number(el('set-dec').value),
        tolerance_m: Number(el('set-tol').value)
      });
      notice('Параметри руху збережено.');
      await refresh();
    } catch (err) { notice('Межі параметрів порушено.'); }
  };
  el('api-token').value = UgvAdapter.token();
  el('api-reconnect').onclick = async () => {
    UgvAdapter.setToken(el('api-token').value.trim());
    await UgvAdapter.probe();
    notice('Режим: ' + UgvAdapter.getMode());
    await refresh();
  };
  el('log-refresh').onclick = refreshLogs;
  el('log-csv').onclick = () => exportLogs('csv');
  el('log-jsonl').onclick = () => exportLogs('jsonl');
  el('log-zip').onclick = () => exportLogs('zip');
  el('confirm-no').onclick = () => el('confirm').close();
  el('confirm-yes').onclick = () => { el('confirm').close(); if (confirmAction) confirmAction(); confirmAction = null; };
  window.addEventListener('orientationchange', () => saveUi({section: ui.section, telTab: ui.telTab, setTab: ui.setTab, theme: ui.theme}));
}

function fillMarkers() {
  const profile = state && state.profile;
  if (!profile || !profile.markers) return;
  const current = el('m-marker').value;
  el('m-marker').innerHTML = profile.markers.map(m => `<option value="${m.id}">ID ${m.id} · ${m.m} м від HOME</option>`).join('');
  if (current) el('m-marker').value = current;
}

async function boot() {
  applyTheme(ui.theme || 'dark');
  applyRole();
  fillDraft(ui.draft || {name: '', type: 'GO_TO_DISTANCE', m: 2.5, favorite: false});
  bind();
  showSection(ui.section || 'home');
  showTel(ui.telTab || 'overview');
  showSet(ui.setTab || 'motion');
  showLog(ui.logTab || 'operator');
  if (window.UgvEngineering) await UgvEngineering.boot();
  await UgvAdapter.probe();
  await refresh();
  setInterval(refresh, 400);
}

boot();
