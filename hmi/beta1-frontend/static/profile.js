'use strict';

window.UgvHmiProfile = (() => {
  const FIXTURES = ['nominal', 'unknown', 'stale', 'fault', 'unavailable'];
  const CATALOG = {
    DEMO: {
      id: 'DEMO',
      role: 'operator',
      roleUk: 'ОПЕРАТОР',
      dataSource: 'LOCAL_DEMO_BACKEND',
      dataSourceUk: 'локальний DEMO Backend /api/beta1',
      commandsAllowed: true,
      bannerUk: 'DEMO · локальна симуляція',
      temporaryAssumption: false
    },
    LIVE_READONLY: {
      id: 'LIVE_READONLY',
      role: 'observer',
      roleUk: 'СПОСТЕРІГАЧ',
      dataSource: 'BACKEND_LIVE_READONLY',
      dataSourceUk: 'фізичне live-джерело · Owner через Backend /api/beta1',
      commandsAllowed: false,
      bannerUk: 'LIVE_READONLY · лише перегляд · команди заблоковано',
      temporaryAssumption: false
    }
  };

  let currentId = 'DEMO';
  let fixtureName = 'nominal';
  let serverHint = null;

  function normalizeProfile(value) {
    const raw = String(value || '').trim().toUpperCase().replace(/-/g, '_');
    if (raw === 'LIVE_READONLY' || raw === 'LIVE' || raw === 'READONLY') return 'LIVE_READONLY';
    return 'DEMO';
  }

  function normalizeFixture(value) {
    const raw = String(value || '').trim().toLowerCase();
    return FIXTURES.includes(raw) ? raw : 'nominal';
  }

  function query() {
    try {
      return new URLSearchParams(window.location.search || '');
    } catch (_) {
      return new URLSearchParams();
    }
  }

  function persist(id, fixture) {
    try {
      const ui = JSON.parse(localStorage.getItem('ugv-beta1-ui') || '{}');
      ui.hmiProfile = id;
      ui.hmiFixture = fixture;
      localStorage.setItem('ugv-beta1-ui', JSON.stringify(ui));
    } catch (_) {}
  }

  function stored() {
    try {
      return JSON.parse(localStorage.getItem('ugv-beta1-ui') || '{}');
    } catch (_) {
      return {};
    }
  }

  function apply(id, fixture, save) {
    currentId = normalizeProfile(id);
    fixtureName = currentId === 'LIVE_READONLY' ? normalizeFixture(fixture) : 'nominal';
    if (save) persist(currentId, fixtureName);
    if (typeof document !== 'undefined') {
      if (document.documentElement) document.documentElement.dataset.hmiProfile = currentId;
      if (document.body && document.body.classList) {
        document.body.classList.toggle('profile-live-readonly', currentId === 'LIVE_READONLY');
        document.body.classList.toggle('profile-demo', currentId === 'DEMO');
      }
    }
    return current();
  }

  async function readServerHint() {
    try {
      const response = await fetch('/hmi/profile', {cache: 'no-store'});
      if (!response.ok) return null;
      return await response.json();
    } catch (_) {
      return null;
    }
  }

  async function init() {
    serverHint = await readServerHint();
    const q = query();
    const saved = stored();
    const fromQuery = q.get('profile');
    const fromServer = serverHint && serverHint.profile;
    const id = fromQuery || fromServer || saved.hmiProfile || 'DEMO';
    const fixture = q.get('fixture') || (serverHint && serverHint.fixture) || saved.hmiFixture || 'nominal';
    return apply(id, fixture, false);
  }

  function fixturesEnabled() {
    return currentId === 'LIVE_READONLY' && serverHint && serverHint.data_source === 'LOCAL_FIXTURE';
  }

  function current() {
    const base = Object.assign({}, CATALOG[currentId] || CATALOG.DEMO);
    if (fixturesEnabled()) {
      base.dataSource = 'LOCAL_FIXTURE';
      base.dataSourceUk = 'локальний fixture · лише для перевірок';
      base.temporaryAssumption = true;
    }
    return Object.assign(base, {
      fixture: fixturesEnabled() ? fixtureName : null,
      serverProfile: serverHint && serverHint.profile ? serverHint.profile : null,
      adapterReady: currentId === 'LIVE_READONLY' && !fixturesEnabled(),
      cursor2Adapter: currentId === 'LIVE_READONLY'
        ? (fixturesEnabled() ? 'LOCAL_FIXTURE' : 'READY')
        : 'DEMO'
    });
  }

  function isLiveReadonly() {
    return currentId === 'LIVE_READONLY';
  }

  function adoptBackendTransport(transport) {
    if (normalizeProfile(transport) === 'LIVE_READONLY' && currentId !== 'LIVE_READONLY') {
      apply('LIVE_READONLY', fixtureName, false);
    }
    return current();
  }

  function commandsAllowed() {
    return current().commandsAllowed === true;
  }

  function setProfile(id, fixture) {
    const next = apply(id, fixture || fixtureName, true);
    const url = new URL(window.location.href);
    url.searchParams.set('profile', next.id);
    if (next.id === 'LIVE_READONLY' && fixturesEnabled()) url.searchParams.set('fixture', next.fixture);
    else url.searchParams.delete('fixture');
    window.location.assign(url.toString());
    return next;
  }

  return {
    FIXTURES, init, current, isLiveReadonly, commandsAllowed, setProfile,
    normalizeProfile, normalizeFixture, adoptBackendTransport
  };
})();
