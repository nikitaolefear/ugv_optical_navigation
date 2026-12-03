'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

const [before, after, recovered] = JSON.parse(fs.readFileSync(0, 'utf8'));
const script = fs.readFileSync(process.argv[2], 'utf8');
const flush = () => new Promise((resolve) => setImmediate(resolve));

async function exercise(reconnectFirst) {
  const elements = new Map();
  const events = {};
  const pending = [];
  const timers = [];
  const calls = [];
  let snapshot = before;
  let currentPermit = true;
  let requestCount = 0;
  let holdPollBody = false;
  let finishOldPoll;
  function node() {
    return {dataset: {}, handlers: {}, setAttribute() {}, removeAttribute() {}, appendChild() {}, insertBefore() {},
      addEventListener(event, listener) { this.handlers[event] = listener; }};
  }
  const document = {
    head: node(), createElement: node, addEventListener() {}, hidden: false,
    getElementById(id) {
      if (!elements.has(id)) elements.set(id, node());
      return elements.get(id);
    }
  };
  function response(status, body) {
    return {ok: status < 400, status, json: async () => body};
  }
  async function hmiFetch(url, options) {
    const action = url.split('/').at(-1);
    calls.push(action);
    if (action === 'status') {
      const body = snapshot;
      if (holdPollBody) {
        holdPollBody = false;
        return {ok: true, status: 200, json: () => new Promise((resolve) => {
          finishOldPoll = () => resolve(body);
        })};
      }
      return response(200, body);
    }
    const {request_id} = JSON.parse(options.body);
    if (action === 'keep') {
      return response(currentPermit ? 202 : 409, {});
    }
    const accepted = response(202, {request_id, state: 'REQUESTED', mode: 'WEB_MANUAL'});
    if (action === 'apply') {
      currentPermit = false;
      return accepted;
    }
    return new Promise((resolve) => pending.push(() => resolve(accepted)));
  }
  vm.runInNewContext(script, {
    document, hmiFetch, AbortSignal, crypto: {randomUUID: () => String(++requestCount)},
    window: {
      addEventListener(event, listener) { events[event] = listener; },
      setTimeout(fn, ms) { timers.push({fn, ms}); }
    }
  });
  await flush();
  const click = (action) => elements.get('brake-' + action).handlers.click();
  const status = () => elements.get('brake-status').textContent;
  const count = (action) => calls.filter((item) => item === action).length;

  const oldCommand = click('release');
  assert.equal(count('release'), 1);
  holdPollBody = true;
  timers.shift().fn();
  await flush();
  assert.equal(typeof finishOldPoll, 'function');
  snapshot = after;
  currentPermit = false;
  if (reconnectFirst) {
    events.offline();
    events.online();
    await flush();
  }
  pending.shift()();
  await oldCommand;
  assert.match(status(), /Застаріла відповідь/);
  assert.equal(count('keep'), reconnectFirst ? 0 : 1);
  events.online();
  await flush();
  finishOldPoll();
  await flush();
  assert.equal(elements.get('brake-release').disabled, true);
  assert.equal(elements.get('brake-apply').disabled, false);
  await click('apply');
  assert.equal(currentPermit, false);
  assert.equal(count('apply'), 1);

  snapshot = recovered;
  events.pageshow();
  events.online();
  await flush();
  assert.equal(count('release'), 1);
  assert.equal(count('keep'), reconnectFirst ? 0 : 1);
  assert.equal(elements.get('brake-release').disabled, false);
  const authorized = click('release');
  currentPermit = true;
  pending.shift()();
  await authorized;
  assert.equal(count('release'), 2);
  assert.equal(count('keep'), reconnectFirst ? 1 : 2);
  assert.match(status(), /Запит прийнято/);
  await click('apply');
  for (const {fn, ms} of timers) {
    if (ms === 85) await fn();
  }
  assert.equal(currentPermit, false);
  assert.equal(count('keep'), reconnectFirst ? 1 : 2);
}

(async () => {
  await exercise(true);
  await exercise(false);
  console.log('Staged HMI rejected old poll/RELEASE replies and required a fresh explicit action');
})().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
