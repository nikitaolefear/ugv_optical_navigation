'use strict';
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

function loadAdapter(live) {
  const fixture = JSON.parse(fs.readFileSync(path.join(__dirname, '../fixtures/live-readonly-nominal.json'), 'utf8'));
  const posts = [];
  const context = vm.createContext({
    window: {location: {search: live ? '?profile=LIVE_READONLY&fixture=nominal' : '', href: 'http://127.0.0.1/'}},
    location: {search: live ? '?profile=LIVE_READONLY&fixture=nominal' : '', href: 'http://127.0.0.1/'},
    document: {documentElement: {dataset: {}}, body: {classList: {toggle() {}}}},
    localStorage: {getItem: () => '{}', setItem() {}, removeItem() {}},
    URLSearchParams,
    fetch: async (url, options) => {
      const method = ((options && options.method) || 'GET').toUpperCase();
      if (method !== 'GET') posts.push({url, method});
      if (String(url).includes('live-readonly-nominal.json')) {
        return {ok: true, json: async () => fixture, headers: {get: () => 'application/json'}};
      }
      if (String(url).includes('/hmi/profile')) {
        return {ok: true, json: async () => ({profile: live ? 'LIVE_READONLY' : 'DEMO'})};
      }
      return {ok: true, status: 200, json: async () => ({transport: 'DEMO', fresh: true}), headers: {get: () => 'application/json'}, text: async () => ''};
    }
  });
  vm.runInContext(fs.readFileSync(path.join(__dirname, '../static/profile.js'), 'utf8'), context);
  vm.runInContext(fs.readFileSync(path.join(__dirname, '../static/adapter.js'), 'utf8'), context);
  return {adapter: context.window.UgvAdapter, profile: context.window.UgvHmiProfile, posts, context};
}

test('LIVE_READONLY adapter reads fixture and blocks STOP/ARM/START', async () => {
  const h = loadAdapter(true);
  h.context.window.location = {search: '?profile=LIVE_READONLY&fixture=nominal', href: 'http://127.0.0.1/'};
  h.context.location = h.context.window.location;
  await h.profile.init();
  const state = await h.adapter.state();
  assert.equal(state.transport, 'LIVE_READONLY');
  assert.equal(state.telemetry.data.pixhawk.mode, 'HOLD');
  assert.equal(state.power.battery.voltage_v, 47.18);
  await assert.rejects(() => h.adapter.command('STOP'), /live_readonly/);
  await assert.rejects(() => h.adapter.command('ARM'), /live_readonly/);
  await assert.rejects(() => h.adapter.command('START'), /live_readonly/);
  await assert.rejects(() => h.adapter.command('RESET'), /live_readonly/);
  await assert.rejects(() => h.adapter.command('RELEASE'), /live_readonly/);
  assert.equal(h.posts.length, 0);
});

test('DEMO adapter still posts commands', async () => {
  const h = loadAdapter(false);
  h.context.window.location = {search: '', href: 'http://127.0.0.1/'};
  await h.profile.init();
  await h.adapter.command('STOP');
  assert.equal(h.posts.length, 1);
  assert.match(h.posts[0].url, /\/api\/beta1\/commands/);
});
