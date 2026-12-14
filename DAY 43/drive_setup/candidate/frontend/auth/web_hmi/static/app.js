'use strict';
const el = id => document.getElementById(id);
let current = null, busy = false, online = false, confirmedRevision = null;
function render(s) {
  current = s;
  el('state').textContent = s.state;
  el('mission').value = s.mission;
  el('progress').value = s.progress;
  el('percent').textContent = `${s.progress.toFixed(1)} %`;
  el('speed').textContent = `${s.speed_m_s.toFixed(2)} м/с`;
  el('position').textContent = `${s.position_m.toFixed(2)} м`;
  controls();
}
function controls() {
  const blocked = document.body.dataset.control !== 'yes' || !online || busy || !current;
  el('stop').disabled = document.body.dataset.control !== 'yes';
  el('mission').disabled = blocked || current.state !== 'READY';
  el('start').disabled = blocked || current.state !== 'READY';
  el('pause').disabled = blocked || current.state !== 'MOVING';
  el('resume').disabled = blocked || !current.resume_allowed;
  el('reset').disabled = blocked;
  el('fault').disabled = blocked || current.state === 'FAULT';
}
async function command(action, extra = {}) {
  if (busy && action !== 'stop') return;
  busy = true; controls();
  const body = {action, revision: current?.revision, request_id: crypto.randomUUID ? crypto.randomUUID() : `${Date.now()}-${Math.random()}`, ...extra};
  try {
    const response = await hmiFetch('/api/command', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(body)});
    const data = await response.json();
    online = true;
    if (!response.ok) {if(data.status) render(data.status); throw new Error(data.error || 'Помилка сервера');}
    render(data); el('notice').textContent = 'Команду симулятора виконано.';
  } catch (error) {el('notice').textContent = `${error.message}. Перевірте поточний стан перед повторенням.`;}
  finally {busy = false; controls();}
}
async function poll() {
  if (!busy) {
    try {
      const response = await hmiFetch('/api/status');
      if (!response.ok) throw new Error();
      online = true; render(await response.json());
    } catch (_) {online = false; controls(); el('state').textContent = 'ЗВ’ЯЗОК ІЗ СИМУЛЯТОРОМ ВТРАЧЕНО'; el('notice').textContent = 'Дані застарілі. Серверна симуляція може продовжуватися.';}
  }
  setTimeout(poll, 500);
}
el('mission').onchange = () => command('select', {mission:Number(el('mission').value)});
el('start').onclick = () => {confirmedRevision = current.revision; el('route').textContent = el('mission').selectedOptions[0].textContent; el('confirm').showModal();};
el('cancel').onclick = () => el('confirm').close();
el('yes').onclick = () => {el('confirm').close(); command('start', {confirmed:true, revision:confirmedRevision});};
el('stop').onclick = () => {el('confirm').close(); command('stop');};
el('pause').onclick = () => command('pause');
el('resume').onclick = () => command('resume');
el('reset').onclick = () => {el('confirm').close(); command('reset');};
el('fault').onclick = () => command('fault');
if (document.body.dataset.status === 'yes') poll();
controls();

// Independent polling; DEMO command handlers never reference telemetry.
const roverModes = {0:'MANUAL', 1:'ACRO', 3:'STEERING', 4:'HOLD', 5:'LOITER', 6:'FOLLOW', 7:'SIMPLE', 10:'AUTO', 11:'RTL', 12:'SMART_RTL', 15:'GUIDED', 16:'INITIALISING'};
function telemetryField(field, format = String) {
  return field.state === 'FRESH' ? format(field.value) : field.state;
}
let voltagePacket = null;
let servoPacket = null;
let vescPacket = null;
const VESC_DUTY_CLAMP = 0.02;
const VESC_RPM_IDLE_ABS = 30;
const VESC_DUTY_IDLE_ABS = 0.005;
const VESC_STATUS = {
  telemetry_unavailable: 'Телеметрія недоступна',
  fault: 'Помилка',
  idle: 'Нерухомий',
  traction_active: 'Тяга активна',
};
function vescFinite(value) {
  return typeof value === 'number' && Number.isFinite(value);
}
function vescText(item, key, format) {
  if (!item || item.state !== 'FRESH') return item?.state === 'STALE' ? 'STALE' : 'НЕДОСТУПНО';
  const value = item[key];
  if (value === 'НЕДОСТУПНО' || value === null || value === undefined) return 'НЕДОСТУПНО';
  return format(value);
}
function vescDriveStatus(item) {
  if (!item || item.state !== 'FRESH') return {label: VESC_STATUS.telemetry_unavailable, code: 'telemetry_unavailable'};
  const duty = item.duty, rpm = item.rpm, fault = item.fault_code;
  if (duty === 'НЕДОСТУПНО' || rpm === 'НЕДОСТУПНО' || fault === 'НЕДОСТУПНО') {
    return {label: VESC_STATUS.telemetry_unavailable, code: 'telemetry_unavailable'};
  }
  if (!vescFinite(duty) || !vescFinite(rpm) || !vescFinite(fault)) {
    return {label: VESC_STATUS.telemetry_unavailable, code: 'telemetry_unavailable'};
  }
  if (Number(fault) !== 0) return {label: VESC_STATUS.fault, code: 'fault'};
  if (Math.abs(rpm) < VESC_RPM_IDLE_ABS && Math.abs(duty) <= VESC_DUTY_IDLE_ABS) {
    return {label: VESC_STATUS.idle, code: 'idle'};
  }
  return {label: VESC_STATUS.traction_active, code: 'traction_active'};
}
function vescFreshness(item) {
  if (!item) return 'НЕДОСТУПНО';
  const age = item.age_s;
  const ageText = vescFinite(age) ? ` (${Number(age).toFixed(1)} с)` : '';
  if (item.state === 'FRESH') return `Свіжа${ageText}`;
  if (item.state === 'STALE') return `Застаріла${ageText}`;
  return 'НЕДОСТУПНО';
}
function renderVescSide(side) {
  const item = vescPacket?.[side];
  const status = item?.drive_status_code && item?.drive_status
    ? {label: item.drive_status, code: item.drive_status_code}
    : vescDriveStatus(item);
  const card = el(`vesc-${side}-card`);
  if (card) card.dataset.status = status.code;
  const statusEl = el(`vesc-${side}-status`);
  if (statusEl) {
    statusEl.textContent = status.label;
    statusEl.dataset.status = status.code;
  }
  const freshnessEl = el(`vesc-${side}-freshness`);
  if (freshnessEl) freshnessEl.textContent = item?.freshness || vescFreshness(item);
  el(`vesc-${side}-voltage`).textContent = vescText(item, 'voltage_v', v => `${Number(v).toFixed(2)} V`);
  const dutyEl = el(`vesc-${side}-duty`);
  const duty = item?.state === 'FRESH' && vescFinite(item.duty) ? Number(item.duty) : null;
  const exceeds = item?.duty_exceeds_clamp === true || (duty !== null && Math.abs(duty) > VESC_DUTY_CLAMP);
  if (duty === null) {
    dutyEl.textContent = vescText(item, 'duty', v => `${(Number(v) * 100).toFixed(2)} %`);
  } else {
    dutyEl.textContent = `${(duty * 100).toFixed(2)} %`;
  }
  if (dutyEl) dutyEl.classList.toggle('duty-exceeded', !!exceeds && duty !== null);
  el(`vesc-${side}-rpm`).textContent = vescText(item, 'rpm', v => Number(v).toFixed(1));
  el(`vesc-${side}-motor-current`).textContent = vescText(item, 'motor_current_a', v => `${Number(v).toFixed(2)} A`);
  el(`vesc-${side}-battery-current`).textContent = vescText(item, 'battery_current_a', v => `${Number(v).toFixed(2)} A`);
  el(`vesc-${side}-fault`).textContent = vescText(item, 'fault_code', String);
}
function renderVescRtData() {
  renderVescSide('left');
  renderVescSide('right');
}
function renderServoOutputs() {
  for (const channel of ['5', '6']) {
    const row = servoPacket?.outputs?.[channel];
    const age = row?.age_s + (performance.now() - servoPacket?.renderedAt) / 1000;
    const fresh = row?.state === 'FRESH' && age >= 0 && age < 3 && Number.isInteger(row.pwm_us);
    const state = fresh ? 'FRESH' : ['FRESH', 'STALE'].includes(row?.state) ? 'STALE' : 'UNKNOWN';
    el(`servo-${channel}`).textContent = fresh ? `${row.pwm_us} мкс · ${state}` : state;
  }
}
function renderVoltage() {
  const age = voltagePacket?.age_s;
  const elapsed = voltagePacket ? (performance.now() - voltagePacket.renderedAt) / 1000 : 0;
  const currentAge = typeof age === 'number' ? age + elapsed : null;
  const valid = voltagePacket?.state === 'FRESH' && currentAge !== null && currentAge < 3;
  el('voltage').textContent = valid ? `${voltagePacket.value.toFixed(2)} V` : (currentAge !== null ? 'Застаріло' : 'Немає даних');
  el('voltage-source').textContent = voltagePacket?.source || '';
  el('voltage-age').textContent = currentAge === null ? '' : `(${currentAge.toFixed(1)} с)`;
}
function unavailableTelemetry() {
  if (voltagePacket) voltagePacket.state = 'STALE';
  if (servoPacket) servoPacket.renderedAt = -Infinity;
  if (vescPacket) {
    if (vescPacket.left) vescPacket.left.state = 'STALE';
    if (vescPacket.right) vescPacket.right.state = 'STALE';
  }
  renderVoltage();
  renderServoOutputs();
  renderVescRtData();
  for (const id of ['connection', 'armed', 'flight-mode', 'yaw']) el(id).textContent = 'STALE';
}
async function pollTelemetry() {
  try {
    const response = await hmiFetch('/api/telemetry', {signal:AbortSignal.timeout(2000)});
    if (!response.ok) throw new Error();
    const s = await response.json();
    telemetryRenderedAt = performance.now();
    el('connection').textContent = s.connection;
    el('armed').textContent = telemetryField(s.armed);
    el('flight-mode').textContent = telemetryField(s.flight_mode, m => {
      const name = m.autopilot === 3 && m.vehicle_type === 10 && (m.base_mode & 1) ? roverModes[m.custom_mode] : null;
      return name || 'UNKNOWN';
    });
    voltagePacket = {...s.voltage_v, ...s.voltage_detail, renderedAt: performance.now()};
    servoPacket = {outputs: s.servo_outputs, renderedAt: telemetryRenderedAt};
    vescPacket = s.vesc_rtdata || null;
    renderVoltage();
    renderServoOutputs();
    renderVescRtData();
    el('yaw').textContent = telemetryField(s.yaw_deg, v => `${v.toFixed(1)}°`);
  } catch (_) { unavailableTelemetry(); }
  setTimeout(pollTelemetry, 500);
}
// Clear displayed physical values if background timers/network stop advancing.
let telemetryRenderedAt = 0;
setInterval(() => {
  renderVoltage();
  renderServoOutputs();
  renderVescRtData();
  if (performance.now() - telemetryRenderedAt > 3000) unavailableTelemetry();
}, 100);
document.addEventListener('visibilitychange', () => { unavailableTelemetry(); });
if (document.body.dataset.telemetry === 'yes') pollTelemetry();
