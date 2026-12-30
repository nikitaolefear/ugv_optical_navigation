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
  UNAVAILABLE: 'Недоступно',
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
  const status = !online && reported !== 'UNKNOWN' && reported !== 'UNAVAILABLE' ? 'STALE' : reported;
  const measurements = Object.assign({}, item || {}, view || {});
  return {name, status, view: measurements, power: view, data: item};
}
function powerStatusText(status) {
  if (physicalLive()) return SOURCE_STATUS_UK[status] || 'UNKNOWN · Невідомо';
  return POWER_STATUS_UK[status] || 'Невідомо';
}
function powerStatusCls(status) {
  if (status === 'FAULT') return 'fault';
  if (status === 'STALE') return 'stale';
  if (status === 'UNAVAILABLE') return 'unavailable';
  if (status === 'UNKNOWN' || !status) return 'unknown';
  if (status === 'ACTIVE') return 'active';
  if (status === 'OK' || status === 'IDLE') return 'ok';
  return 'unknown';
}
function powerMeasure(src, key, digits, unit) {
  if (!src) return physicalLive() ? 'UNKNOWN · Невідомо' : 'Невідомо';
  if (src.status === 'STALE') return physicalLive() ? 'STALE · Дані застаріли' : 'Дані застаріли';
  if (src.status === 'UNAVAILABLE') return physicalLive() ? 'UNAVAILABLE · Недоступно' : 'Недоступно';
  if (src.status === 'UNKNOWN') return physicalLive() ? 'UNKNOWN · Невідомо' : 'Невідомо';
  const item = src.view;
  if (!item || item[key] === null || item[key] === undefined || item[key] === '') {
    if (physicalLive()) return 'UNKNOWN · Невідомо';
    return src.status === 'UNKNOWN' ? 'Невідомо' : 'НЕВІДОМО';
  }
  if (typeof item[key] === 'number' && digits != null) return item[key].toFixed(digits) + (unit ? ' ' + unit : '');
  return String(item[key]);
}
function unknownLabel() {
  return physicalLive() ? 'Невідомо' : 'НЕВІДОМО';
}
function finiteNumber(value) {
  return typeof value === 'number' && Number.isFinite(value);
}
function remainingCapacityText(item, stale) {
  if (stale) return physicalLive() ? 'STALE · Дані застаріли' : 'Дані застаріли';
  if (!item) return unknownLabel();
  if (finiteNumber(item.remaining_ah)) return item.remaining_ah.toFixed(2) + ' А·год';
  if (finiteNumber(item.remaining_capacity_ah)) return item.remaining_capacity_ah.toFixed(2) + ' А·год';
  if (finiteNumber(item.capacity_remaining_ah)) return item.capacity_remaining_ah.toFixed(2) + ' А·год';
  if (finiteNumber(item.remaining_mah)) return (item.remaining_mah / 1000).toFixed(2) + ' А·год';
  if (finiteNumber(item.remaining_wh)) return item.remaining_wh.toFixed(1) + ' Вт·год';
  return unknownLabel();
}
function telemetryData() {
  const payload = state || telemetrySnap || {};
  const t = payload.telemetry || {};
  return t.data || payload.data || {};
}
function bmsSource() {
  const item = telemetryData().bms && typeof telemetryData().bms === 'object' ? telemetryData().bms : null;
  const frameFresh = !!(state && state.fresh && online);
  let status = 'UNKNOWN';
  if (item) {
    const transportOk = item.transport === 'CAN' || item.transport === 'BLUETOOTH';
    const agedOut = typeof item.age_ms === 'number' && item.age_ms > 500;
    if (item.status === 'STALE' || agedOut || (!frameFresh && item.status === 'FRESH')) status = 'STALE';
    else if (frameFresh && item.status === 'FRESH' && item.physical === true && transportOk) status = 'FRESH';
    else status = 'UNKNOWN';
  }
  return {item, status};
}
function bmsStatusText(status) {
  if (status === 'FRESH') return physicalLive() ? 'FRESH · Свіже' : 'СВІЖЕ';
  if (status === 'STALE') return physicalLive() ? 'STALE · Дані застаріли' : 'Дані застаріли';
  return unknownLabel();
}
function bmsStatusCls(status) {
  if (status === 'STALE') return 'stale';
  if (status === 'FRESH') return 'ok';
  return 'unknown';
}
function bmsMeasure(src, key, digits, unit) {
  if (!src || src.status === 'UNKNOWN') return unknownLabel();
  if (src.status === 'STALE') return physicalLive() ? 'STALE · Дані застаріли' : 'Дані застаріли';
  const item = src.item;
  if (!item || !finiteNumber(item[key])) return unknownLabel();
  return digits == null ? String(item[key]) : item[key].toFixed(digits) + (unit ? ' ' + unit : '');
}
function bmsTransportText(src) {
  if (src && src.status === 'STALE') return physicalLive() ? 'STALE · Дані застаріли' : 'Дані застаріли';
  const transport = src && src.item && src.item.transport;
  if (transport === 'CAN' || transport === 'BLUETOOTH') return transport;
  return unknownLabel() + ' · передбачено CAN / Bluetooth';
}
function escChannels(esc) {
  return esc && Array.isArray(esc.channels) ? esc.channels : [];
}
function escChannelById(esc, id) {
  return escChannels(esc).find(ch => ch && ch.id === id) || null;
}
function escDisplayIds(esc) {
  const ids = [2, 3];
  escChannels(esc).forEach(ch => {
    if (ch && Number.isInteger(ch.id) && ch.id > 0 && !ids.includes(ch.id)) ids.push(ch.id);
  });
  return ids;
}
function escEntryState(esc, ch) {
  const frameFresh = !!(state && state.fresh && online);
  const enclosingFresh = !!(esc && frameFresh && esc.fresh !== false &&
    !(typeof esc.age_ms === 'number' && esc.age_ms > 500));
  const enclosingStale = !frameFresh || !!(esc && (esc.fresh === false ||
    (typeof esc.age_ms === 'number' && esc.age_ms > 500)));
  const channelStale = !!(ch && (ch.fresh === false ||
    (typeof ch.age_ms === 'number' && ch.age_ms > 500)));
  const entryFresh = !!(enclosingFresh && ch && ch.fresh === true &&
    !(typeof ch.age_ms === 'number' && ch.age_ms > 500));
  return {frameFresh, enclosingFresh, stale: !entryFresh && (enclosingStale || channelStale), entryFresh};
}
function escVoltageUnit(ch) {
  const unit = ch && ch.unit ? String(ch.unit) : 'В';
  return unit === 'V' ? 'В' : unit;
}
function escFieldText(esc, ch, key, digits, unit) {
  const view = escEntryState(esc, ch);
  if (view.stale) return physicalLive() ? 'STALE · Дані застаріли' : 'ЗАСТАРІЛО';
  if (!view.entryFresh || !ch || !finiteNumber(ch[key])) return unknownLabel();
  return ch[key].toFixed(digits) + (unit ? ' ' + unit : '');
}
function escFreshnessText(esc, ch) {
  const view = escEntryState(esc, ch);
  if (view.entryFresh) return 'СВІЖЕ';
  if (view.stale) return 'ЗАСТАРІЛО';
  return unknownLabel();
}
function applyEscHomeCard(id) {
  const metric = el('h-esc-' + id);
  const sub = el('h-esc-' + id + '-sub');
  if (!metric) return;
  const esc = telemetryData().esc;
  const ch = escChannelById(esc, id);
  const view = escEntryState(esc, ch);
  const voltage = view.entryFresh && ch && finiteNumber(ch.voltage_v)
    ? (ch.voltage_v.toFixed(2) + ' ' + escVoltageUnit(ch))
    : (view.stale ? (physicalLive() ? 'STALE · Дані застаріли' : 'ЗАСТАРІЛО') : unknownLabel());
  metric.textContent = voltage;
  metric.className = 'metric ' + (view.entryFresh ? '' : (view.stale ? 'stale' : 'unknown'));
  if (sub) {
    sub.textContent = 'Температура: ' + escFieldText(esc, ch, 'temperature_c', 1, '°C') +
      ' · Джерело: ' + (ch && ch.source ? String(ch.source) : unknownLabel()) +
      ' · ' + escFreshnessText(esc, ch);
  }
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
function adapterApi() {
  if (typeof UgvAdapter !== 'undefined') return UgvAdapter;
  return window.UgvAdapter || null;
}
function profileApi() {
  if (typeof UgvHmiProfile !== 'undefined') return UgvHmiProfile;
  return window.UgvHmiProfile || null;
}
function liveReadonly() {
  if (liveControl()) return false;
  if (state && (state.transport === 'LIVE_READONLY' || state.hmi_profile === 'LIVE_READONLY' ||
      (state.deployment && state.deployment.readonly === true))) return true;
  const adapter = adapterApi();
  if (adapter && typeof adapter.isLiveReadonly === 'function' && adapter.isLiveReadonly()) return true;
  const profile = profileApi();
  return !!(profile && profile.isLiveReadonly && profile.isLiveReadonly());
}
function liveControl() {
  if (state?.transport === 'LIVE_CONTROL') return true;
  const adapter = adapterApi();
  if (adapter && typeof adapter.isLiveControl === 'function' && adapter.isLiveControl()) return true;
  const profile = profileApi();
  return !!(profile && profile.isLiveControl && profile.isLiveControl());
}
function physicalLive() {
  return liveReadonly() || liveControl();
}
function handshakeView() {
  const adapter = adapterApi();
  if (adapter && typeof adapter.liveControlHandshake === 'function') return adapter.liveControlHandshake();
  return {
    ready: false, motionReady: false, protectiveAvailable: false, independentStopRequired: true,
    reasons: [{uk: 'Handshake Backend і Owner не підтверджено.'}], ack: confirmedBackendAck(state && state.ack)
  };
}
function liveControlBlocked() {
  return liveControl() && handshakeView().motionReady !== true;
}
function operatorLibraryAllowed() {
  return liveControl() && hmiProfile().confirmedRole === 'operator' &&
    !(UgvAdapter.useLocalFixtures && UgvAdapter.useLocalFixtures());
}
function commandPermitted(action) {
  if (liveReadonly()) return false;
  if (!liveControl()) return true;
  if (String(action || '').toUpperCase() === 'PLAN' && operatorLibraryAllowed()) return true;
  if (!online) return false;
  const adapter = adapterApi();
  if (adapter && typeof adapter.liveControlCommandAllowed === 'function') {
    return adapter.liveControlCommandAllowed(action) === true;
  }
  return false;
}
function protectiveAvailable() {
  if (!liveControl()) return false;
  const adapter = adapterApi();
  if (adapter && typeof adapter.protectiveChannelAvailable === 'function') {
    return adapter.protectiveChannelAvailable() === true;
  }
  return handshakeView().protectiveAvailable === true;
}
function commandsLocked() {
  return liveReadonly() || liveControlBlocked();
}
function confirmedBackendAck(ack) {
  if (!ack || typeof ack !== 'object') return null;
  if (ack.ok !== true && ack.ok !== false) return null;
  return ack;
}
function ackText(ack) {
  const confirmed = confirmedBackendAck(ack);
  if (!confirmed) return 'немає підтвердження Backend';
  const action = confirmed.action || confirmed.id || '';
  const result = confirmed.ok === true ? 'ACK отримано · виконання не підтверджено' : 'ВІДМОВА';
  return (action ? action + ' · ' : '') + result;
}
function liveReceiptText(receipt) {
  const r = receipt || {};
  const accepted = r.accepted === true || r.stage === 'accepted' ? 'прийнято' : 'не підтверджено';
  const delivered = r.delivered === true ? 'передано' : r.delivered === false ? 'не передано' : 'не підтверджено';
  const executed = r.physical_execution === true ? 'підтверджено' :
    r.physical_execution === false ? 'не виконано' : 'не підтверджено';
  return `Backend: ${accepted} · Owner: ${delivered} · Фізичне виконання: ${executed}`;
}
function blockReasonText(view) {
  const reasons = (view && view.reasons) || [];
  if (!reasons.length) return view && view.ready ? 'Блокувань немає' : 'Готовність не підтверджено';
  return [...new Set(reasons.map(item => item.uk || item.reason || item.code || String(item)))].join(' · ');
}
function compactBlockReasons(view) {
  const labels = {
    fixture: 'Локальні тестові дані',
    backend_missing: 'Немає зв’язку із сервером',
    demo: 'Дані симуляції',
    readonly: 'Сервер у режимі лише перегляду',
    transport: 'Непідтверджений режим сервера',
    backend_profile: 'Непідтверджений режим сервера',
    backend_handshake: 'Сервер не підтвердив готовність',
    owner_handshake: 'Готовність машини не підтверджено',
    motion_ready: 'Рух заблоковано',
    live_control_ready: 'Рух заблоковано',
    physical_admission_unavailable: 'Рух заблоковано',
    stale: 'Дані застаріли'
  };
  const reasons = view.reasons || [];
  const codes = reasons.map(item => item.code || item.reason || item.uk || String(item));
  const summary = [...new Set(codes.filter(code => code !== 'protective_channel_unavailable')
    .map(code => Object.hasOwn(labels, code) ? labels[code] : 'Додаткове обмеження сервера'))];
  return {
    summary: summary.join(' · ') || (view.ready ? 'Блокувань руху немає' : 'Готовність до руху не підтверджено'),
    details: [...new Set(codes)].join(' · ')
  };
}
function physicalStop() {
  const safety = state && state.telemetry && state.telemetry.data && state.telemetry.data.safety;
  if (safety && typeof safety.stop === 'boolean') return safety.stop;
  if (state && (state.stop === true || state.stop === false)) return state.stop;
  return null;
}
const ROVER_MODE_UK = {
  0: 'MANUAL', 1: 'ACRO', 3: 'STEERING', 4: 'HOLD', 5: 'LOITER', 6: 'FOLLOW',
  7: 'SIMPLE', 10: 'AUTO', 11: 'RTL', 12: 'SMART_RTL', 15: 'GUIDED', 16: 'INITIALISING'
};
function pixhawkModeText(mode) {
  if (mode === null || mode === undefined || mode === '') return null;
  if (typeof mode === 'string') return mode;
  if (typeof mode === 'number' && Object.prototype.hasOwnProperty.call(ROVER_MODE_UK, mode)) return ROVER_MODE_UK[mode];
  return 'MODE ' + mode;
}
function speedView() {
  const t = (state && state.telemetry) || {};
  const live = physicalLive();
  if (!state || !state.fresh) {
    if (!state || state.age_ms == null) return {text: live ? 'Невідомо' : 'НЕВІДОМО', cls: 'unknown'};
    return {text: live ? 'STALE · Дані застаріли' : 'ЗАСТАРІЛО', cls: 'stale'};
  }
  if (typeof t.speed_mps === 'number' && Number.isFinite(t.speed_mps)) {
    return {text: t.speed_mps.toFixed(2) + ' м/с', cls: ''};
  }
  return {text: live ? 'Невідомо' : fmt(t.speed_mps, 2, 'м/с'), cls: 'unknown'};
}
function hmiProfile() {
  const profile = profileApi();
  return profile ? profile.current() : {id: 'DEMO', roleUk: 'ОПЕРАТОР', dataSourceUk: 'локальний DEMO Backend /api/beta1', bannerUk: 'DEMO · Backend'};
}
function liveControlTelemetrySource(p) {
  if (p.dataSource === 'LOCAL_FIXTURE') return 'локальний fixture · лише для перевірок';
  return state?.deployment?.telemetry_source === 'LIVE_READONLY'
    ? 'LIVE_READONLY · фізична телеметрія'
    : 'фізична телеметрія не підтверджена';
}
function applyRole() {
  if (document.body && document.body.classList) {
    document.body.classList.remove('role-engineer');
    document.body.classList.add('role-operator');
  }
  const p = hmiProfile();
  const live = liveReadonly();
  const control = liveControl();
  el('role-badge').textContent = control
    ? (p.confirmedRole === 'operator' ? 'ОПЕРАТОР' : p.confirmedRole === 'observer' ? 'СПОСТЕРІГАЧ' : 'РОЛЬ НЕ ПІДТВЕРДЖЕНО')
    : live ? 'СПОСТЕРІГАЧ' : 'ОПЕРАТОР';
  const source = live
    ? (p.dataSource === 'LOCAL_FIXTURE' ? (p.dataSourceUk || 'локальний fixture · лише для перевірок') : 'фізичне live-джерело · Owner через Backend /api/beta1')
    : control
      ? liveControlTelemetrySource(p)
      : (p.dataSourceUk || p.dataSource || 'локальний DEMO Backend /api/beta1');
  if (el('source-badge')) el('source-badge').textContent = 'джерело: ' + source;
}
function renderLiveControlStrip() {
  if (!liveControl()) return;
  const view = handshakeView();
  const ready = el('h-ready');
  const readySub = el('h-ready-sub');
  const blocks = el('h-blocks');
  const ack = el('h-ack');
  const ackSub = el('h-ack-sub');
  const readiness = state?.readiness;
  const channelBlocked = readiness?.reason === 'physical_command_channel_not_admitted';
  const motionReady = !channelBlocked && view.motionReady;
  if (ready) {
    ready.textContent = motionReady ? 'ГОТОВО ДО РУХУ' : 'НЕ ГОТОВО';
    ready.className = 'metric ' + (motionReady ? 'ok' : 'stale');
  }
  if (readySub) {
    readySub.textContent = channelBlocked ? 'Фізичний канал команд не допущено' : motionReady
      ? 'Backend підтвердив motion_ready. Рух лише прямолінійний уперед або назад.'
      : 'Готовність до руху не підтверджено';
    if (!channelBlocked && view.protectiveAvailable) readySub.textContent += ' · Захисний канал доступний';
  }
  const reasons = compactBlockReasons(view);
  if (blocks) blocks.textContent = reasons.summary;
  if (el('h-block-raw')) el('h-block-raw').textContent = reasons.details;
  if (el('h-block-details')) el('h-block-details').hidden = !reasons.details;
  if (ack) {
    const backendAck = confirmedBackendAck((state && state.ack) || view.ack || null);
    ack.textContent = ackText(backendAck);
    ack.className = 'metric ' + (backendAck && backendAck.ok === false ? 'fault' : 'unknown');
  }
  if (ackSub) ackSub.textContent = liveReceiptText(state && state.command_receipt);
}
function lockPhysicalControls() {
  const readonlyLocked = liveReadonly();
  const controlLocked = liveControlBlocked();
  const locked = readonlyLocked || controlLocked;
  if (typeof document.querySelectorAll === 'function') {
    document.querySelectorAll('[data-physical-command]').forEach(node => {
      const action = (node.dataset && (node.dataset.physicalCommand || node.getAttribute && node.getAttribute('data-physical-command'))) || '';
      if (readonlyLocked) node.disabled = true;
      else if (liveControl()) {
        let gate = action;
        if (action === 'ARM' && state && state.armed === true) gate = 'DISARM';
        if (action === 'SERVICE') gate = state && state.service ? 'SERVICE_OFF' : 'SERVICE_ON';
        node.disabled = !commandPermitted(gate);
      } else if (locked) node.disabled = true;
    });
  }
  ['m-save', 'm-cycle-plan', 'lib-import', 'set-save-motion', 'm-plan-btn',
    'eng-open-brakes'].forEach(id => {
    const node = el(id);
    if (!node) return;
    const library = id === 'm-save' || id === 'lib-import' || id === 'm-plan-btn' || id === 'set-save-motion';
    if (library && operatorLibraryAllowed()) node.disabled = false;
    else if (locked) node.disabled = true;
  });
  if (readonlyLocked) {
    ['s-toggle', 's-apply', 's-release', 'btn-start', 'btn-pause', 'btn-resume',
      'btn-cancel', 'btn-reset'].forEach(id => { if (el(id)) el(id).disabled = true; });
  }
  if (liveControl()) {
    const gates = {
      's-toggle': state && state.service ? 'SERVICE_OFF' : 'SERVICE_ON',
      's-apply': 'APPLY', 's-release': 'RELEASE', 'btn-start': 'START',
      'btn-pause': 'PAUSE', 'btn-resume': 'RESUME', 'btn-cancel': 'CANCEL', 'btn-reset': 'RESET'
    };
    Object.entries(gates).forEach(([id, action]) => {
      if (el(id) && !commandPermitted(action)) el(id).disabled = true;
    });
    const armedNow = state && state.armed === true;
    if (el('arm-toggle')) el('arm-toggle').disabled = armedNow ? !commandPermitted('DISARM') : !commandPermitted('ARM');
    ['stop-top', 'stop-bottom'].forEach(id => {
      const node = el(id);
      if (node) node.disabled = !commandPermitted('STOP');
    });
  } else if (locked) {
    if (el('arm-toggle')) el('arm-toggle').disabled = true;
  }
  const reset = el('btn-reset');
  if (reset && reset.classList) reset.classList.toggle('hidden', liveControl() ? false : (readonlyLocked ? false : !(state && physicalStop())));
  if (el('live-lock-note') && el('live-lock-note').classList) {
    el('live-lock-note').classList.toggle('hidden', !readonlyLocked);
  }
  if (el('live-control-note') && el('live-control-note').classList) {
    el('live-control-note').classList.toggle('hidden', !liveControl());
    if (liveControl()) {
      const view = handshakeView();
      const motionText = view.motionReady
        ? 'LIVE_CONTROL: motion_ready підтверджено. Команди руху доступні лише за command_permissions.'
        : 'LIVE_CONTROL: команди руху заблоковано.';
      el('live-control-note').textContent = motionText;
    }
  }
  if (el('live-control-strip') && el('live-control-strip').classList) {
    el('live-control-strip').classList.toggle('hidden', !liveControl());
  }
  if (el('live-control-estop-note') && el('live-control-estop-note').classList) {
    el('live-control-estop-note').classList.toggle('hidden', !(liveControl() && !protectiveAvailable()));
  }
  ['stop-top', 'stop-bottom'].forEach(id => {
    const node = el(id);
    if (!node) return;
    const stopLocked = liveReadonly() || (liveControl() && !commandPermitted('STOP')) || (!liveControl() && locked);
    if (stopLocked) node.disabled = true;
    if (node.classList) node.classList.toggle('status-only', stopLocked);
    if (node.setAttribute) node.setAttribute('aria-disabled', stopLocked ? 'true' : 'false');
  });
}
const SOURCE_STATUS_UK = {
  UNKNOWN: 'UNKNOWN · Невідомо',
  UNAVAILABLE: 'UNAVAILABLE · Недоступно',
  STALE: 'STALE · Дані застаріли',
  FAULT: 'FAULT',
  OK: 'OK',
  IDLE: 'IDLE',
  ACTIVE: 'ACTIVE'
};
function sourceStatus(item, frameFresh) {
  if (!item) return 'UNKNOWN';
  if (item.available === false || item.status === 'UNAVAILABLE') return 'UNAVAILABLE';
  if (item.status === 'FAULT' || (typeof item.fault === 'number' && item.fault !== 0)) return 'FAULT';
  if (item.status === 'STALE' || item.fresh === false || frameFresh === false ||
      (typeof item.age_ms === 'number' && item.age_ms > 500)) return 'STALE';
  if (item.status && SOURCE_STATUS_UK[item.status]) return item.status;
  if (item.connection === 'DISCONNECTED') return 'UNAVAILABLE';
  if (item.connection === 'STALE') return 'STALE';
  if (item.connection === 'UNKNOWN') return 'UNKNOWN';
  if (item.connection === 'CONNECTED' || item.heartbeat === true) return 'OK';
  if (physicalLive() && !item.status) return 'UNKNOWN';
  return 'OK';
}
function sourceStatusText(status, live) {
  if (live) return SOURCE_STATUS_UK[status] || 'UNKNOWN · Невідомо';
  if (status === 'STALE') return 'ЗАСТАРІЛО';
  if (status === 'UNKNOWN' || status === 'UNAVAILABLE') return 'НЕВІДОМО';
  return status;
}
function sourceStatusCls(status) {
  if (status === 'FAULT') return 'fault';
  if (status === 'STALE') return 'stale';
  if (status === 'UNAVAILABLE') return 'unavailable';
  if (status === 'UNKNOWN' || !status) return 'unknown';
  if (status === 'ACTIVE') return 'active';
  if (status === 'OK' || status === 'IDLE') return 'ok';
  return 'unknown';
}
function inhibitValue() {
  const t = (state && state.telemetry) || {};
  const safety = t.data && t.data.safety;
  if (typeof t.inhibit === 'boolean') return t.inhibit;
  if (safety && typeof safety.inhibit === 'boolean') return safety.inhibit;
  return null;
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
  el('h-transport').textContent = (liveReadonly()
    ? ('LIVE_READONLY · ' + (UgvAdapter.useLocalFixtures && UgvAdapter.useLocalFixtures() ? 'fixture' : 'Backend') + ' · ' + (state.transport || 'LIVE_READONLY'))
    : liveControl()
      ? ('LIVE_CONTROL · ' + (UgvAdapter.useLocalFixtures && UgvAdapter.useLocalFixtures() ? 'fixture' : 'Backend') + ' · ' + (state.transport || 'НЕВІДОМО'))
      : ('API · ' + (state.transport || 'НЕВІДОМО'))) +
    (state.pending ? ' · pending ' + state.pending.action : '');
  el('h-mode').textContent = state.service ? 'SERVICE' : (PHASE_UK[state.phase] || state.phase || 'НЕВІДОМО');
  const confirmedAck = confirmedBackendAck(state.ack);
  el('h-phase').textContent = 'Фаза: ' + (state.phase || 'НЕВІДОМО') + (state.stop ? ' · STOP активний' : '') +
    (confirmedAck ? ' · ' + (liveControl() ? ackText(confirmedAck) : 'ACK ' + (confirmedAck.ok === true ? 'OK' : 'ВІДМОВА')) : '');
  renderLiveControlStrip();
  const speed = speedView();
  el('h-speed').textContent = speed.text;
  el('h-speed').className = 'metric ' + speed.cls;
  if (physicalLive() && (batt.status === 'UNKNOWN' || batt.status === 'UNAVAILABLE' || batt.status === 'STALE' || batt.status === 'FAULT')) {
    el('h-batt').textContent = batt.status === 'FAULT' && batt.view && batt.view.soc_pct != null
      ? powerMeasure(batt, 'soc_pct', 0, '%')
      : powerStatusText(batt.status);
  } else if (batt.status === 'UNKNOWN' && (!batt.view || batt.view.soc_pct == null)) {
    el('h-batt').textContent = 'Невідомо';
  } else if (batt.status === 'STALE') {
    el('h-batt').textContent = 'Дані застаріли';
  } else if (physicalLive() && (!batt.view || batt.view.soc_pct == null) && batt.view && batt.view.voltage_v != null) {
    el('h-batt').textContent = powerMeasure(batt, 'voltage_v', 2, 'В');
  } else {
    el('h-batt').textContent = powerMeasure(batt, 'soc_pct', 0, '%');
  }
  el('h-batt').className = 'metric ' + powerStatusCls(batt.status);
  el('h-batt-sub').textContent = powerMeasure(batt, 'voltage_v', 2, 'В') + ' · ' + powerMeasure(batt, 'current_a', 1, 'А');
  el('h-batt-status').textContent = 'Статус: ' + powerStatusText(batt.status);
  el('h-batt-card').classList.toggle('fault-card', batt.status === 'FAULT');
  applyPowerCard('h-vesc-c-card', 'h-vesc-c', vescC);
  applyPowerCard('h-vesc-d-card', 'h-vesc-d', vescD);
  applyEscHomeCard(2);
  applyEscHomeCard(3);
  applyFaultBanner('power-fault', powerFaultText([batt, vescC, vescD]));
  el('h-pos').textContent = state.fresh ? fmt(t.position_m, 2, 'м') : (state.age_ms == null ? 'НЕВІДОМО' : 'ЗАСТАРІЛО');
  el('h-pos').className = 'metric ' + (state.fresh ? '' : 'stale');
  el('h-mission').textContent = plan && plan.mission ? plan.mission.name : 'Немає';
  el('h-mission-sub').textContent = plan && plan.mission ? plan.mission.type : 'Місію не обрано';
  if (liveControl()) {
    const leg = plan && Number.isInteger(plan.leg_index) && plan.leg_index >= 0
      ? ' · Етап ' + (plan.leg_index + 1) : '';
    el('h-mission-sub').textContent = plan
      ? 'Етап місії: ' + (state.phase || 'Невідомо') + leg
      : 'Перший маршрут: 0 → 2 → 0 м · не завантажено';
  }
  el('h-target').textContent = plan ? fmt(plan.target_m, 2, 'м') : '—';
  el('h-dir').textContent = plan ? ('Напрямок: ' + ({FORWARD: 'вперед', BACKWARD: 'назад', HERE: 'на місці'}[plan.direction] || 'НЕВІДОМО')) : '—';
  const remain = plan && plan.distance_m;
  el('h-dist').textContent = 'НЕВІДОМО / ' + (remain == null ? 'НЕВІДОМО' : fmt(remain, 2, 'м'));
  el('h-brake').textContent = state.confirmed_brake || (physicalLive() ? 'UNKNOWN · Невідомо' : 'НЕВІДОМО');
  el('h-pwm').textContent = state.pwm_us === 'MISMATCH' ? 'PWM: РОЗБІЖНІСТЬ КАНАЛІВ' : ('PWM: ' + (state.pwm_us == null ? (physicalLive() ? 'UNKNOWN' : 'НЕВІДОМО') : state.pwm_us + ' мкс'));
  const armed = state.armed;
  el('h-armed').textContent = armed === true ? 'ARMED' : armed === false ? 'DISARMED' : (physicalLive() ? 'UNKNOWN · Невідомо' : 'НЕВІДОМО');
  const d = t.data || {};
  const px = d.pixhawk;
  const pxStatus = sourceStatus(px, state.fresh);
  if (el('h-pixhawk')) {
    const connected = px && (px.connection === 'CONNECTED' || px.heartbeat === true);
    el('h-pixhawk').textContent = pxStatus !== 'OK' && pxStatus !== 'IDLE' && pxStatus !== 'ACTIVE'
      ? sourceStatusText(pxStatus, physicalLive())
      : (connected ? (px.connection || 'CONNECTED') : ((px && px.connection) || (physicalLive() ? 'UNKNOWN · Невідомо' : 'НЕВІДОМО')));
    el('h-pixhawk').className = 'metric ' + sourceStatusCls(connected && (pxStatus === 'OK' || pxStatus === 'IDLE' || pxStatus === 'ACTIVE') ? 'OK' : pxStatus);
  }
  if (el('h-pixhawk-sub')) {
    const modeText = pixhawkModeText(px && px.mode);
    el('h-pixhawk-sub').textContent = 'режим FC: ' + (modeText || (physicalLive() ? 'Невідомо' : 'НЕВІДОМО')) +
      ' · heartbeat: ' + yn(px && px.heartbeat);
  }
  const ekfStatus = !px ? 'UNKNOWN' : (pxStatus === 'OK' || pxStatus === 'IDLE' || pxStatus === 'ACTIVE'
    ? (px.ekf3 === true ? 'OK' : px.ekf3 === false ? 'FAULT' : 'UNKNOWN')
    : pxStatus);
  if (el('h-ekf')) {
    el('h-ekf').textContent = px && px.ekf3 === true && ekfStatus === 'OK' ? 'EKF OK' :
      px && px.ekf3 === false ? (physicalLive() ? 'FAULT' : 'EKF FAULT') :
      sourceStatusText(ekfStatus, physicalLive());
    el('h-ekf').className = 'metric ' + sourceStatusCls(ekfStatus);
  }
  if (el('h-stop')) {
    const stop = physicalStop();
    const stopKnown = stop === true || stop === false;
    el('h-stop').textContent = stop === true ? 'STOP АКТИВНИЙ' : stop === false ? 'STOP НЕ АКТИВНИЙ' :
      (physicalLive() ? 'UNKNOWN · Невідомо' : 'НЕВІДОМО');
    el('h-stop').className = 'metric ' + (stop === true ? 'stale' : stopKnown ? '' : 'unknown');
  }
  if (el('h-stop-sub')) {
    el('h-stop-sub').textContent = liveReadonly()
      ? 'лише статус, команда на ровер не надсилається'
      : liveControl()
        ? (commandPermitted('STOP')
          ? 'стан STOP · захисний канал підтверджено Backend'
          : 'поточний стан STOP · не квитанція команди')
        : 'стан STOP · кнопка STOP надсилає команду DEMO';
  }
  const inhibit = inhibitValue();
  if (el('h-inhibit')) {
    el('h-inhibit').textContent = inhibit === true ? 'ТАК' : inhibit === false ? 'НІ' : (physicalLive() ? 'UNKNOWN · Невідомо' : 'НЕВІДОМО');
    el('h-inhibit').className = 'metric ' + (inhibit === true ? 'stale' : inhibit == null ? 'unknown' : '');
  }
  const nav = d.externalnav;
  const navStatus = sourceStatus(nav, state.fresh);
  if (el('h-optnav')) {
    el('h-optnav').textContent = navStatus !== 'OK' ? sourceStatusText(navStatus, physicalLive()) :
      (nav && nav.localized === true ? 'ЛОКАЛІЗОВАНО' : nav && nav.localized === false ? 'НЕМАЄ ФІКСАЦІЇ' : (physicalLive() ? 'UNKNOWN · Невідомо' : 'НЕВІДОМО'));
    el('h-optnav').className = 'metric ' + sourceStatusCls(navStatus === 'OK' && nav && nav.localized === false ? 'FAULT' : navStatus);
  }
  if (el('h-optnav-sub')) {
    const cam = d.camera;
    const marks = cam && Array.isArray(cam.markers) ? cam.markers.join(', ') : null;
    el('h-optnav-sub').textContent = 'маркери: ' + (marks || (physicalLive() ? 'UNKNOWN' : 'НЕВІДОМО'));
  }
  const btn = el('arm-toggle');
  btn.textContent = armed === true ? 'DISARM' : 'ARM';
  btn.className = 'btn arm-btn ' + (armed === true ? 'btn-danger' : 'btn-ok');
  const pending = !!state.pending;
  btn.disabled = liveReadonly() || !!state.service || !!state.engineering_active || !online || pending ||
    (liveControl() ? (armed === true ? !commandPermitted('DISARM') : !commandPermitted('ARM')) : (armed !== true && !state.fresh));
  const startLocked = liveControl() ? !commandPermitted('START') : commandsLocked();
  const pauseLocked = liveControl() ? !commandPermitted('PAUSE') : commandsLocked();
  const resumeLocked = liveControl() ? !commandPermitted('RESUME') : commandsLocked();
  const cancelLocked = liveControl() ? !commandPermitted('CANCEL') : commandsLocked();
  const resetLocked = liveControl() ? !commandPermitted('RESET') : commandsLocked();
  el('btn-start').disabled = startLocked || state.phase !== 'READY' || !online || pending || !state.fresh;
  el('btn-pause').disabled = pauseLocked || state.phase !== 'RUNNING' || !online || pending;
  el('btn-resume').disabled = resumeLocked || state.phase !== 'PAUSED' || !online || pending || !state.fresh;
  el('btn-cancel').disabled = cancelLocked || !['READY', 'RUNNING', 'PAUSED', 'STOPPING'].includes(state.phase) || !online || pending;
  if (el('btn-reset')) {
    const canReset = !resetLocked && online && state.fresh && state.stop && !pending
      && state.armed === false && state.confirmed_brake === 'APPLY' && !state.service;
    el('btn-reset').disabled = !canReset;
  }
  lockPhysicalControls();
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
  const serviceAction = state.service ? 'SERVICE_OFF' : 'SERVICE_ON';
  const serviceLocked = liveControl() ? !commandPermitted(serviceAction) : commandsLocked();
  const applyLocked = liveControl() ? !commandPermitted('APPLY') : commandsLocked();
  const releaseLocked = liveControl() ? !commandPermitted('RELEASE') : commandsLocked();
  el('s-toggle').disabled = serviceLocked || !online || !!state.pending;
  el('s-apply').disabled = applyLocked || !state.service || !!state.pending;
  el('s-release').disabled = releaseLocked || !state.service || !!state.pending;
  if (el('s-lock-note')) {
    const blocked = !commandsLocked() && !state.service && state.stop;
    el('s-lock-note').classList.toggle('hidden', !blocked);
    el('s-lock-note').textContent = blocked
      ? 'STOP активний. SERVICE_ON дає 409 stop_latched. Спочатку підтвердіть RESET. ARM, RELEASE і START автоматично не виконуються.'
      : '';
  }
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
  const pxStatus = sourceStatus(d.pixhawk, state.fresh);
  const navStatus = sourceStatus(d.externalnav, state.fresh);
  el('tel-overview').innerHTML = metricGrid([
    ['Профіль', liveReadonly() ? 'LIVE_READONLY' : liveControl() ? 'LIVE_CONTROL' : (state.transport || 'DEMO'), ''],
    ['Зв’язок кадру', state.fresh ? 'СВІЖИЙ' : (physicalLive() ? 'STALE · ЗАСТАРІЛИЙ' : 'ЗАСТАРІЛИЙ'), state.fresh ? '' : 'stale'],
    ['Вік, мс', fmt(state.age_ms, 0), ''],
    ['Pixhawk', physicalLive() && pxStatus !== 'OK' ? sourceStatusText(pxStatus, true) : ((d.pixhawk && (d.pixhawk.connection || (d.pixhawk.heartbeat === true ? 'CONNECTED' : null))) || (physicalLive() ? 'Невідомо' : val(d.pixhawk, 'mode'))), physicalLive() ? sourceStatusCls(pxStatus) : freshness(d.pixhawk).cls],
    ['Режим FC', pixhawkModeText(d.pixhawk && d.pixhawk.mode) || (physicalLive() ? 'Невідомо' : val(d.pixhawk, 'mode')), physicalLive() ? sourceStatusCls(pixhawkModeText(d.pixhawk && d.pixhawk.mode) ? 'OK' : 'UNKNOWN') : freshness(d.pixhawk).cls],
    ['EKF', d.pixhawk && d.pixhawk.ekf3 === true ? 'OK' : d.pixhawk && d.pixhawk.ekf3 === false ? 'FAULT' : (physicalLive() ? sourceStatusText(pxStatus === 'OK' ? 'UNKNOWN' : pxStatus, true) : 'НЕВІДОМО'), d.pixhawk && d.pixhawk.ekf3 === false ? 'fault' : ''],
    ['Позиція', state.fresh ? fmt(t.position_m, 2, 'м') : (physicalLive() ? 'STALE · Дані застаріли' : fmt(t.position_m, 2, 'м')), ''],
    ['Швидкість', speedView().text, speedView().cls],
    ['ARM', t.armed === true ? 'ARMED' : t.armed === false ? 'DISARMED' : (physicalLive() ? 'UNKNOWN · Невідомо' : 'НЕВІДОМО'), ''],
    ['АКБ', powerStatusText(batt.status), powerStatusCls(batt.status)],
    ['VESC C', powerStatusText(vescC.status), powerStatusCls(vescC.status)],
    ['VESC D', powerStatusText(vescD.status), powerStatusCls(vescD.status)],
    ['Оптична навігація', physicalLive() ? sourceStatusText(navStatus, true) : (d.externalnav && d.externalnav.localized ? 'ТАК' : 'НЕВІДОМО'), sourceStatusCls(navStatus)]
  ]);
  const battStale = batt.status === 'STALE';
  const battItem = Object.assign({}, batt.data || {}, batt.view || {});
  const bms = bmsSource();
  el('tel-battery').innerHTML =
    '<p class="sub">АКБ читається лише з data.battery / power.battery. Напруга ESC або VESC не підставляється. Вимкнений BATT_MONITOR лишає АКБ невідомою.</p>' +
    metricGrid([
      ['Статус АКБ', powerStatusText(batt.status), powerStatusCls(batt.status)],
      ['Напруга', powerMeasure(batt, 'voltage_v', 2, 'В'), powerStatusCls(batt.status)],
      ['Струм', powerMeasure(batt, 'current_a', 2, 'А'), powerStatusCls(batt.status)],
      ['Потужність', powerMeasure(batt, 'power_w', 1, 'Вт'), powerStatusCls(batt.status)],
      ['SOC', powerMeasure(batt, 'soc_pct', 0, '%'), powerStatusCls(batt.status)],
      ['Температура', powerMeasure(batt, 'temp_c', 1, '°C'), powerStatusCls(batt.status)],
      ['Залишок ємності', (batt.status === 'UNKNOWN' || batt.status === 'UNAVAILABLE') ? unknownLabel() : remainingCapacityText(battItem, battStale), powerStatusCls(batt.status)],
      ['Джерело АКБ', 'лише battery', '']
    ]) +
    '<h3>BMS</h3>' +
    '<p class="sub">Майбутній блок АКБ. Фізичний провайдер ще не підтверджений. Дозволені транспорти: CAN і Bluetooth. BMS не підставляється в power.battery і не бере напругу з ESC.</p>' +
    metricGrid([
      ['Стан BMS', bmsStatusText(bms.status), bmsStatusCls(bms.status)],
      ['Напруга BMS', bmsMeasure(bms, 'voltage_v', 2, 'В'), bmsStatusCls(bms.status)],
      ['Струм BMS', bmsMeasure(bms, 'current_a', 2, 'А'), bmsStatusCls(bms.status)],
      ['SOC BMS', bmsMeasure(bms, 'soc_pct', 0, '%'), bmsStatusCls(bms.status)],
      ['Потужність BMS', bmsMeasure(bms, 'power_w', 1, 'Вт'), bmsStatusCls(bms.status)],
      ['Температура BMS', bmsMeasure(bms, 'temp_c', 1, '°C'), bmsStatusCls(bms.status)],
      ['Залишок ємності BMS', remainingCapacityText(bms.status === 'FRESH' ? bms.item : null, bms.status === 'STALE'), bmsStatusCls(bms.status)],
      ['Джерело BMS', bmsTransportText(bms), bmsStatusCls(bms.status)]
    ]);
  el('tel-vesc').innerHTML = '<div class="grid">' +
    vescCard('C · лівий · ID 2', vescC) + vescCard('D · правий · ID 1', vescD) + '</div>';
  renderEscTelemetry(d.esc);
  const cam = d.camera, nav = d.externalnav;
  const markers = (cam && cam.markers) || (state.profile && state.profile.markers.map(m => m.id)) || [];
  el('camera-markers').innerHTML = markers.map(id => `<span class="mk">маркер ${id}</span>`).join('');
  el('camera-placeholder').textContent = cam && cam.stream ? 'Стрім камери' :
    (liveReadonly() ? 'Плейсхолдер камери · стрім не підтверджено у LIVE_READONLY' : liveControl() ? 'Плейсхолдер камери · стрім не підтверджено у LIVE_CONTROL' : 'Плейсхолдер камери · стрім недоступний у цьому DEMO');
  el('nav-metrics').innerHTML = metricGrid([
    ['Статус навігації', sourceStatusText(navStatus, physicalLive()), sourceStatusCls(navStatus)],
    ['Позиція', physicalLive() && navStatus !== 'OK' ? sourceStatusText(navStatus, true) : val(nav, 'position_m', 2, 'м'), physicalLive() ? sourceStatusCls(navStatus) : freshness(nav).cls],
    ['Курс', physicalLive() && navStatus !== 'OK' ? sourceStatusText(navStatus, true) : val(nav, 'yaw_deg', 1, '°'), physicalLive() ? sourceStatusCls(navStatus) : freshness(nav).cls],
    ['Локалізація', nav && nav.localized === true ? 'ТАК' : nav && nav.localized === false ? 'НІ' : (physicalLive() ? 'UNKNOWN · Невідомо' : 'НЕВІДОМО'), freshness(nav).cls],
    ['Маркери камери', markers.length ? markers.join(', ') : (physicalLive() ? 'UNKNOWN · Невідомо' : 'НЕВІДОМО'), freshness(cam).cls]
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
  const safetyStatus = sourceStatus(d.safety, state.fresh);
  const brakeStatus = sourceStatus(d.brakes, state.fresh);
  el('tel-safety').innerHTML = metricGrid([
    ['E-STOP', t.estop ? 'АКТИВНИЙ' : t.estop === false ? 'НІ' : (physicalLive() ? 'UNKNOWN · Невідомо' : 'НЕВІДОМО'), t.estop ? 'stale' : ''],
    ['Inhibit', inhibitValue() === true ? 'ТАК' : inhibitValue() === false ? 'НІ' : (physicalLive() ? 'UNKNOWN · Невідомо' : 'НЕВІДОМО'), ''],
    ['Watchdog', t.watchdog_ok === true ? 'OK' : t.watchdog_ok === false ? 'FAULT' : (physicalLive() ? 'UNKNOWN · Невідомо' : 'НЕВІДОМО'), ''],
    ['STOP', physicalStop() === true ? 'АКТИВНИЙ' : physicalStop() === false ? 'НІ' : (physicalLive() ? 'UNKNOWN · Невідомо' : 'НІ'), physicalStop() ? 'stale' : ''],
    ['Гальма', state.confirmed_brake || (physicalLive() ? sourceStatusText(brakeStatus, true) : 'НЕВІДОМО'), physicalLive() ? sourceStatusCls(brakeStatus) : ''],
    ['Безпека кадру', t.safe ? 'SAFE' : t.safe === false ? 'UNSAFE' : (physicalLive() ? 'UNKNOWN · Невідомо' : 'НЕВІДОМО'), ''],
    ['Статус safety', physicalLive() ? sourceStatusText(safetyStatus, true) : sourceStatusText(safetyStatus, false), sourceStatusCls(safetyStatus)]
  ]);
}
function renderEscTelemetry(esc) {
  const panel = el('tel-esc');
  if (!panel) return;
  const note = '<p class="sub">ESC Telemetry · незалежні канали MAVLink. ESC №2 і ESC №3 не є VESC C/D і не призначаються лівому чи правому VESC. Напруга ESC не є напругою АКБ. Duty і код несправності не визначаються з цього джерела.</p>';
  panel.innerHTML = note + '<div class="grid">' + escDisplayIds(esc).map(id => {
    const ch = escChannelById(esc, id);
    const view = escEntryState(esc, ch);
    const voltage = view.entryFresh && ch && finiteNumber(ch.voltage_v)
      ? (ch.voltage_v.toFixed(2) + ' ' + escVoltageUnit(ch))
      : (view.stale ? (physicalLive() ? 'STALE · Дані застаріли' : 'ЗАСТАРІЛО') : unknownLabel());
    const cls = view.entryFresh && ch && finiteNumber(ch.voltage_v) ? '' : (view.stale ? 'stale' : 'unknown');
    const source = ch && ch.source ? String(ch.source) : unknownLabel();
    const age = ch && ch.age_ms != null ? (ch.age_ms + ' мс') : unknownLabel();
    const duty = ch && finiteNumber(ch.duty) && view.entryFresh ? ch.duty.toFixed(3) : (view.stale ? (physicalLive() ? 'STALE · Дані застаріли' : 'ЗАСТАРІЛО') : unknownLabel());
    const fault = ch && (finiteNumber(ch.fault) || (ch.fault != null && ch.fault !== '')) && view.entryFresh
      ? String(ch.fault) : (view.stale ? (physicalLive() ? 'STALE · Дані застаріли' : 'ЗАСТАРІЛО') : unknownLabel());
    return `<article class="card"><h3>ESC №${id}</h3>
      <div class="metric ${cls}">${voltage}</div>
      <div class="sub">Температура: ${escFieldText(esc, ch, 'temperature_c', 1, '°C')}</div>
      <div class="sub">Струм: ${escFieldText(esc, ch, 'current_a', 2, 'А')}</div>
      <div class="sub">RPM: ${escFieldText(esc, ch, 'rpm', 0, 'об/хв')}</div>
      <div class="sub">Duty: ${duty}</div>
      <div class="sub">Fault Code: ${fault}</div>
      <div class="sub">Джерело: ${source}</div>
      <div class="sub">Свіжість: ${escFreshnessText(esc, ch)} · вік ${age}</div>
    </article>`;
  }).join('') + '</div>';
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
  const hp = hmiProfile();
  el('set-sys-info').innerHTML = `<p>Профіль HMI: <b>${hp.id}</b></p>
    <p>Режим адаптера: <b>${UgvAdapter.getMode()}</b></p>
    <p>Транспорт стану: <b>${state.transport || 'НЕВІДОМО'}</b></p>
    <p>Роль клієнта: <b>${liveControl() ? (hmiProfile().confirmedRole || 'не підтверджено') : liveReadonly() ? 'observer' : 'operator'}</b></p>
    <p>Джерело даних: <b>${liveReadonly()
      ? (hp.dataSource === 'LOCAL_FIXTURE' ? (hp.dataSourceUk || 'локальний fixture') : 'фізичне live-джерело · Owner через Backend /api/beta1')
      : liveControl()
        ? liveControlTelemetrySource(hp)
        : (hp.dataSourceUk || hp.dataSource)}</b></p>
    ${liveControl() ? `<p>Права на команди за даними Backend: <b>${Object.values(state.command_permissions || {}).some(p => p?.allowed === true) ? 'є окремі дозволи' : 'немає підтверджених дозволів'}</b></p>` : ''}
    <p>${UgvAdapter.getError() || (liveReadonly()
      ? (hp.dataSource === 'LOCAL_FIXTURE'
        ? 'Дані читаються з локального fixture. Цей режим лише для перевірок.'
        : 'Дані читаються з Backend /api/beta1. Адаптер Owner публікує кадри LIVE_READONLY.')
      : liveControl()
        ? (hp.dataSource === 'LOCAL_FIXTURE'
          ? 'Дані читаються з локального fixture LIVE Control. Це не готовність до руху і не захисний канал.'
          : 'Дані читаються з Backend /api/beta1. Рух лише при motion_ready. STOP і DISARM лише при захисному каналі.')
        : 'Дані читаються з локального Backend /api/beta1.')}</p>
    <p>Кадр: <b>${state.fresh ? 'СВІЖИЙ' : (state.age_ms == null ? 'НЕМАЄ КАДРІВ' : 'ЗАСТАРІЛИЙ')}</b></p>
    <p>${hp.temporaryAssumption ? 'Локальні fixtures увімкнено лише для перевірок і не є LIVE-підключенням.' : (liveReadonly() ? 'STOP показано як фізичний стан Owner. Команди, включно зі STOP, не надсилаються.' : liveControl() ? 'LIVE_CONTROL показує готовність до руху, захисний канал і ACK. Без підтвердження Backend команди не виконуються.' : 'DEMO зберігає чинне локальне керування.')}</p>`;
  if (el('hmi-profile')) el('hmi-profile').value = hp.id;
  if (el('hmi-fixture')) el('hmi-fixture').value = hp.fixture || 'nominal';
  if (el('hmi-fixture-wrap')) el('hmi-fixture-wrap').classList.toggle('hidden', hp.dataSource !== 'LOCAL_FIXTURE');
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
  const banner = el('demo-banner');
  if (liveReadonly()) {
    banner.textContent = 'LIVE_READONLY · лише перегляд · команди заблоковано';
    if (banner.classList && banner.classList.add) banner.classList.add('live-readonly');
    else if (banner.classList && banner.classList.toggle) banner.classList.toggle('live-readonly', true);
    if (banner.classList && banner.classList.remove) banner.classList.remove('live-control');
    else if (banner.classList && banner.classList.toggle) banner.classList.toggle('live-control', false);
  } else if (liveControl()) {
    banner.textContent = handshakeView().motionReady
      ? 'LIVE_CONTROL · готовність до руху підтверджено'
      : 'LIVE_CONTROL · рух заблоковано';
    if (banner.classList && banner.classList.add) banner.classList.add('live-control');
    else if (banner.classList && banner.classList.toggle) banner.classList.toggle('live-control', true);
    if (banner.classList && banner.classList.remove) banner.classList.remove('live-readonly');
    else if (banner.classList && banner.classList.toggle) banner.classList.toggle('live-readonly', false);
  } else {
    banner.textContent = transport === 'DEMO' ? 'DEMO · Backend' : ('API · ' + transport);
    if (banner.classList && banner.classList.remove) {
      banner.classList.remove('live-readonly');
      banner.classList.remove('live-control');
    } else if (banner.classList && banner.classList.toggle) {
      banner.classList.toggle('live-readonly', false);
      banner.classList.toggle('live-control', false);
    }
  }
  applyRole();
  el('link-status').textContent = 'Підключення: ' + (online ? 'є' : 'немає') + ' · ' + mode +
    ((liveReadonly() || liveControl()) ? (UgvAdapter.useLocalFixtures && UgvAdapter.useLocalFixtures() ? ' · fixture' : ' · Backend') : '');
  const stopNow = physicalStop();
  const stopLabel = liveReadonly()
    ? (stopNow === true ? 'STOP · АКТИВНИЙ' : stopNow === false ? 'STOP · СТАТУС' : 'STOP · UNKNOWN')
    : liveControl()
      ? (stopNow === true ? 'STOP · АКТИВНИЙ' : stopNow === false ? 'STOP' : 'STOP · UNKNOWN')
      : 'STOP';
  if (el('stop-top')) el('stop-top').textContent = stopLabel;
  if (el('stop-bottom')) el('stop-bottom').textContent = stopLabel;
  lockPhysicalControls();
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

function guardLiveControl(action) {
  if (!liveControl()) return false;
  if (commandPermitted(action)) return false;
  const name = String(action || '').toUpperCase();
  if (name === 'STOP' || name === 'DISARM') {
    notice('LIVE_CONTROL: ' + name + ' не виконано. Фізичне виконання не підтверджено. Потрібна незалежна аварійна зупинка.');
    return true;
  }
  const perm = state && state.command_permissions && state.command_permissions[name];
  notice('LIVE_CONTROL: команду ' + action + ' не надіслано. ' +
    ((perm && perm.reason) || blockReasonText(handshakeView())));
  return true;
}

async function send(action) {
  if (liveReadonly()) {
    notice('LIVE_READONLY: команду ' + action + ' не надіслано. Показано лише стан.');
    return;
  }
  if (guardLiveControl(action)) return;
  try {
    const pending = await UgvAdapter.command(action);
    await refresh();
    if (liveControl()) {
      notice(action + ' · ' + liveReceiptText(pending));
    } else {
      notice('Команду ' + action + ' надіслано. Відображається підтверджений стан.');
    }
  } catch (err) {
    const extra = (err && err.payload && err.payload.independent_stop_required)
      ? ' Фізичне виконання не підтверджено. Потрібна незалежна аварійна зупинка.'
      : '';
    notice('Відмова: ' + errText(err) + extra);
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
  const stop = () => {
    if (liveReadonly()) {
      notice('LIVE_READONLY: STOP показано як статус. Фізичний STOP на ровер не надсилається.');
      return;
    }
    if (guardLiveControl('STOP')) return;
    if (liveControl()) {
      ask('Підтвердити STOP?',
        'STOP дозволений лише якщо Backend підтвердив захисний канал. Готовність до руху для STOP не потрібна. Після підтвердження очікується фактичний ACK Backend. Автоматичного повтору немає.',
        () => send('STOP'));
      return;
    }
    send('STOP');
  };
  el('stop-top').onclick = stop;
  el('stop-bottom').onclick = stop;
  el('btn-reset').onclick = () => {
    if (liveReadonly()) {
      notice('RESET у LIVE_READONLY заблоковано. Команда не надсилається.');
      return;
    }
    if (guardLiveControl('RESET')) return;
    ask('Підтвердити RESET STOP?',
      liveControl()
        ? 'RESET STOP у LIVE_CONTROL скидає лише зафіксований STOP після підтвердження Backend. ARM, RELEASE і START автоматично не виконуються.'
        : 'Скидається лише програмний STOP DEMO. ARM, RELEASE і START не виконуються. Рух не запускається.',
      () => send('RESET'));
  };
  el('arm-toggle').onclick = () => {
    if (liveReadonly()) { notice('LIVE_READONLY: ARM/DISARM заблоковано.'); return; }
    if (guardLiveControl(state && state.armed === true ? 'DISARM' : 'ARM')) return;
    const armed = state && state.armed === true;
    ask(armed ? 'Підтвердити DISARM?' : 'Підтвердити ARM?',
      liveControl()
        ? (armed
          ? 'DISARM дозволений лише якщо Backend підтвердив захисний канал. Готовність до руху для DISARM не потрібна. Кнопка зміниться лише після фактичного ACK Backend.'
          : 'ARM дозволений лише при motion_ready і command_permissions.ARM. Кнопка зміниться лише після фактичного ACK Backend.')
        : 'Кнопка зміниться лише після підтвердженого стану.',
      () => send(armed ? 'DISARM' : 'ARM'));
  };
  el('btn-start').onclick = () => {
    if (liveReadonly()) { notice('LIVE_READONLY: START заблоковано.'); return; }
    if (guardLiveControl('START')) return;
    const cycle = state && state.transport === 'DEMO' && state.cycle_supported && state.cycle;
    const dir = state && state.plan && state.plan.direction;
    const text = liveControl()
      ? ('START запускає прямолінійний рух ' + ({FORWARD: 'уперед', BACKWARD: 'назад', HERE: 'на місці'}[dir] || 'за обраною місією') +
        '. Зміна напрямку дозволена лише після повної зупинки. Очікується ACK Backend.')
      : cycle && cycle.status === 'READY'
        ? 'DEMO: HOME → ' + fmt(cycle.target_m, 2, 'м') + ' → HOME, повторень: ' + cycle.repeats + '. Один START запускає всю серію.'
        : 'Місія стартує лише в DEMO або через наявний API.';
    ask('Підтвердити START?', text, () => send('START'));
  };
  el('btn-pause').onclick = () => {
    if (liveReadonly()) { notice('LIVE_READONLY: PAUSE заблоковано.'); return; }
    if (guardLiveControl('PAUSE')) return;
    send('PAUSE');
  };
  el('btn-resume').onclick = () => {
    if (liveReadonly()) { notice('LIVE_READONLY: RESUME заблоковано.'); return; }
    if (guardLiveControl('RESUME')) return;
    if (liveControl()) {
      ask('Підтвердити RESUME?', 'RESUME продовжує місію лише при motion_ready і фактичному ACK Backend.', () => send('RESUME'));
      return;
    }
    send('RESUME');
  };
  el('btn-cancel').onclick = () => {
    if (liveReadonly()) { notice('LIVE_READONLY: CANCEL заблоковано.'); return; }
    if (guardLiveControl('CANCEL')) return;
    send('CANCEL');
  };
  el('s-toggle').onclick = () => {
    if (liveReadonly()) { notice('LIVE_READONLY: SERVICE заблоковано.'); return; }
    if (guardLiveControl(state && state.service ? 'SERVICE_OFF' : 'SERVICE_ON')) return;
    if (!state.service && state.stop) {
      notice('STOP активний. SERVICE не вмикається, доки не підтверджено RESET. ARM, RELEASE і START автоматично не виконуються.');
      return;
    }
    if (liveControl()) {
      ask(state.service ? 'Підтвердити вимкнення SERVICE?' : 'Підтвердити SERVICE MODE?',
        'Service Mode у LIVE_CONTROL потребує окремого дозволу Backend. Моторний рух з цього екрана недоступний.',
        () => send(state.service ? 'SERVICE_OFF' : 'SERVICE_ON'));
      return;
    }
    send(state.service ? 'SERVICE_OFF' : 'SERVICE_ON');
  };
  el('s-apply').onclick = () => {
    if (liveReadonly()) { notice('LIVE_READONLY: APPLY заблоковано.'); return; }
    if (guardLiveControl('APPLY')) return;
    send('APPLY');
  };
  el('s-release').onclick = () => {
    if (liveReadonly()) { notice('LIVE_READONLY: RELEASE заблоковано.'); return; }
    if (guardLiveControl('RELEASE')) return;
    ask('Підтвердити RELEASE?',
      liveControl() ? 'RELEASE у LIVE_CONTROL дозволений лише в SERVICE при motion_ready і ACK Backend.' : 'Гальма відпускаються лише в SERVICE і лише в DEMO/API.',
      () => send('RELEASE'));
  };
  ['m-name','m-type','m-marker','m-distance','m-fwd','m-rev','m-acc','m-dec','m-tol','m-fav'].forEach(id => {
    el(id).addEventListener('input', () => { saveDraft(); syncTypeFields(); renderPlanPreview(); });
    el(id).addEventListener('change', () => { saveDraft(); syncTypeFields(); renderPlanPreview(); });
  });
  el('m-plan-btn').onclick = async () => {
    if (liveReadonly()) { notice('LIVE_READONLY: вибір місії для руху заблоковано.'); return; }
    if (guardLiveControl('PLAN')) return;
    try {
      const body = draftFromForm();
      if (editingId) body.id = editingId;
      const preview = UgvAdapter.previewPlan(body);
      if (liveControl() && preview && (preview.direction === 'FORWARD' || preview.direction === 'BACKWARD')) {
        const moving = state && state.telemetry && typeof state.telemetry.speed_mps === 'number' && Math.abs(state.telemetry.speed_mps) > 0.01;
        const stopped = state && state.telemetry && state.telemetry.stopped === true;
        if (moving && !stopped) {
          notice('Зміна напрямку або нової цілі дозволена лише після повної зупинки.');
          return;
        }
      }
      await UgvAdapter.plan(body);
      notice(liveControl()
        ? 'Місію надіслано. Автозапуск вимкнено. Очікується ACK Backend, потім окремий START.'
        : 'Місію обрано. Автозапуск вимкнено — натисніть START на Головній.');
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
    if (liveControl() && hmiProfile().confirmedRole !== 'operator') {
      notice('Збереження місії доступне лише оператору.');
      return;
    }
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
    if (guardLiveControl('DEFAULTS')) return;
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
  el('hmi-profile-apply').onclick = () => {
    if (!window.UgvHmiProfile) return;
    UgvHmiProfile.setProfile(el('hmi-profile').value, el('hmi-fixture').value);
  };
  el('hmi-profile').onchange = () => {
    el('hmi-fixture-wrap').classList.toggle('hidden', hmiProfile().dataSource !== 'LOCAL_FIXTURE');
  };
  el('api-reconnect').onclick = async () => {
    UgvAdapter.setToken(el('api-token').value.trim());
    await UgvAdapter.probe();
    notice('Режим: ' + UgvAdapter.getMode());
    await refresh();
  };
  if (el('operator-login')) el('operator-login').onclick = async () => {
    try {
      const secret = (el('api-token') && el('api-token').value || '').trim();
      const response = await fetch('/hmi/operator/login', {
        method: 'POST', headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({secret})
      });
      const data = await response.json();
      if (!response.ok) throw new Error((data && data.error && data.error.code) || 'forbidden');
      if (window.UgvHmiProfile) await UgvHmiProfile.init();
      applyRole();
      notice('Роль оператора підтверджено.');
      await refresh();
    } catch (err) { notice('Вхід оператора відхилено: ' + errText(err)); }
  };
  if (el('operator-logout')) el('operator-logout').onclick = async () => {
    try {
      await fetch('/hmi/operator/logout', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: '{}'});
      if (window.UgvHmiProfile) await UgvHmiProfile.init();
      applyRole();
      notice('Роль спостерігача збережено.');
      await refresh();
    } catch (err) { notice('Не вдалося повернути роль спостерігача: ' + errText(err)); }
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
  if (window.UgvHmiProfile) await UgvHmiProfile.init();
  applyTheme(ui.theme || 'dark');
  applyRole();
  lockPhysicalControls();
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
