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
function vescText(item, key, format) {
  if (!item || item.state !== 'FRESH') return item?.state || 'НЕДОСТУПНО';
  const value = item[key];
  if (value === 'НЕДОСТУПНО' || value === null || value === undefined) return 'НЕДОСТУПНО';
  return format(value);
}
function renderVescRtData() {
  const left = vescPacket?.left;
  const right = vescPacket?.right;
  el('vesc-left-duty').textContent = vescText(left, 'duty', v => Number(v).toFixed(6));
  el('vesc-left-rpm').textContent = vescText(left, 'rpm', v => Number(v).toFixed(1));
  el('vesc-left-voltage').textContent = vescText(left, 'voltage_v', v => `${Number(v).toFixed(2)} V`);
  el('vesc-left-motor-current').textContent = vescText(left, 'motor_current_a', v => `${Number(v).toFixed(2)} A`);
  el('vesc-left-battery-current').textContent = vescText(left, 'battery_current_a', v => `${Number(v).toFixed(2)} A`);
  el('vesc-left-fault').textContent = vescText(left, 'fault_code', String);
  el('vesc-right-duty').textContent = vescText(right, 'duty', v => Number(v).toFixed(6));
  el('vesc-right-rpm').textContent = vescText(right, 'rpm', v => Number(v).toFixed(1));
  el('vesc-right-voltage').textContent = vescText(right, 'voltage_v', v => `${Number(v).toFixed(2)} V`);
  el('vesc-right-motor-current').textContent = vescText(right, 'motor_current_a', v => `${Number(v).toFixed(2)} A`);
  el('vesc-right-battery-current').textContent = vescText(right, 'battery_current_a', v => `${Number(v).toFixed(2)} A`);
  el('vesc-right-fault').textContent = vescText(right, 'fault_code', String);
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
