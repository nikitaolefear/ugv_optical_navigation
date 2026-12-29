'use strict';
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

function loadJson(name) {
  return JSON.parse(fs.readFileSync(path.join(__dirname, '../fixtures', name), 'utf8'));
}

function blockedHandshake(snap) {
  const reasons = [
    {uk: 'Локальний fixture LIVE Control не є handshake Backend/Owner і не дає готовності до руху.'}
  ];
  if (snap && Array.isArray(snap.block_reasons)) {
    snap.block_reasons.forEach(item => reasons.push({uk: item}));
  }
  return {ready: false, motionReady: false, reasons, ack: snap && snap.ack || null};
}

function harness(kind) {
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
  const liveControl = kind === 'LIVE_CONTROL';
  const liveReadonly = kind === 'LIVE_READONLY';
  const adapter = {
    getMode: () => liveControl ? 'LIVE_CONTROL' : liveReadonly ? 'LIVE_READONLY' : 'API',
    errorText: e => e.message,
    missions: async () => [],
    isLiveReadonly: () => liveReadonly,
    isLiveControl: () => liveControl,
    useLocalFixtures: () => liveControl || liveReadonly,
    liveControlHandshake: () => blockedHandshake(adapter._snap),
    previewPlan: body => ({mission: body, target_m: body.m || 0, distance_m: 1, direction: 'FORWARD'}),
    command: async (action) => { commands.push(action); return {}; },
    plan: async () => { commands.push('PLAN'); return {}; }
  };
  const profileApi = {
    current: () => ({
      id: liveControl ? 'LIVE_CONTROL' : liveReadonly ? 'LIVE_READONLY' : 'DEMO',
      dataSource: liveControl || liveReadonly ? 'LOCAL_FIXTURE' : 'LOCAL_DEMO_BACKEND',
      dataSourceUk: liveControl || liveReadonly ? 'локальний fixture · лише для перевірок' : 'локальний DEMO Backend /api/beta1',
      temporaryAssumption: liveControl || liveReadonly,
      fixture: liveControl ? 'blocked' : liveReadonly ? 'nominal' : null
    }),
    isLiveReadonly: () => liveReadonly,
    isLiveControl: () => liveControl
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
  return {
    adapter, el, context, commands,
    refresh: async () => {
      adapter._snap = await adapter.state();
      return vm.runInContext('refresh()', context);
    }
  };
}

test('LIVE_CONTROL fixture shows blocked operator profile and does not use DEMO', async () => {
  const h = harness('LIVE_CONTROL');
  const snap = loadJson('live-control-blocked.json');
  h.adapter.state = async () => snap;
  await h.refresh();
  assert.equal(h.el('demo-banner').textContent.includes('LIVE_CONTROL'), true);
  assert.equal(h.el('demo-banner').textContent.includes('DEMO'), false);
  assert.equal(h.el('role-badge').textContent, 'ОПЕРАТОР');
  assert.match(h.el('h-ready').textContent, /НЕ ГОТОВО/);
  assert.match(h.el('h-blocks').textContent, /handshake|fixture|Owner|Backend/i);
  assert.match(h.el('h-ack').textContent, /немає/);
  assert.equal(h.el('arm-toggle').disabled, true);
  assert.equal(h.el('btn-start').disabled, true);
  assert.equal(h.el('btn-pause').disabled, true);
  assert.equal(h.el('btn-resume').disabled, true);
  assert.equal(h.el('btn-reset').disabled, true);
  assert.equal(h.el('stop-top').disabled, true);
  assert.equal(h.el('s-toggle').disabled, true);
  assert.equal(h.el('live-control-note').classList.hidden, false);
  assert.equal(h.el('live-lock-note').classList.hidden, true);
  assert.equal(h.commands.length, 0);
  assert.equal(snap.handshake.backend_ready, false);
  assert.equal(snap.handshake.owner_ready, false);
  assert.equal(snap.ack, null);
});

test('LIVE_CONTROL does not treat missing speed or DEMO numbers as motion readiness', async () => {
  const h = harness('LIVE_CONTROL');
  h.adapter.state = async () => loadJson('live-control-blocked.json');
  await h.refresh();
  assert.equal(h.el('h-speed').textContent, 'Невідомо');
  assert.doesNotMatch(h.el('h-ready').textContent, /ГОТОВО ДО РУХУ/);
  const unavailable = harness('LIVE_CONTROL');
  unavailable.adapter.state = async () => loadJson('live-control-unavailable.json');
  await unavailable.refresh();
  assert.match(unavailable.el('h-ready').textContent, /НЕ ГОТОВО/);
  assert.equal(unavailable.el('arm-toggle').disabled, true);
});

test('DEMO and LIVE_READONLY stay on their own banners', async () => {
  const demo = harness('DEMO');
  demo.adapter.state = async () => ({
    transport: 'DEMO', fresh: true, armed: false, phase: 'IDLE',
    telemetry: {data: {}},
    power: {battery: {status: 'UNKNOWN'}, vesc_c: {status: 'IDLE'}, vesc_d: {status: 'IDLE'}}
  });
  await demo.refresh();
  assert.equal(demo.el('demo-banner').textContent, 'DEMO · Backend');
  assert.equal(demo.el('stop-top').disabled, false);

  const live = harness('LIVE_READONLY');
  live.adapter.state = async () => loadJson('live-readonly-nominal.json');
  await live.refresh();
  assert.equal(live.el('demo-banner').textContent.includes('LIVE_READONLY'), true);
  assert.equal(live.el('role-badge').textContent, 'СПОСТЕРІГАЧ');
  assert.equal(live.el('stop-top').disabled, true);
});

test('LIVE_CONTROL adapter blocks commands and rejects DEMO frames', async () => {
  const fixture = loadJson('live-control-blocked.json');
  const posts = [];
  const search = '?profile=LIVE_CONTROL&fixture=blocked';
  const context = vm.createContext({
    window: {location: {search, href: 'http://127.0.0.1/'}},
    location: {search, href: 'http://127.0.0.1/'},
    document: {documentElement: {dataset: {}}, body: {classList: {toggle() {}}}},
    localStorage: {getItem: () => '{}', setItem() {}, removeItem() {}},
    URLSearchParams,
    fetch: async (url, options) => {
      const method = ((options && options.method) || 'GET').toUpperCase();
      if (method !== 'GET') posts.push({url, method});
      if (String(url).includes('live-control-blocked.json')) {
        return {ok: true, json: async () => fixture, headers: {get: () => 'application/json'}};
      }
      if (String(url).includes('/hmi/profile')) {
        return {ok: true, json: async () => ({
          profile: 'LIVE_CONTROL',
          fixture: 'blocked',
          data_source: 'LOCAL_FIXTURE'
        })};
      }
      return {ok: true, status: 200, json: async () => ({transport: 'DEMO', demo: true}), headers: {get: () => 'application/json'}, text: async () => ''};
    }
  });
  vm.runInContext(fs.readFileSync(path.join(__dirname, '../static/profile.js'), 'utf8'), context);
  vm.runInContext(fs.readFileSync(path.join(__dirname, '../static/adapter.js'), 'utf8'), context);
  await context.window.UgvHmiProfile.init();
  assert.equal(context.window.UgvHmiProfile.current().id, 'LIVE_CONTROL');
  const state = await context.window.UgvAdapter.state();
  assert.equal(state.hmi_profile, 'LIVE_CONTROL');
  assert.equal(context.window.UgvAdapter.liveControlHandshake().ready, false);
  await assert.rejects(() => context.window.UgvAdapter.command('STOP'), /live_control_blocked|handshake_required/);
  await assert.rejects(() => context.window.UgvAdapter.command('ARM'), /live_control_blocked|handshake_required/);
  await assert.rejects(() => context.window.UgvAdapter.command('START'), /live_control_blocked|handshake_required/);
  await assert.rejects(() => context.window.UgvAdapter.plan({type: 'GO_TO_DISTANCE', m: 3}), /live_control_blocked|handshake_required/);
  assert.equal(posts.length, 0);

  const demoReject = vm.createContext({
    window: {location: {search: '?profile=LIVE_CONTROL', href: 'http://127.0.0.1/'}},
    location: {search: '?profile=LIVE_CONTROL', href: 'http://127.0.0.1/'},
    document: {documentElement: {dataset: {}}, body: {classList: {toggle() {}}}},
    localStorage: {getItem: () => '{}', setItem() {}, removeItem() {}},
    URLSearchParams,
    fetch: async (url) => {
      if (String(url).includes('/hmi/profile')) {
        return {ok: true, json: async () => ({profile: 'LIVE_CONTROL', data_source: 'BACKEND_LIVE_CONTROL'})};
      }
      if (String(url).includes('/api/beta1/state') || String(url).includes('/api/beta1/telemetry')) {
        return {ok: true, status: 200, json: async () => ({transport: 'DEMO', demo: true, fresh: true}), headers: {get: () => 'application/json'}, text: async () => ''};
      }
      return {ok: true, status: 200, json: async () => ({}), headers: {get: () => 'application/json'}, text: async () => ''};
    }
  });
  vm.runInContext(fs.readFileSync(path.join(__dirname, '../static/profile.js'), 'utf8'), demoReject);
  vm.runInContext(fs.readFileSync(path.join(__dirname, '../static/adapter.js'), 'utf8'), demoReject);
  await demoReject.window.UgvHmiProfile.init();
  await assert.rejects(() => demoReject.window.UgvAdapter.state(), /demo_substitution_forbidden/);
});

test('profile aliases keep LIVE as LIVE_READONLY and CONTROL as LIVE_CONTROL', () => {
  const context = vm.createContext({
    window: {location: {search: '', href: 'http://127.0.0.1/'}},
    document: {documentElement: {dataset: {}}, body: {classList: {toggle() {}}}},
    localStorage: {getItem: () => '{}', setItem() {}},
    URLSearchParams
  });
  vm.runInContext(fs.readFileSync(path.join(__dirname, '../static/profile.js'), 'utf8'), context);
  assert.equal(context.window.UgvHmiProfile.normalizeProfile('LIVE'), 'LIVE_READONLY');
  assert.equal(context.window.UgvHmiProfile.normalizeProfile('LIVE_READONLY'), 'LIVE_READONLY');
  assert.equal(context.window.UgvHmiProfile.normalizeProfile('LIVE_CONTROL'), 'LIVE_CONTROL');
  assert.equal(context.window.UgvHmiProfile.normalizeProfile('live-control'), 'LIVE_CONTROL');
  assert.equal(context.window.UgvHmiProfile.normalizeProfile('DEMO'), 'DEMO');
});
