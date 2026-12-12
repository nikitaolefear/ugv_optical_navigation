'use strict';
const fs = require('fs');
const vm = require('vm');
const source = fs.readFileSync(process.argv[2], 'utf8');

function run(scenario) {
  const calls = [];
  const notice = {textContent: ''};
  const recheck = {hidden: true, dataset: {}, listener: null,
    addEventListener(name, fn) { if (name === 'click') this.listener = fn; }};
  const button = {disabled: false, listener: null,
    addEventListener(name, fn) { if (name === 'click') this.listener = fn; }};
  const document = {
    getElementById(id) {
      if (id === 'pixhawk-disarm') return button;
      if (id === 'disarm-notice') return notice;
      if (id === 'disarm-recheck') return recheck;
      return null;
    }
  };
  const crypto = {randomUUID() { return '11111111-1111-4111-8111-111111111111'; }};
  async function hmiFetch(url, options) {
    calls.push({url, method: (options && options.method) || 'GET', body: options && options.body});
    if (scenario === 'post-fail' && options && options.method === 'POST') throw new Error('network');
    if (scenario === 'get-fail' && (!options || options.method === 'GET')) throw new Error('network');
    if (options && options.method === 'POST') {
      return {ok: true, json: async () => ({delivery_state: 'QUEUED', observation_state: 'UNKNOWN', observation_pending: true})};
    }
    return {ok: true, json: async () => ({delivery_state: 'QUEUED', observation_state: 'UNKNOWN'})};
  }
  const context = {document, crypto, hmiFetch, console};
  vm.createContext(context);
  vm.runInContext(source, context);
  return {button, recheck, notice, calls};
}

async function main() {
  const queued = run('queued');
  await queued.button.listener();
  const queuedPosts = queued.calls.filter(item => item.method === 'POST');
  const queuedGets = queued.calls.filter(item => item.method === 'GET');
  if (queuedPosts.length !== 1 || queuedGets.length !== 1) throw new Error('QUEUED did not POST once and GET once');
  if (!queuedGets[0].url.endsWith(queuedPosts[0] && JSON.parse(queuedPosts[0].body).request_id)) {
    throw new Error('GET did not use the same request id');
  }
  if (!queued.notice.textContent.includes('не підтверджено')) throw new Error('QUEUED was reported as confirmed');
  await queued.recheck.listener();
  if (queued.calls.filter(item => item.method === 'POST').length !== 1) throw new Error('recheck posted DISARM again');

  const postFail = run('post-fail');
  await postFail.button.listener();
  if (!postFail.notice.textContent.includes('UNKNOWN')) throw new Error('POST failure did not stay UNKNOWN');
  await postFail.recheck.listener();
  if (postFail.calls.filter(item => item.method === 'POST').length !== 1) throw new Error('POST failure retried DISARM');

  const getFail = run('get-fail');
  await getFail.button.listener();
  if (!getFail.notice.textContent.includes('UNKNOWN')) throw new Error('GET failure did not stay UNKNOWN');
  await getFail.recheck.listener();
  if (getFail.calls.filter(item => item.method === 'POST').length !== 1) throw new Error('GET failure retried DISARM');

  console.log('DISARM_COMPONENT', 'ok');
  console.log('QUEUED_POSTS', queuedPosts.length);
  console.log('QUEUED_GETS', queuedGets.length);
  console.log('RECHECK_POSTS', queued.calls.filter(item => item.method === 'POST').length);
}

main().catch(error => {
  console.error(error);
  process.exit(1);
});
