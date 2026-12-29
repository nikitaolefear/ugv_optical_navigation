'use strict';
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

function loadJson(name) {
  return JSON.parse(fs.readFileSync(path.join(__dirname, '../fixtures', name), 'utf8'));
}

function harness(profile) {
  const nodes = new Map();
  const el = id => {
    if (!nodes.has(id)) {
      nodes.set(id, {
        textContent: '', innerHTML: '', dataset: {}, disabled: false, value: '',
        classList: {
          hidden: false,
          toggle(name, value) { this[name] = value; },
          add() {},
          remove() {}
        },
        setAttribute() {},
        className: ''
      });
    }
    return nodes.get(id);
  };
  const commands = [];
  const live = profile === 'LIVE_READONLY';
  const adapter = {
    getMode: () => live ? 'LIVE_READONLY' : 'API',
    errorText: e => e.message,
    missions: async () => [],
    isLiveReadonly: () => live,
    command: async (action) => { commands.push(action); return {}; }
  };
  const profileApi = {
    current: () => ({
      id: live ? 'LIVE_READONLY' : 'DEMO',
      dataSource: live ? 'BACKEND_LIVE_READONLY' : 'LOCAL_DEMO_BACKEND',
      dataSourceUk: live ? 'фізичне live-джерело · Owner через Backend /api/beta1' : 'локальний DEMO Backend /api/beta1',
      temporaryAssumption: false,
      fixture: live ? 'nominal' : null
    }),
    isLiveReadonly: () => live
  };
  const context = vm.createContext({
    document: {
      getElementById: el,
      querySelectorAll: () => [],
      body: {classList: {remove() {}, add() {}, toggle() {}}}
    },
    localStorage: {getItem: () => '{}', setItem() {}},
    window: {},
    UgvAdapter: adapter,
    UgvHmiProfile: profileApi
  });
  const script = fs.readFileSync(path.join(__dirname, '../static/app.js'), 'utf8');
  vm.runInContext(script.replace(/boot\(\);\s*$/, ''), context);
  vm.runInContext('fillMarkers = renderService = renderSettings = renderLibrary = renderPlanPreview = () => {};', context);
  return {adapter, el, context, commands, refresh: () => vm.runInContext('refresh()', context)};
}

test('LIVE_READONLY nominal fixture shows physical sources and explicit labels', async () => {
  const h = harness('LIVE_READONLY');
  const snap = loadJson('live-readonly-nominal.json');
  h.adapter.state = async () => snap;
  await h.refresh();
  assert.equal(h.el('demo-banner').textContent.includes('LIVE_READONLY'), true);
  assert.equal(h.el('role-badge').textContent, 'СПОСТЕРІГАЧ');
  assert.match(h.el('source-badge').textContent, /фізичне live-джерело/);
  assert.doesNotMatch(h.el('source-badge').textContent, /DEMO/);
  assert.equal(h.el('h-pixhawk').textContent, 'CONNECTED');
  assert.match(h.el('h-pixhawk-sub').textContent, /режим FC: HOLD/);
  assert.match(h.el('h-ekf').textContent, /EKF OK/);
  assert.equal(h.el('h-batt').textContent, '73 %');
  assert.doesNotMatch(h.el('h-batt-sub').textContent, /48\.2/);
  assert.equal(h.el('arm-toggle').disabled, true);
  assert.equal(h.el('btn-start').disabled, true);
  assert.equal(h.el('btn-pause').disabled, true);
  assert.equal(h.el('btn-resume').disabled, true);
  assert.equal(h.el('btn-cancel').disabled, true);
  assert.equal(h.el('btn-reset').disabled, true);
  assert.equal(h.el('s-toggle').disabled, true);
  assert.equal(h.el('stop-top').disabled, true);
  assert.equal(h.el('stop-top').textContent.includes('STOP'), true);
  assert.equal(h.commands.length, 0);
});

test('LIVE_READONLY unknown/unavailable/stale/fault stay explicit and do not use DEMO numbers', async () => {
  const unknown = harness('LIVE_READONLY');
  unknown.adapter.state = async () => loadJson('live-readonly-unknown.json');
  await unknown.refresh();
  assert.match(unknown.el('h-batt').textContent, /UNKNOWN/);
  assert.match(unknown.el('h-batt').className, /unknown/);
  assert.doesNotMatch(unknown.el('h-batt').className, /\bok\b|\bfault\b/);
  assert.doesNotMatch(unknown.el('tel-battery').innerHTML, /47\.18/);
  assert.match(unknown.el('h-vesc-d').textContent, /UNKNOWN/);

  const missing = harness('LIVE_READONLY');
  missing.adapter.state = async () => loadJson('live-readonly-unavailable.json');
  await missing.refresh();
  assert.match(missing.el('h-batt').textContent, /UNAVAILABLE/);
  assert.match(missing.el('h-pixhawk').textContent, /UNAVAILABLE/);

  const stale = harness('LIVE_READONLY');
  stale.adapter.state = async () => loadJson('live-readonly-stale.json');
  await stale.refresh();
  assert.match(stale.el('h-batt').textContent, /STALE/);
  assert.doesNotMatch(stale.el('tel-battery').innerHTML, /47\.18/);

  const fault = harness('LIVE_READONLY');
  fault.adapter.state = async () => loadJson('live-readonly-fault.json');
  await fault.refresh();
  assert.equal(fault.el('h-vesc-c').dataset.status, 'FAULT');
  assert.match(fault.el('h-ekf').textContent, /FAULT/);
  assert.match(fault.el('power-fault').textContent, /АКБ/);
});

test('DEMO after STOP shows confirmed RESET and keeps traction blocked', async () => {
  const h = harness('DEMO');
  h.adapter.state = async () => ({
    transport: 'DEMO', fresh: true, armed: false, stop: true, phase: 'STOPPED',
    service: false, pending: null, confirmed_brake: 'APPLY', traction_allowed: false,
    telemetry: {data: {}},
    power: {battery: {status: 'UNKNOWN'}, vesc_c: {status: 'IDLE'}, vesc_d: {status: 'IDLE'}}
  });
  await h.refresh();
  assert.equal(h.el('btn-reset').disabled, false);
  assert.equal(h.el('btn-reset').classList.hidden, false);
  assert.equal(h.el('btn-start').disabled, true);
  assert.equal(h.commands.length, 0);
});

test('LIVE_READONLY contract: null speed is unknown, zero is 0.00, ESC stays independent', async () => {
  const unknownSpeed = harness('LIVE_READONLY');
  unknownSpeed.adapter.state = async () => ({
    transport: 'LIVE_READONLY', fresh: true, armed: false, stop: true, phase: 'IDLE',
    telemetry: {
      speed_mps: null,
      data: {
        pixhawk: {fresh: true, age_ms: 40, heartbeat: true, connection: 'CONNECTED', mode: 4, ekf3: true},
        safety: {fresh: true, stop: true},
        esc: {fresh: true, age_ms: 40, channels: [
          {id: 2, source: 'ESC_TELEMETRY_1_TO_4', unit: 'V', voltage_v: 68.31,
            temperature_c: 10, age_ms: 100, fresh: true}
        ]},
        vesc_c: {status: 'IDLE', voltage_v: 63.25, vesc_id: 2},
        battery: {status: 'OK', voltage_v: 63.25}
      }
    },
    power: {battery: {status: 'OK', voltage_v: 63.25}, vesc_c: {status: 'IDLE', voltage_v: 63.25}, vesc_d: {status: 'UNKNOWN'}}
  });
  await unknownSpeed.refresh();
  assert.equal(unknownSpeed.el('h-speed').textContent, 'Невідомо');
  assert.match(unknownSpeed.el('h-speed').className, /unknown/);
  assert.doesNotMatch(unknownSpeed.el('h-speed').textContent, /0\.00/);
  assert.equal(unknownSpeed.el('h-pixhawk').textContent, 'CONNECTED');
  assert.match(unknownSpeed.el('h-pixhawk-sub').textContent, /режим FC: HOLD/);
  assert.match(unknownSpeed.el('tel-esc').innerHTML, /ESC Telemetry/);
  assert.match(unknownSpeed.el('tel-esc').innerHTML, /ESC канал 2/);
  assert.match(unknownSpeed.el('tel-esc').innerHTML, /68\.31/);
  assert.match(unknownSpeed.el('tel-esc').innerHTML, /Струм: UNKNOWN · RPM: UNKNOWN · Температура: 10 °C/);
  assert.match(unknownSpeed.el('tel-esc').innerHTML, /ESC_TELEMETRY_1_TO_4/);
  assert.doesNotMatch(unknownSpeed.el('tel-esc').innerHTML, /C · лівий · ID 2|D · правий · ID 1/);
  assert.match(unknownSpeed.el('tel-vesc').innerHTML, /C · лівий · ID 2/);
  assert.match(unknownSpeed.el('h-stop').textContent, /STOP АКТИВНИЙ/);
  assert.doesNotMatch(unknownSpeed.el('demo-banner').textContent, /DEMO/);

  const zero = harness('LIVE_READONLY');
  zero.adapter.state = async () => ({
    transport: 'LIVE_READONLY', fresh: true, armed: false, stop: false, phase: 'IDLE',
    telemetry: {speed_mps: 0, data: {pixhawk: {status: 'OK', heartbeat: true, mode: 'HOLD'}}},
    power: {battery: {status: 'UNKNOWN'}, vesc_c: {status: 'UNKNOWN'}, vesc_d: {status: 'UNKNOWN'}}
  });
  await zero.refresh();
  assert.equal(zero.el('h-speed').textContent, '0.00 м/с');

  const staleEsc = harness('LIVE_READONLY');
  staleEsc.adapter.state = async () => ({
    transport: 'LIVE_READONLY', fresh: true, armed: false, phase: 'IDLE',
    telemetry: {
      speed_mps: null,
      data: {esc: {fresh: true, channels: [
        {id: 1, source: 'ESC_TELEMETRY_1_TO_4', unit: 'V', voltage_v: null, age_ms: 2400, fresh: false}
      ]}}
    },
    power: {battery: {status: 'UNKNOWN'}, vesc_c: {status: 'UNKNOWN'}, vesc_d: {status: 'UNKNOWN'}}
  });
  await staleEsc.refresh();
  assert.match(staleEsc.el('tel-esc').innerHTML, /STALE|Невідомо|ЗАСТАРІЛО/);
  assert.doesNotMatch(staleEsc.el('tel-esc').innerHTML, /68\.31|63\.25/);
});

test('DEMO power strings stay unchanged', async () => {
  const h = harness('DEMO');
  h.adapter.state = async () => ({
    transport: 'DEMO', fresh: true, armed: false, phase: 'IDLE',
    telemetry: {data: {}},
    power: {battery: {status: 'UNKNOWN'}, vesc_c: {status: 'IDLE'}, vesc_d: {status: 'IDLE'}}
  });
  await h.refresh();
  assert.equal(h.el('h-batt').textContent, 'Невідомо');
  assert.equal(h.el('demo-banner').textContent, 'DEMO · Backend');
  assert.equal(h.el('role-badge').textContent, 'ОПЕРАТОР');
});

test('DEMO still shows numeric zero speed', async () => {
  const h = harness('DEMO');
  h.adapter.state = async () => ({
    transport: 'DEMO', fresh: true, armed: false, phase: 'IDLE',
    telemetry: {speed_mps: 0, data: {}},
    power: {battery: {status: 'UNKNOWN'}, vesc_c: {status: 'IDLE'}, vesc_d: {status: 'IDLE'}}
  });
  await h.refresh();
  assert.equal(h.el('h-speed').textContent, '0.00 м/с');
  assert.equal(h.el('stop-top').disabled, false);
});
