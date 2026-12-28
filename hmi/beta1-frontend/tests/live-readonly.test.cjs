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
      dataSourceUk: live ? 'фізичний Owner через Backend /api/beta1' : 'локальний DEMO Backend /api/beta1',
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
  assert.equal(h.el('h-pixhawk').textContent, 'HOLD');
  assert.match(h.el('h-ekf').textContent, /EKF OK/);
  assert.equal(h.el('h-batt').textContent, '73 %');
  assert.doesNotMatch(h.el('h-batt-sub').textContent, /48\.2/);
  assert.equal(h.el('arm-toggle').disabled, true);
  assert.equal(h.el('btn-start').disabled, true);
  assert.equal(h.el('btn-resume').disabled, true);
  assert.equal(h.el('btn-reset').disabled, true);
  assert.equal(h.el('stop-top').textContent.includes('STOP'), true);
});

test('LIVE_READONLY unknown/unavailable/stale/fault stay explicit and do not use DEMO numbers', async () => {
  const unknown = harness('LIVE_READONLY');
  unknown.adapter.state = async () => loadJson('live-readonly-unknown.json');
  await unknown.refresh();
  assert.match(unknown.el('h-batt').textContent, /UNKNOWN/);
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
});
