'use strict';

window.UgvAdapter = (() => {
  const TOKEN_KEY = 'ugv-beta1-operator-token';
  const PHYSICAL_COMMANDS = [
    'RESET', 'ARM', 'DISARM', 'RELEASE', 'APPLY', 'START', 'PAUSE', 'RESUME',
    'CANCEL', 'STOP', 'SERVICE_ON', 'SERVICE_OFF', 'PWM', 'POSITION', 'NUDGE'
  ];
  let mode = 'API_DOWN';
  let lastError = '';
  let lastState = null;

  function token() { return localStorage.getItem(TOKEN_KEY) || ''; }
  function setToken(value) {
    if (value) localStorage.setItem(TOKEN_KEY, value);
    else localStorage.removeItem(TOKEN_KEY);
  }

  function profileApi() {
    if (typeof UgvHmiProfile !== 'undefined') return UgvHmiProfile;
    return window.UgvHmiProfile || null;
  }
  function hmi() {
    const apiProfile = profileApi();
    return apiProfile ? apiProfile.current() : {
      id: 'DEMO', role: 'operator', commandsAllowed: true, dataSource: 'LOCAL_DEMO_BACKEND'
    };
  }
  function backendLooksLive(data) {
    return !!(data && (data.transport === 'LIVE_READONLY' || data.hmi_profile === 'LIVE_READONLY' ||
      (data.deployment && data.deployment.readonly === true && data.transport === 'LIVE_READONLY')));
  }
  function adoptLive(data) {
    if (!backendLooksLive(data)) return;
    const apiProfile = profileApi();
    if (apiProfile && typeof apiProfile.adoptBackendTransport === 'function') {
      apiProfile.adoptBackendTransport('LIVE_READONLY');
    }
  }
  function isLiveReadonly() {
    const apiProfile = profileApi();
    if (apiProfile && apiProfile.isLiveReadonly()) return true;
    return backendLooksLive(lastState);
  }
  function useLocalFixtures() {
    return isLiveReadonly() && hmi().dataSource === 'LOCAL_FIXTURE';
  }

  const ERROR_UK = {
    forbidden: 'Немає доступу для ролі оператора.',
    blocked: 'Команду відхилено через поточний стан.',
    stop_latched: 'STOP активний. SERVICE, RELEASE і рух заблоковано. Спочатку підтвердіть RESET. ARM, RELEASE і START автоматично не виконуються.',
    reset_blocked: 'RESET доступний лише в DEMO після підтвердженого STOP, DISARMED, APPLY і безпечного спокою.',
    backend_unavailable: 'Немає зв’язку з локальним API /api/beta1.',
    too_large: 'Запит завеликий.',
    invalid: 'Некоректні дані.',
    no_profile: 'Немає карти коридору.',
    cycle_count: 'Кількість циклів має бути цілим числом від 1 до 20.',
    cycle_home_required: 'Цикл дозволено лише з HOME за підтвердженого спокою і APPLY, без STOP.',
    cycle_unavailable: 'Багатоциклова місія доступна лише в ізольованому DEMO.',
    live_readonly: 'LIVE_READONLY: фізичні команди заблоковано. Показано лише стан.',
    readonly: 'LIVE_READONLY: команди, включно зі STOP, заблоковано профілем.',
    unauthorized: 'Потрібна автентифікація. Обхід cookie чи токена заборонений.',
    demo_substitution_forbidden: 'LIVE_READONLY відхилив DEMO-кадр. Симуляційні значення не підставляються.',
    fixture_unavailable: 'Локальний fixture LIVE_READONLY недоступний.',
    http_401: 'Потрібен операторський токен.',
    http_403: 'Немає доступу для ролі оператора.',
    http_404: 'Запис не знайдено.',
    http_409: 'Команду відхилено через поточний стан.',
    http_503: 'API недоступний. LIVE не підставляється.'
  };

  function fail(code, status) {
    const err = new Error(code);
    err.status = status;
    err.payload = {error: {code}};
    return err;
  }

  function errorText(err) {
    const code = err && err.message;
    if (code && ERROR_UK[code]) return ERROR_UK[code];
    if (err && err.status && ERROR_UK['http_' + err.status]) return ERROR_UK['http_' + err.status];
    return code ? ('Помилка: ' + code) : 'Невідома помилка';
  }

  function rejectIfReadonly(action) {
    if (!isLiveReadonly()) return;
    const err = fail('readonly', 409);
    err.action = action || '';
    throw err;
  }

  function looksLikeDemoFrame(data) {
    if (!data || typeof data !== 'object') return false;
    if (data.transport === 'DEMO' || data.demo === true) return true;
    const sources = (data.telemetry && data.telemetry.data) || data.data || {};
    return Object.values(sources).some(item => item && (item.demo === true || item.source === 'DEMO'));
  }

  function normalizeLiveState(data) {
    if (looksLikeDemoFrame(data)) throw fail('demo_substitution_forbidden', 503);
    const state = Object.assign({}, data);
    state.transport = 'LIVE_READONLY';
    state.cycle_supported = false;
    state.hmi_profile = 'LIVE_READONLY';
    state.data_source = hmi().dataSource;
    state.temporary_assumption = data.temporary_assumption === true;
    return state;
  }

  async function loadFixture() {
    const name = (hmi().fixture || 'nominal');
    let response;
    try {
      response = await fetch('fixtures/live-readonly-' + name + '.json', {cache: 'no-store'});
    } catch (_) {
      mode = 'FIXTURE_DOWN';
      lastError = 'Локальний fixture LIVE_READONLY недоступний.';
      throw fail('fixture_unavailable', 503);
    }
    if (!response.ok) {
      mode = 'FIXTURE_DOWN';
      lastError = 'Локальний fixture LIVE_READONLY недоступний.';
      throw fail('fixture_unavailable', 503);
    }
    const data = await response.json();
    lastState = normalizeLiveState(data);
    mode = 'LIVE_READONLY';
    lastError = '';
    return lastState;
  }

  async function api(path, options) {
    const method = ((options && options.method) || 'GET').toUpperCase();
    if (isLiveReadonly() && method !== 'GET') rejectIfReadonly(path);
    if (useLocalFixtures()) {
      if (path === '/state' || path === '/telemetry') return loadFixture();
      if (path.indexOf('/missions') === 0) return [];
      if (path.indexOf('/logs/') === 0) return [];
      rejectIfReadonly(path);
    }
    const headers = Object.assign({'Accept': 'application/json'}, options && options.headers || {});
    const t = token();
    if (t) headers.Authorization = 'Bearer ' + t;
    let response;
    try {
      response = await fetch('/api/beta1' + path, Object.assign({cache: 'no-store'}, options || {}, {headers}));
    } catch (_) {
      mode = 'API_DOWN';
      lastError = 'Немає зв’язку з локальним API /api/beta1.';
      throw fail('backend_unavailable', 503);
    }
    const type = response.headers.get('Content-Type') || '';
    let data = null;
    if (type.includes('application/json')) data = await response.json();
    else if (type.includes('zip') || type.includes('octet-stream')) data = await response.blob();
    else data = await response.text();
    if (response.status === 503) {
      mode = 'API_UNAVAILABLE';
      lastError = 'API повернув 503. LIVE не підключено, DEMO не підставляється.';
    }
    if (!response.ok) {
      const code = (data && data.error && data.error.code) || ('http_' + response.status);
      if (response.status === 401 || response.status === 403) {
        mode = 'API_AUTH';
        lastError = 'Потрібна автентифікація. Обхід cookie чи токена заборонений.';
      }
      const err = fail(code, response.status);
      err.payload = data;
      throw err;
    }
    if (path === '/state' || path === '/telemetry') adoptLive(data);
    if (isLiveReadonly()) {
      lastState = path === '/state' || path === '/telemetry' ? normalizeLiveState(data) : lastState;
      mode = 'LIVE_READONLY';
      lastError = '';
      return path === '/state' || path === '/telemetry' ? lastState : data;
    }
    mode = 'API';
    lastError = '';
    return data;
  }

  async function probe() {
    const apiProfile = profileApi();
    if (apiProfile) await apiProfile.init();
    try {
      lastState = useLocalFixtures() ? await loadFixture() : await api('/state');
      adoptLive(lastState);
      return mode;
    } catch (err) {
      if (err.status === 401 || err.status === 403) mode = 'API_AUTH';
      else if (err.status === 503 && mode !== 'API_UNAVAILABLE') mode = useLocalFixtures() ? 'FIXTURE_DOWN' : 'API_DOWN';
      return mode;
    }
  }

  function profile() {
    return (lastState && lastState.profile) || null;
  }

  function previewPlan(body) {
    const p = profile();
    if (!p) throw fail('no_profile', 503);
    const markers = Object.fromEntries((p.markers || []).map(m => [m.id, m.m]));
    let target = 0;
    if (body.type === 'GO_TO_MARKER') target = markers[body.marker_id];
    else if (body.type === 'GO_TO_DISTANCE') target = Number(body.m);
    if (typeof target !== 'number' || Number.isNaN(target)) throw fail('invalid', 400);
    const pos = lastState && lastState.telemetry ? lastState.telemetry.position_m : null;
    const distance = typeof pos === 'number' ? Math.abs(target - pos) : null;
    const direction = typeof pos !== 'number' ? null : (target - pos > 0.001 ? 'FORWARD' : target - pos < -0.001 ? 'BACKWARD' : 'HERE');
    return {mission: body, target_m: target, distance_m: distance, direction};
  }

  return {
    TOKEN_KEY, PHYSICAL_COMMANDS, probe, setToken, token, profile, errorText,
    getMode: () => mode,
    getError: () => lastError,
    hmiProfile: hmi,
    isLiveReadonly,
    useLocalFixtures,
    commandsAllowed: () => !isLiveReadonly(),
    isPhysicalCommand: (action) => PHYSICAL_COMMANDS.includes(String(action || '').toUpperCase()),
    isDemo: () => !isLiveReadonly() && (!lastState || lastState.transport === 'DEMO'),
    async state() {
      lastState = useLocalFixtures() ? await loadFixture() : await api('/state');
      adoptLive(lastState);
      return lastState;
    },
    async telemetry() { return useLocalFixtures() ? loadFixture() : api('/telemetry'); },
    async command(action) {
      rejectIfReadonly(action);
      return api('/commands', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({action})});
    },
    async plan(body) {
      rejectIfReadonly('PLAN');
      return api('/plan', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)});
    },
    async cyclePlan(body) {
      rejectIfReadonly('CYCLE_PLAN');
      return api('/cycle/plan', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)});
    },
    async defaultsPut(body) {
      rejectIfReadonly('DEFAULTS');
      return api('/defaults', {method: 'PUT', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)});
    },
    async missions(q) {
      if (useLocalFixtures()) return [];
      const query = q ? ('?q=' + encodeURIComponent(q)) : '';
      return api('/missions' + query);
    },
    async missionSave(body, id) {
      rejectIfReadonly('MISSION_SAVE');
      if (id) return api('/missions/' + encodeURIComponent(id), {method: 'PATCH', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)});
      return api('/missions', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)});
    },
    async missionCopy(id) {
      rejectIfReadonly('MISSION_COPY');
      return api('/missions/' + encodeURIComponent(id) + '/copy', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: '{}'});
    },
    async missionDelete(id) {
      rejectIfReadonly('MISSION_DELETE');
      return api('/missions/' + encodeURIComponent(id), {method: 'DELETE'});
    },
    async missionImport(body) {
      rejectIfReadonly('MISSION_IMPORT');
      return api('/missions/import', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)});
    },
    async logs(level, query) {
      if (useLocalFixtures()) return [];
      const params = new URLSearchParams();
      Object.entries(query || {}).forEach(([k, v]) => {
        if (k === 'event') return;
        if (v !== '' && v != null) params.set(k, v);
      });
      const data = await api('/logs/' + level + '?' + params.toString());
      if (Array.isArray(data) && query && query.event) {
        const needle = String(query.event).toLowerCase();
        return data.filter(r => JSON.stringify(r).toLowerCase().includes(needle));
      }
      return data;
    },
    previewPlan
  };
})();
