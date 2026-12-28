'use strict';
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

function backendState() {
  return {
    transport: 'LIVE_READONLY',
    fresh: true,
    armed: false,
    stop: true,
    stop_source: 'physical_owner',
    confirmed_brake: 'APPLY',
    pwm_us: 999,
    telemetry: {data: {pixhawk: {mode: 4, ekf3: true}}},
    power: {battery: {status: 'OK', voltage_v: 63.25}}
  };
}

function loadAdapter(live, fixtures) {
  const fixture = JSON.parse(fs.readFileSync(path.join(__dirname, '../fixtures/live-readonly-nominal.json'), 'utf8'));
  const posts = [];
  const gets = [];
  const search = live
    ? (fixtures ? '?profile=LIVE_READONLY&fixture=nominal' : '?profile=LIVE_READONLY')
    : '';
  const context = vm.createContext({
    window: {location: {search, href: 'http://127.0.0.1/'}},
    location: {search, href: 'http://127.0.0.1/'},
    document: {documentElement: {dataset: {}}, body: {classList: {toggle() {}}}},
    localStorage: {getItem: () => '{}', setItem() {}, removeItem() {}},
    URLSearchParams,
    fetch: async (url, options) => {
      const method = ((options && options.method) || 'GET').toUpperCase();
      if (method !== 'GET') posts.push({url, method});
      else gets.push(String(url));
      if (String(url).includes('live-readonly-nominal.json')) {
        return {ok: true, json: async () => fixture, headers: {get: () => 'application/json'}};
      }
      if (String(url).includes('/hmi/profile')) {
        return {ok: true, json: async () => ({
          profile: live ? 'LIVE_READONLY' : 'DEMO',
          data_source: live ? (fixtures ? 'LOCAL_FIXTURE' : 'BACKEND_LIVE_READONLY') : 'LOCAL_DEMO_BACKEND'
        })};
      }
      if (String(url).includes('/api/beta1/state') || String(url).includes('/api/beta1/telemetry')) {
        return {ok: true, status: 200, json: async () => (live ? backendState() : {transport: 'DEMO', fresh: true}), headers: {get: () => 'application/json'}, text: async () => ''};
      }
      if (!live && String(url).includes('/api/beta1/commands') && context.commandError) {
        const code = context.commandError;
        return {ok: false, status: 409, json: async () => ({error: {code}}), headers: {get: () => 'application/json'}, text: async () => ''};
      }
      return {ok: true, status: 200, json: async () => ({transport: 'DEMO', fresh: true}), headers: {get: () => 'application/json'}, text: async () => ''};
    }
  });
  vm.runInContext(fs.readFileSync(path.join(__dirname, '../static/profile.js'), 'utf8'), context);
  vm.runInContext(fs.readFileSync(path.join(__dirname, '../static/adapter.js'), 'utf8'), context);
  return {adapter: context.window.UgvAdapter, profile: context.window.UgvHmiProfile, posts, gets, context};
}

test('LIVE_READONLY adapter reads Backend and blocks STOP/ARM/START', async () => {
  const h = loadAdapter(true, false);
  await h.profile.init();
  const state = await h.adapter.state();
  assert.equal(state.transport, 'LIVE_READONLY');
  assert.equal(state.power.battery.voltage_v, 63.25);
  assert.equal(state.stop, true);
  assert.equal(h.gets.some(url => url.includes('/api/beta1/state')), true);
  assert.equal(h.gets.some(url => url.includes('live-readonly-nominal.json')), false);
  await assert.rejects(() => h.adapter.command('STOP'), /readonly/);
  await assert.rejects(() => h.adapter.command('ARM'), /readonly/);
  await assert.rejects(() => h.adapter.command('START'), /readonly/);
  await assert.rejects(() => h.adapter.command('RESET'), /readonly/);
  await assert.rejects(() => h.adapter.command('RELEASE'), /readonly/);
  assert.equal(h.posts.length, 0);
});

test('LIVE_READONLY fixture mode stays local and still blocks commands', async () => {
  const h = loadAdapter(true, true);
  await h.profile.init();
  const state = await h.adapter.state();
  assert.equal(state.transport, 'LIVE_READONLY');
  assert.equal(state.power.battery.voltage_v, 47.18);
  await assert.rejects(() => h.adapter.command('STOP'), /readonly/);
  assert.equal(h.posts.length, 0);
});

test('Backend LIVE_READONLY transport upgrades a default DEMO Frontend and still blocks STOP', async () => {
  const posts = [];
  const context = vm.createContext({
    window: {location: {search: '', href: 'http://127.0.0.1/'}},
    location: {search: '', href: 'http://127.0.0.1/'},
    document: {documentElement: {dataset: {}}, body: {classList: {toggle() {}}}},
    localStorage: {getItem: () => '{}', setItem() {}, removeItem() {}},
    URLSearchParams,
    fetch: async (url, options) => {
      const method = ((options && options.method) || 'GET').toUpperCase();
      if (method !== 'GET') posts.push({url, method});
      if (String(url).includes('/hmi/profile')) {
        return {ok: true, json: async () => ({profile: 'DEMO', data_source: 'LOCAL_DEMO_BACKEND'})};
      }
      if (String(url).includes('/api/beta1/state') || String(url).includes('/api/beta1/telemetry')) {
        return {ok: true, status: 200, json: async () => backendState(), headers: {get: () => 'application/json'}, text: async () => ''};
      }
      return {ok: true, status: 200, json: async () => ({}), headers: {get: () => 'application/json'}, text: async () => ''};
    }
  });
  vm.runInContext(fs.readFileSync(path.join(__dirname, '../static/profile.js'), 'utf8'), context);
  vm.runInContext(fs.readFileSync(path.join(__dirname, '../static/adapter.js'), 'utf8'), context);
  await context.window.UgvHmiProfile.init();
  assert.equal(context.window.UgvHmiProfile.current().id, 'DEMO');
  const state = await context.window.UgvAdapter.state();
  assert.equal(state.transport, 'LIVE_READONLY');
  assert.equal(context.window.UgvAdapter.isLiveReadonly(), true);
  assert.equal(context.window.UgvHmiProfile.current().id, 'LIVE_READONLY');
  await assert.rejects(() => context.window.UgvAdapter.command('STOP'), /readonly/);
  assert.equal(posts.length, 0);
});

test('DEMO adapter still posts commands', async () => {
  const h = loadAdapter(false, false);
  await h.profile.init();
  await h.adapter.command('STOP');
  assert.equal(h.posts.length, 1);
  assert.match(h.posts[0].url, /\/api\/beta1\/commands/);
});

test('DEMO adapter maps stop_latched 409 to the RESET reason', async () => {
  const h = loadAdapter(false, false);
  await h.profile.init();
  h.context.commandError = 'stop_latched';
  await assert.rejects(() => h.adapter.command('SERVICE_ON'), /stop_latched/);
  try {
    await h.adapter.command('SERVICE_ON');
  } catch (err) {
    assert.match(h.adapter.errorText(err), /STOP активний/);
    assert.match(h.adapter.errorText(err), /RESET/);
    assert.doesNotMatch(h.adapter.errorText(err), /^Команду відхилено$/);
  }
});
