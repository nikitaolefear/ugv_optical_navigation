'use strict';
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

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
  const live = profile === 'LIVE_READONLY';
  const adapter = {
    getMode: () => live ? 'LIVE_READONLY' : 'API',
    errorText: e => e.message,
    missions: async () => [],
    isLiveReadonly: () => live,
    command: async () => { throw new Error('command blocked'); }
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
  return {adapter, el, refresh: () => vm.runInContext('refresh()', context)};
}

function physicalFrame() {
  return {
    transport: 'LIVE_READONLY',
    fresh: true,
    armed: false,
    stop: true,
    phase: 'IDLE',
    telemetry: {
      speed_mps: null,
      data: {
        pixhawk: {fresh: true, age_ms: 40, heartbeat: true, connection: 'CONNECTED', mode: 4, ekf3: true},
        safety: {fresh: true, stop: true},
        battery: {status: 'UNKNOWN', fresh: true, age_ms: 40},
        vesc_c: {status: 'UNKNOWN', fresh: true, age_ms: 40},
        vesc_d: {status: 'UNKNOWN', fresh: true, age_ms: 40},
        bms: {status: 'UNKNOWN', transport: null, physical: false, fresh: false, age_ms: null,
          voltage_v: null, current_a: null, soc_pct: null, temp_c: null},
        esc: {
          fresh: true,
          age_ms: 40,
          channels: [
            {id: 2, source: 'ESC_TELEMETRY_1_TO_4', unit: 'V', voltage_v: 68.12, temperature_c: 10,
              current_a: null, rpm: null, age_ms: 80, fresh: true},
            {id: 3, source: 'ESC_TELEMETRY_1_TO_4', unit: 'V', voltage_v: 68.37, temperature_c: 9,
              current_a: null, rpm: null, age_ms: 90, fresh: true}
          ]
        }
      }
    },
    power: {
      battery: {status: 'UNKNOWN'},
      vesc_c: {status: 'UNKNOWN'},
      vesc_d: {status: 'UNKNOWN'}
    }
  };
}

test('ESC №2 and №3 show voltage, temperature, source and freshness as independent channels', async () => {
  const h = harness('LIVE_READONLY');
  h.adapter.state = async () => physicalFrame();
  await h.refresh();
  assert.equal(h.el('h-esc-2').textContent, '68.12 В');
  assert.equal(h.el('h-esc-3').textContent, '68.37 В');
  assert.match(h.el('h-esc-2-sub').textContent, /10\.0 °C/);
  assert.match(h.el('h-esc-3-sub').textContent, /9\.0 °C/);
  assert.match(h.el('h-esc-2-sub').textContent, /ESC_TELEMETRY_1_TO_4/);
  assert.match(h.el('h-esc-2-sub').textContent, /СВІЖЕ/);
  const html = h.el('tel-esc').innerHTML;
  assert.match(html, /ESC №2/);
  assert.match(html, /ESC №3/);
  assert.match(html, /68\.12 В/);
  assert.match(html, /68\.37 В/);
  assert.match(html, /Температура: 10\.0 °C/);
  assert.match(html, /Температура: 9\.0 °C/);
  assert.match(html, /Струм: Невідомо/);
  assert.match(html, /RPM: Невідомо/);
  assert.match(html, /Duty: Невідомо/);
  assert.match(html, /Fault Code: Невідомо/);
  assert.doesNotMatch(html, /C · лівий · ID 2|D · правий · ID 1|лівий|правий/);
});

test('unknown AKB and BMS stay unknown and never take ESC voltage', async () => {
  const h = harness('LIVE_READONLY');
  h.adapter.state = async () => physicalFrame();
  await h.refresh();
  assert.match(h.el('h-batt').textContent, /UNKNOWN|Невідомо/);
  assert.doesNotMatch(h.el('h-batt').textContent, /68\.12|68\.37/);
  assert.doesNotMatch(h.el('h-batt-sub').textContent, /68\.12|68\.37/);
  const battery = h.el('tel-battery').innerHTML;
  assert.match(battery, /лише battery/);
  assert.match(battery, /Напруга ESC або VESC не підставляється/);
  assert.doesNotMatch(battery, /68\.12|68\.37/);
  assert.match(battery, /Стан BMS/);
  assert.match(battery, /Невідомо/);
  assert.match(battery, /CAN \/ Bluetooth|CAN і Bluetooth/);
  assert.match(battery, /Залишок ємності/);
  assert.match(battery, /SOC/);
  assert.match(battery, /Потужність/);
});

test('future BMS CAN sample is shown only from data.bms and stale values stay hidden', async () => {
  const h = harness('LIVE_READONLY');
  const fresh = physicalFrame();
  fresh.telemetry.data.bms = {
    status: 'FRESH', transport: 'CAN', physical: true, fresh: true, age_ms: 40,
    voltage_v: 67.9, current_a: 1.2, soc_pct: 81, temp_c: 28.4, power_w: 81.5, remaining_ah: 42.5
  };
  h.adapter.state = async () => fresh;
  await h.refresh();
  const shown = h.el('tel-battery').innerHTML;
  assert.match(shown, /67\.90 В/);
  assert.match(shown, /1\.20 А/);
  assert.match(shown, /81 %/);
  assert.match(shown, /81\.5 Вт/);
  assert.match(shown, /28\.4 °C/);
  assert.match(shown, /42\.50 А·год/);
  assert.match(shown, />CAN</);
  assert.doesNotMatch(h.el('h-batt-sub').textContent, /67\.90/);

  const stale = physicalFrame();
  stale.telemetry.data.bms = {
    status: 'STALE', transport: 'BLUETOOTH', physical: true, fresh: false, age_ms: 900,
    voltage_v: 67.9, current_a: 1.2, soc_pct: 81, temp_c: 28.4
  };
  h.adapter.state = async () => stale;
  await h.refresh();
  const hidden = h.el('tel-battery').innerHTML;
  assert.match(hidden, /STALE|Дані застаріли/);
  assert.doesNotMatch(hidden, /67\.90|81 %|28\.4/);
});

test('stale ESC hides voltage and temperature', async () => {
  const h = harness('LIVE_READONLY');
  const snap = physicalFrame();
  snap.telemetry.data.esc.channels[0].fresh = false;
  snap.telemetry.data.esc.channels[0].voltage_v = null;
  snap.telemetry.data.esc.channels[0].temperature_c = null;
  snap.telemetry.data.esc.channels[0].age_ms = 2400;
  h.adapter.state = async () => snap;
  await h.refresh();
  assert.match(h.el('h-esc-2').textContent, /STALE|ЗАСТАРІЛО/);
  assert.doesNotMatch(h.el('tel-esc').innerHTML, /68\.12/);
  assert.match(h.el('h-esc-3').textContent, /68\.37 В/);
});

test('LIVE_READONLY command locks stay in place', async () => {
  const h = harness('LIVE_READONLY');
  h.adapter.state = async () => physicalFrame();
  await h.refresh();
  assert.equal(h.el('arm-toggle').disabled, true);
  assert.equal(h.el('btn-start').disabled, true);
  assert.equal(h.el('stop-top').disabled, true);
  assert.match(h.el('demo-banner').textContent, /LIVE_READONLY/);
});
