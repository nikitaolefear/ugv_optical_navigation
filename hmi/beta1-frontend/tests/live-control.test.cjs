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
    {code: 'fixture', uk: 'Локальний fixture LIVE Control не є handshake Backend/Owner і не дає готовності до руху.'},
    {code: 'protective_channel_unavailable'}
  ];
  if (snap && Array.isArray(snap.block_reasons)) {
    snap.block_reasons.forEach(item => reasons.push({uk: item}));
  }
  return {
    ready: false, motionReady: false, protectiveAvailable: false, independentStopRequired: true,
    reasons, ack: snap && snap.ack && (snap.ack.ok === true || snap.ack.ok === false) ? snap.ack : null
  };
}

function harness(kind, opts) {
  const options = opts || {};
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
    liveControlHandshake: () => options.handshake ? options.handshake(adapter._snap) : blockedHandshake(adapter._snap),
    liveControlCommandAllowed: (action) => typeof options.commandAllowed === 'function' ? options.commandAllowed(action) === true : false,
    protectiveChannelAvailable: () => options.protectiveAvailable === true,
    previewPlan: body => ({mission: body, target_m: body.m || 0, distance_m: 1, direction: 'FORWARD'}),
    command: async (action) => { commands.push(action); return {}; },
    plan: async () => { commands.push('PLAN'); return {}; }
  };
  const profileApi = {
    current: () => ({
      id: liveControl ? 'LIVE_CONTROL' : liveReadonly ? 'LIVE_READONLY' : 'DEMO',
      dataSource: opts?.confirmedObserver ? 'BACKEND_LIVE_CONTROL' : liveControl || liveReadonly ? 'LOCAL_FIXTURE' : 'LOCAL_DEMO_BACKEND',
      confirmedRole: opts?.confirmedObserver ? 'observer' : null,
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

test('LIVE_CONTROL fixture shows no confirmed role and does not use DEMO', async () => {
  const h = harness('LIVE_CONTROL');
  const snap = loadJson('live-control-blocked.json');
  h.adapter.state = async () => snap;
  await h.refresh();
  assert.equal(h.el('demo-banner').textContent.includes('LIVE_CONTROL'), true);
  assert.equal(h.el('demo-banner').textContent.includes('DEMO'), false);
  assert.equal(h.el('role-badge').textContent, 'РОЛЬ НЕ ПІДТВЕРДЖЕНО');
  assert.match(h.el('h-ready').textContent, /НЕ ГОТОВО/);
  assert.match(h.el('h-blocks').textContent, /Локальні тестові дані/);
  assert.doesNotMatch(h.el('h-blocks').textContent, /protective_channel_unavailable/);
  assert.match(h.el('h-block-raw').textContent, /protective_channel_unavailable/);
  assert.match(h.el('h-ack').textContent, /немає/);
  assert.equal(h.el('arm-toggle').disabled, true);
  assert.equal(h.el('btn-start').disabled, true);
  assert.equal(h.el('btn-pause').disabled, true);
  assert.equal(h.el('btn-resume').disabled, true);
  assert.equal(h.el('btn-reset').disabled, true);
  assert.equal(h.el('stop-top').disabled, true);
  assert.equal(h.el('s-toggle').disabled, true);
  assert.equal(h.el('live-control-note').classList.hidden, false);
  assert.doesNotMatch(h.el('live-control-note').textContent, /незалежна аварійна зупинка/);
  assert.equal(h.el('live-control-estop-note').classList.hidden, false);
  assert.equal(h.el('live-lock-note').classList.hidden, true);
  assert.equal(h.commands.length, 0);
  assert.equal(snap.handshake.backend_ready, false);
  assert.equal(snap.handshake.owner_ready, false);
  assert.equal(snap.motion_ready, false);
  assert.equal(snap.protective_command_available, false);
  assert.equal(snap.ack, null);
  assert.doesNotMatch(h.el('h-ack').textContent, /OK/);
});

test('LIVE_CONTROL shows a confirmed observer and keeps read-only telemetry separate', async () => {
  const h = harness('LIVE_CONTROL', {confirmedObserver: true});
  const snap = loadJson('live-control-blocked.json');
  snap.deployment = {...snap.deployment, readonly: true, telemetry_source: 'LIVE_READONLY'};
  h.adapter.state = async () => snap;
  await h.refresh();
  assert.equal(h.el('role-badge').textContent, 'СПОСТЕРІГАЧ');
  assert.match(h.el('source-badge').textContent, /LIVE_READONLY/);
  assert.match(h.el('demo-banner').textContent, /LIVE_CONTROL/);
  assert.equal(h.el('btn-start').disabled, true);
  assert.equal(h.el('stop-top').disabled, true);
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
  await assert.rejects(() => context.window.UgvAdapter.command('STOP'), /protective_channel_unavailable|live_control_blocked/);
  await assert.rejects(() => context.window.UgvAdapter.command('DISARM'), /protective_channel_unavailable|live_control_blocked/);
  await assert.rejects(() => context.window.UgvAdapter.command('ARM'), /live_control_blocked|physical_admission_unavailable|handshake_required/);
  await assert.rejects(() => context.window.UgvAdapter.command('START'), /live_control_blocked|physical_admission_unavailable|handshake_required/);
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

test('LIVE_CONTROL enables STOP and DISARM when protective channel is available without motion_ready', async () => {
  const h = harness('LIVE_CONTROL', {
    protectiveAvailable: true,
    handshake: () => ({
      ready: false, motionReady: false, protectiveAvailable: true, independentStopRequired: false,
      reasons: [{uk: 'motion_ready не підтверджено. Команди руху лишаються заблокованими.'}],
      ack: null
    }),
    commandAllowed: (action) => action === 'STOP' || action === 'DISARM'
  });
  h.adapter.state = async () => Object.assign(loadJson('live-control-blocked.json'), {
    armed: true,
    motion_ready: false,
    protective_command_available: true,
    command_permissions: {
      STOP: {allowed: true, reason: null},
      DISARM: {allowed: true, reason: null},
      ARM: {allowed: false, reason: 'physical_admission_unavailable'},
      START: {allowed: false, reason: 'physical_admission_unavailable'}
    }
  });
  await h.refresh();
  assert.match(h.el('h-ready').textContent, /НЕ ГОТОВО/);
  assert.equal(h.el('stop-top').disabled, false);
  assert.equal(h.el('arm-toggle').disabled, false);
  assert.equal(h.el('btn-start').disabled, true);
  assert.equal(h.el('s-toggle').disabled, true);
  assert.equal(h.el('live-control-estop-note').classList.hidden, true);
  assert.match(h.el('h-ready-sub').textContent, /Захисний канал доступний/);
  assert.doesNotMatch(h.el('h-ack').textContent, /OK/);
});

test('STOP and DISARM follow protective channel, not motion_ready', async () => {
  const posts = [];
  const backend = {
    transport: 'LIVE_CONTROL',
    fresh: true,
    motion_ready: false,
    protective_command_available: true,
    handshake: {backend_ready: true, owner_ready: false},
    command_permissions: {
      STOP: {allowed: true, reason: null},
      DISARM: {allowed: true, reason: null},
      ARM: {allowed: false, reason: 'physical_admission_unavailable'},
      START: {allowed: false, reason: 'physical_admission_unavailable'}
    },
    deployment: {live_control_ready: false, commands_blocked: true},
    ack: null,
    pending: null
  };
  const context = vm.createContext({
    window: {location: {search: '?profile=LIVE_CONTROL', href: 'http://127.0.0.1/'}},
    location: {search: '?profile=LIVE_CONTROL', href: 'http://127.0.0.1/'},
    document: {documentElement: {dataset: {}}, body: {classList: {toggle() {}}}},
    localStorage: {getItem: () => '{}', setItem() {}, removeItem() {}},
    URLSearchParams,
    fetch: async (url, options) => {
      const method = ((options && options.method) || 'GET').toUpperCase();
      if (method !== 'GET') posts.push({url, method, body: options && options.body});
      if (String(url).includes('/hmi/profile')) {
        return {ok: true, json: async () => ({profile: 'LIVE_CONTROL', data_source: 'BACKEND_LIVE_CONTROL'})};
      }
      if (String(url).includes('/api/beta1/state') || String(url).includes('/api/beta1/telemetry')) {
        return {ok: true, status: 200, json: async () => backend, headers: {get: () => 'application/json'}, text: async () => ''};
      }
      if (String(url).includes('/api/beta1/commands')) {
        return {ok: true, status: 202, json: async () => ({id: 'p1', action: 'STOP', ack: null, delivered: true}), headers: {get: () => 'application/json'}, text: async () => ''};
      }
      return {ok: true, status: 200, json: async () => ({}), headers: {get: () => 'application/json'}, text: async () => ''};
    }
  });
  vm.runInContext(fs.readFileSync(path.join(__dirname, '../static/profile.js'), 'utf8'), context);
  vm.runInContext(fs.readFileSync(path.join(__dirname, '../static/adapter.js'), 'utf8'), context);
  await context.window.UgvHmiProfile.init();
  await context.window.UgvAdapter.state();
  assert.equal(context.window.UgvAdapter.liveControlHandshake().motionReady, false);
  assert.equal(context.window.UgvAdapter.protectiveChannelAvailable(), true);
  assert.equal(context.window.UgvAdapter.liveControlCommandAllowed('STOP'), true);
  assert.equal(context.window.UgvAdapter.liveControlCommandAllowed('DISARM'), true);
  assert.equal(context.window.UgvAdapter.liveControlCommandAllowed('ARM'), false);
  assert.equal(context.window.UgvAdapter.liveControlCommandAllowed('START'), false);
  await context.window.UgvAdapter.command('STOP');
  await context.window.UgvAdapter.command('DISARM');
  await assert.rejects(() => context.window.UgvAdapter.command('ARM'), /physical_admission_unavailable|live_control_blocked/);
  assert.equal(posts.length, 2);
  assert.equal(context.window.UgvAdapter.confirmedAck({ok: true, action: 'STOP'}).ok, true);
  assert.equal(context.window.UgvAdapter.confirmedAck(null), null);
  assert.equal(context.window.UgvAdapter.confirmedAck({id: 'x'}), null);
  backend.command_permissions.STOP = {allowed: false, reason: 'backend_refusal'};
  delete backend.command_permissions.DISARM;
  for (const action of ['PAUSE', 'CANCEL', 'APPLY', 'SERVICE_ON', 'SERVICE_OFF']) {
    backend.command_permissions[action] = {allowed: true};
  }
  await context.window.UgvAdapter.state();
  assert.equal(context.window.UgvAdapter.liveControlCommandAllowed('STOP'), false);
  assert.equal(context.window.UgvAdapter.liveControlCommandAllowed('DISARM'), false);
  await assert.rejects(() => context.window.UgvAdapter.command('STOP'), /backend_refusal/);
  for (const action of ['PAUSE', 'CANCEL', 'APPLY', 'SERVICE_ON', 'SERVICE_OFF']) {
    assert.equal(context.window.UgvAdapter.liveControlCommandAllowed(action), true);
  }
  assert.equal(posts.length, 2);
});

test('current Cursor №2 contract keeps STOP and DISARM fail-closed', async () => {
  const posts = [];
  const backend = {
    transport: 'LIVE_CONTROL',
    fresh: true,
    motion_ready: false,
    protective_command_available: false,
    handshake: {backend_ready: true, owner_ready: false},
    command_permissions: {
      STOP: {allowed: false, reason: 'protective_channel_unavailable'},
      DISARM: {allowed: false, reason: 'protective_channel_unavailable'},
      ARM: {allowed: false, reason: 'physical_admission_unavailable'},
      START: {allowed: false, reason: 'physical_admission_unavailable'}
    },
    deployment: {live_control_ready: false, commands_blocked: true},
    ack: null
  };
  const context = vm.createContext({
    window: {location: {search: '?profile=LIVE_CONTROL', href: 'http://127.0.0.1/'}},
    location: {search: '?profile=LIVE_CONTROL', href: 'http://127.0.0.1/'},
    document: {documentElement: {dataset: {}}, body: {classList: {toggle() {}}}},
    localStorage: {getItem: () => '{}', setItem() {}, removeItem() {}},
    URLSearchParams,
    fetch: async (url, options) => {
      const method = ((options && options.method) || 'GET').toUpperCase();
      if (method !== 'GET') posts.push({url, method});
      if (String(url).includes('/hmi/profile')) {
        return {ok: true, json: async () => ({profile: 'LIVE_CONTROL', data_source: 'BACKEND_LIVE_CONTROL'})};
      }
      if (String(url).includes('/api/beta1/state') || String(url).includes('/api/beta1/telemetry')) {
        return {ok: true, status: 200, json: async () => backend, headers: {get: () => 'application/json'}, text: async () => ''};
      }
      return {ok: false, status: 503, json: async () => ({
        error: {code: 'protective_channel_unavailable'},
        independent_stop_required: true,
        ack: null,
        delivered: false
      }), headers: {get: () => 'application/json'}, text: async () => ''};
    }
  });
  vm.runInContext(fs.readFileSync(path.join(__dirname, '../static/profile.js'), 'utf8'), context);
  vm.runInContext(fs.readFileSync(path.join(__dirname, '../static/adapter.js'), 'utf8'), context);
  await context.window.UgvHmiProfile.init();
  await context.window.UgvAdapter.state();
  assert.equal(context.window.UgvAdapter.liveControlHandshake().motionReady, false);
  assert.equal(context.window.UgvAdapter.protectiveChannelAvailable(), false);
  assert.equal(context.window.UgvAdapter.liveControlCommandAllowed('STOP'), false);
  assert.equal(context.window.UgvAdapter.liveControlCommandAllowed('DISARM'), false);
  assert.equal(context.window.UgvAdapter.liveControlCommandAllowed('ARM'), false);
  await assert.rejects(() => context.window.UgvAdapter.command('STOP'), /protective_channel_unavailable/);
  await assert.rejects(() => context.window.UgvAdapter.command('DISARM'), /protective_channel_unavailable/);
  await assert.rejects(() => context.window.UgvAdapter.command('START'), /physical_admission_unavailable/);
  assert.equal(posts.length, 0);
  assert.equal(context.window.UgvAdapter.confirmedAck(backend.ack), null);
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
