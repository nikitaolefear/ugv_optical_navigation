'use strict';
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

function harness() {
  const nodes = new Map();
  const el = id => {
    if (!nodes.has(id)) nodes.set(id, {textContent: '', innerHTML: '', dataset: {}, classList: {toggle(name, value) { this[name] = value; }}});
    return nodes.get(id);
  };
  const adapter = {getMode: () => 'API', errorText: e => e.message, missions: async () => []};
  const context = vm.createContext({
    document: {getElementById: el, querySelectorAll: () => [], body: {classList: {remove() {}, add() {}, toggle() {}}}},
    localStorage: {getItem: () => '{}'}, window: {}, UgvAdapter: adapter
  });
  const script = fs.readFileSync(path.join(__dirname, '../static/app.js'), 'utf8');
  assert.match(script, /boot\(\);\s*$/);
  vm.runInContext(script.replace(/boot\(\);\s*$/, ''), context);
  vm.runInContext('fillMarkers = renderService = renderSettings = renderLibrary = renderPlanPreview = () => {};', context);
  return {adapter, el, context, refresh: () => vm.runInContext('refresh()', context)};
}
function frame(battery, c, d) {
  return {transport: 'DEMO', fresh: true, armed: false, phase: 'IDLE', telemetry: {data: {}},
    power: {battery, vesc_c: c, vesc_d: d}};
}
test('independent source: missing battery, VESC voltage never substitutes', async () => {
  const h = harness();
  h.adapter.state = async () => frame({status:'UNKNOWN'}, {status:'IDLE', voltage_v:48}, {status:'FAULT', fault:3});
  await h.refresh();
  assert.equal(h.el('h-batt').textContent, 'Невідомо');
  assert.doesNotMatch(h.el('tel-battery').innerHTML, /48/);
  assert.equal(h.el('h-vesc-c').dataset.status, 'IDLE');
  assert.equal(h.el('h-vesc-d').dataset.status, 'FAULT');
  assert.match(h.el('power-fault').textContent, /VESC D/);
});
test('STALE sources hide measurements; unknown remains unknown', async () => {
  const h = harness();
  h.adapter.state = async () => frame({status:'STALE', voltage_v:47.6}, {status:'STALE', rpm:5}, {status:'UNKNOWN'});
  await h.refresh();
  assert.equal(h.el('h-batt').textContent, 'Дані застаріли');
  assert.doesNotMatch(h.el('tel-battery').innerHTML, /47\.6/);
  assert.equal(h.el('h-vesc-c').dataset.status, 'STALE');
  assert.equal(h.el('h-vesc-d').dataset.status, 'UNKNOWN');
});
test('successful state, rejected refresh, then recovery', async () => {
  const h = harness();
  const good = frame({status:'OK', soc_pct:86, voltage_v:47.92}, {status:'IDLE'}, {status:'UNKNOWN'});
  h.adapter.state = async () => good;
  await h.refresh();
  assert.equal(h.el('h-batt').textContent, '86 %');
  h.adapter.state = async () => { throw Error('offline'); };
  await h.refresh();
  assert.equal(h.el('h-link').textContent, 'НЕМАЄ ЗВ’ЯЗКУ');
  assert.equal(h.el('h-batt').textContent, 'Дані застаріли');
  assert.equal(h.el('h-vesc-c').dataset.status, 'STALE');
  assert.equal(h.el('h-vesc-d').dataset.status, 'UNKNOWN');
  assert.doesNotMatch(h.el('tel-battery').innerHTML, /47\.92/);
  h.adapter.state = async () => good;
  await h.refresh();
  assert.equal(h.el('h-batt').textContent, '86 %');
  assert.equal(h.el('h-vesc-c').dataset.status, 'IDLE');
});

test('DEMO cycle UI is opt-in and shows progress or stale status', async () => {
  const h = harness();
  const base = frame({status:'OK'}, {status:'IDLE'}, {status:'IDLE'});
  h.adapter.state = async () => base;
  await h.refresh();
  assert.equal(h.el('m-cycle-card').classList.hidden, true);
  assert.equal(h.el('m-cycle-plan').disabled, true);
  const running = {...base, phase:'RUNNING', profile:{min_m:0,max_m:25,markers:[]}, cycle_supported:true,
    cycle:{status:'RUNNING', completed:1, repeats:3, leg:'RETURN', target_m:2.5}};
  h.adapter.state = async () => running;
  await h.refresh();
  assert.equal(h.el('m-cycle-card').classList.hidden, false);
  assert.equal(h.el('h-cycle-card').classList.hidden, false);
  assert.equal(h.el('h-cycle-count').textContent, '1 / 3');
  assert.match(h.el('h-cycle-status').textContent, /до HOME/);
  assert.equal(h.el('m-cycle-plan').disabled, true);
  h.adapter.state = async () => { throw Error('offline'); };
  await h.refresh();
  assert.equal(h.el('h-cycle-count').textContent, 'Дані застаріли');
  assert.equal(h.el('m-cycle-plan').disabled, true);
  h.adapter.state = async () => ({...running, transport:'LIVE'});
  await h.refresh();
  assert.equal(h.el('m-cycle-card').classList.hidden, true);
  assert.equal(h.el('h-cycle-card').classList.hidden, true);
});

test('STOP shows first cause and retains incident separately after restart or link loss', async () => {
  const h = harness();
  const base = frame({status:'OK'}, {status:'IDLE'}, {status:'IDLE'});
  const incident = {reason:'lost_permit', ts_ms:1000, fresh:false, age_ms:501,
    cycle:{completed:17, repeats:20, leg:'RETURN'}};
  h.adapter.state = async () => ({...base, stop:true, phase:'STOPPED',
    stop_diagnostic:incident, last_stop_diagnostic:incident});
  await h.refresh();
  assert.match(h.el('h-stop-diagnostic').textContent, /Втрачено дозвіл.*501 мс.*17\/20/);
  assert.equal(h.el('h-last-stop').classList.hidden, true);
  h.adapter.state = async () => { throw Error('offline'); };
  await h.refresh();
  assert.match(h.el('h-stop-diagnostic').textContent, /без зв’язку/);
  h.adapter.state = async () => ({...base, stop:true, stop_diagnostic:{reason:'restart',ts_ms:2000},
    last_stop_diagnostic:incident});
  await h.refresh();
  assert.match(h.el('h-stop-diagnostic').textContent, /Перезапуск Backend/);
  assert.match(h.el('h-last-stop').textContent, /Останній інцидент.*Втрачено дозвіл/);
  h.adapter.state = async () => ({...base, stop:false, stop_diagnostic:null,last_stop_diagnostic:incident});
  await h.refresh();
  assert.equal(h.el('h-stop-diagnostic').classList.hidden, true);
  assert.match(h.el('h-last-stop').textContent, /Останній інцидент/);
});
