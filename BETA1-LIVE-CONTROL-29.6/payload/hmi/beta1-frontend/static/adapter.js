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
    const apiProfile = profileApi();
    if (data?.transport === 'LIVE_CONTROL') {
      apiProfile?.adoptBackendTransport?.('LIVE_CONTROL');
      return;
    }
    if (!backendLooksLive(data)) return;
    if (apiProfile && apiProfile.isLiveControl && apiProfile.isLiveControl()) return;
    if (apiProfile && typeof apiProfile.adoptBackendTransport === 'function') {
      apiProfile.adoptBackendTransport('LIVE_READONLY');
    }
  }
  function isLiveControl() {
    const apiProfile = profileApi();
    if (apiProfile && apiProfile.isLiveControl && apiProfile.isLiveControl()) return true;
    return !!(lastState && (lastState.hmi_profile === 'LIVE_CONTROL' || lastState.transport === 'LIVE_CONTROL'));
  }
  function isLiveReadonly() {
    if (isLiveControl()) return false;
    const apiProfile = profileApi();
    if (apiProfile && apiProfile.isLiveReadonly()) return true;
    return backendLooksLive(lastState);
  }
  function useLocalFixtures() {
    return (isLiveReadonly() || isLiveControl()) && hmi().dataSource === 'LOCAL_FIXTURE';
  }
  function useLiveControlFixtures() {
    return isLiveControl() && hmi().dataSource === 'LOCAL_FIXTURE';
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
    live_control_blocked: 'LIVE_CONTROL: команда руху заблокована. Немає підтвердженої готовності до руху.',
    handshake_required: 'LIVE_CONTROL: немає підтвердженої готовності до руху. Команда не надсилається.',
    protective_channel_unavailable: 'Захисний канал STOP/DISARM недоступний. Фізичне виконання не підтверджено. Потрібна незалежна аварійна зупинка.',
    physical_admission_unavailable: 'Фізичний допуск команди відсутній. Рух не дозволено.',
    independent_stop_required: 'Фізичне виконання не підтверджено. Використайте незалежну аварійну зупинку.',
    direction_change_requires_stop: 'Зміна напрямку дозволена лише після повної зупинки.',
    unauthorized: 'Потрібна автентифікація. Обхід cookie чи токена заборонений.',
    demo_substitution_forbidden: 'Симуляційний DEMO-кадр відхилено. Симуляція не є підтвердженням фізичного стану.',
    fixture_unavailable: 'Локальний fixture недоступний.',
    transport_unavailable: 'Backend LIVE Control ще не готовий. Транспорт LIVE не розгорнуто.',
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
    const payload = err && err.payload;
    let text = '';
    if (code && ERROR_UK[code]) text = ERROR_UK[code];
    else if (err && err.status && ERROR_UK['http_' + err.status]) text = ERROR_UK['http_' + err.status];
    else text = code ? ('Помилка: ' + code) : 'Невідома помилка';
    if (payload && payload.independent_stop_required === true && text.indexOf('незалежн') === -1) {
      text += ' Фізичне виконання не підтверджено. Потрібна незалежна аварійна зупинка.';
    }
    return text;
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

  function ownerBlock(code, uk) {
    return {code, uk};
  }

  const PROTECTIVE_ACTIONS = {STOP: true, DISARM: true};
  const MOTION_ACTIONS = new Set(['ARM', 'START', 'RESUME', 'RELEASE']);

  function permissionOf(src, action) {
    const perms = src && src.command_permissions;
    if (!perms || typeof perms !== 'object') return null;
    const item = perms[action];
    return item && typeof item === 'object' ? item : null;
  }

  function protectiveActionAllowed(src, action) {
    const perm = permissionOf(src, action);
    return !!(perm && perm.allowed === true && src.protective_command_available === true);
  }

  function protectiveChannelAvailable(src) {
    if (!src || useLiveControlFixtures()) return false;
    if (src.transport !== 'LIVE_CONTROL' || looksLikeDemoFrame(src)) return false;
    return protectiveActionAllowed(src, 'STOP') || protectiveActionAllowed(src, 'DISARM');
  }

  function liveControlCommandAllowed(action, data) {
    const src = data || lastState;
    const name = String(action || '').toUpperCase();
    if (!isLiveControl() || !src) return false;
    if (useLiveControlFixtures()) return false;
    if (looksLikeDemoFrame(src) || src.transport !== 'LIVE_CONTROL') return false;
    const perm = permissionOf(src, name);
    if (PROTECTIVE_ACTIONS[name]) return protectiveActionAllowed(src, name);
    return !!(perm && perm.allowed === true &&
      (!MOTION_ACTIONS.has(name) || src.motion_ready === true));
  }

  function liveControlHandshake(data) {
    const reasons = [];
    const src = data || lastState;
    if (useLiveControlFixtures()) {
      reasons.push(ownerBlock('fixture', 'Локальний fixture LIVE Control не є handshake Backend/Owner і не дає готовності до руху.'));
    }
    if (!src) {
      reasons.push(ownerBlock('backend_missing', 'Немає відповіді Backend. Готовність до руху не підтверджено.'));
      return {
        ready: false, reasons, ack: null, backendReady: false, ownerReady: false,
        motionReady: false, protectiveAvailable: false, independentStopRequired: true
      };
    }
    if (looksLikeDemoFrame(src)) {
      reasons.push(ownerBlock('demo', 'Отримано DEMO-кадр. Симуляція не підтверджує фізичний стан.'));
    }
    if (src.transport === 'LIVE_READONLY') {
      reasons.push(ownerBlock('readonly', 'Backend зараз у LIVE_READONLY. Це не профіль LIVE Control і не дозвіл на команди.'));
    }
    if (src.transport && src.transport !== 'LIVE_CONTROL' && src.transport !== 'LIVE_READONLY' && src.transport !== 'DEMO') {
      reasons.push(ownerBlock('transport', 'Транспорт Backend не є LIVE_CONTROL: ' + src.transport + '.'));
    }
    if (!src.transport || src.transport === 'DEMO') {
      reasons.push(ownerBlock('backend_profile', 'Backend LIVE Control ще не готовий або не опублікував transport=LIVE_CONTROL.'));
    } else if (src.transport !== 'LIVE_CONTROL') {
      reasons.push(ownerBlock('backend_profile', 'Потрібен transport=LIVE_CONTROL від Backend. Поточний транспорт: ' + src.transport + '.'));
    }
    const dep = src.deployment && typeof src.deployment === 'object' ? src.deployment : {};
    const hs = (src.handshake && typeof src.handshake === 'object') ? src.handshake : {};
    const backendReady = hs.backend_ready === true;
    const ownerReady = hs.owner_ready === true;
    const motionReady = src.motion_ready === true;
    const protectiveAvailable = protectiveChannelAvailable(src);
    if (!backendReady) {
      reasons.push(ownerBlock('backend_handshake', 'Немає handshake.backend_ready. Готовність до руху не підтверджено.'));
    }
    if (!ownerReady) {
      reasons.push(ownerBlock('owner_handshake', 'Немає handshake.owner_ready. Симуляційна готовність не підставляється.'));
    }
    if (!motionReady) {
      reasons.push(ownerBlock('motion_ready', 'motion_ready не підтверджено. Команди руху лишаються заблокованими.'));
    }
    if (!protectiveAvailable) {
      reasons.push(ownerBlock('protective_channel_unavailable', 'Захисний канал STOP/DISARM недоступний. Фізичне виконання не підтверджено. Потрібна незалежна аварійна зупинка.'));
    }
    if (dep.live_control_ready === false) {
      reasons.push(ownerBlock('live_control_ready', 'deployment.live_control_ready=false.'));
    }
    if (src.fresh === false) {
      reasons.push(ownerBlock('stale', 'Кадр не свіжий. Фізичний стан не підтверджено.'));
    }
    if (Array.isArray(src.block_reasons)) {
      src.block_reasons.forEach(item => {
        if (typeof item === 'string') reasons.push(ownerBlock('backend', item));
        else if (item && (item.uk || item.reason)) reasons.push(ownerBlock(item.code || 'backend', item.uk || item.reason));
      });
    }
    const seen = new Set();
    const uniqueReasons = reasons.filter(item => {
      const key = item.code && item.code !== 'backend' ? item.code : item.uk;
      if (seen.has(key)) return false;
      seen.add(key);
      return true;
    });
    const ready = motionReady && backendReady && ownerReady && !useLiveControlFixtures() &&
      src.transport === 'LIVE_CONTROL' && !looksLikeDemoFrame(src);
    return {
      ready,
      reasons: uniqueReasons,
      ack: confirmedAck(src.ack),
      backendReady,
      ownerReady,
      motionReady,
      protectiveAvailable,
      independentStopRequired: !protectiveAvailable
    };
  }

  function confirmedAck(ack) {
    if (!ack || typeof ack !== 'object') return null;
    if (ack.ok !== true && ack.ok !== false) return null;
    return ack;
  }

  const LIBRARY_ACTIONS = new Set(['MISSION_SAVE', 'MISSION_COPY', 'MISSION_DELETE', 'MISSION_IMPORT', 'PLAN', 'DEFAULTS']);

  function liveControlLibraryPath(path) {
    const p = String(path || '');
    return p === '/plan' || p === '/defaults' || p.startsWith('/missions') || p.startsWith('/cycle/');
  }

  function rejectIfLiveControlLibraryWrite(path) {
    if (!isLiveControl()) return;
    const role = hmi().confirmedRole;
    if (role === 'operator') return;
    const err = fail(role === 'observer' ? 'forbidden' : 'unauthorized', role === 'observer' ? 403 : 401);
    throw err;
  }

  function rejectIfLiveControlBlocked(action) {
    if (!isLiveControl()) return;
    const name = String(action || '').toUpperCase();
    if (LIBRARY_ACTIONS.has(name)) {
      if (useLiveControlFixtures()) {
        const err = fail('live_control_blocked', 409);
        err.action = name;
        throw err;
      }
      const role = hmi().confirmedRole;
      if (role === 'operator') return;
      const err = fail(role === 'observer' ? 'forbidden' : 'unauthorized', role === 'observer' ? 403 : 401);
      err.action = name;
      throw err;
    }
    if (liveControlCommandAllowed(name)) return;
    const hs = liveControlHandshake(lastState);
    const protective = !!PROTECTIVE_ACTIONS[name];
    const perm = permissionOf(lastState, name);
    const code = (perm && perm.allowed === false && perm.reason) || (protective ? 'protective_channel_unavailable'
      : (useLiveControlFixtures() ? 'live_control_blocked' : 'physical_admission_unavailable'));
    const err = fail(code, protective ? 503 : 409);
    err.action = name;
    err.handshake = hs;
    err.payload = {
      error: {code},
      independent_stop_required: protective,
      ack: null,
      delivered: false,
      physical_execution: null
    };
    throw err;
  }

  function normalizeLiveControlState(data) {
    if (looksLikeDemoFrame(data)) throw fail('demo_substitution_forbidden', 503);
    const state = Object.assign({}, data);
    state.hmi_profile = 'LIVE_CONTROL';
    state.cycle_supported = false;
    state.data_source = hmi().dataSource;
    state.temporary_assumption = data.temporary_assumption === true || useLiveControlFixtures();
    const hs = liveControlHandshake(state);
    state.handshake_view = hs;
    state.commands_blocked = !hs.ready;
    state.protective_available = hs.protectiveAvailable === true;
    state.independent_stop_required = hs.independentStopRequired === true;
    return state;
  }

  async function loadReadonlyFixture() {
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

  async function loadLiveControlFixture() {
    const name = (hmi().fixture || 'blocked');
    let response;
    try {
      response = await fetch('fixtures/live-control-' + name + '.json', {cache: 'no-store'});
    } catch (_) {
      mode = 'FIXTURE_DOWN';
      lastError = 'Локальний fixture LIVE_CONTROL недоступний.';
      throw fail('fixture_unavailable', 503);
    }
    if (!response.ok) {
      mode = 'FIXTURE_DOWN';
      lastError = 'Локальний fixture LIVE_CONTROL недоступний.';
      throw fail('fixture_unavailable', 503);
    }
    const data = await response.json();
    lastState = normalizeLiveControlState(data);
    mode = 'LIVE_CONTROL';
    lastError = '';
    return lastState;
  }

  async function loadFixture() {
    return useLiveControlFixtures() ? loadLiveControlFixture() : loadReadonlyFixture();
  }

  async function api(path, options) {
    const method = ((options && options.method) || 'GET').toUpperCase();
    if (isLiveReadonly() && method !== 'GET') rejectIfReadonly(path);
    if (isLiveControl() && method !== 'GET' && path !== '/commands') {
      const library = path === '/plan' || path === '/defaults' || path.indexOf('/missions') === 0;
      rejectIfLiveControlBlocked(library
        ? (path === '/plan' ? 'PLAN' : path === '/defaults' ? 'DEFAULTS' : 'MISSION_SAVE')
        : path);
    }
    if (useLocalFixtures()) {
      if (path === '/state' || path === '/telemetry') return loadFixture();
      if (path.indexOf('/missions') === 0) return [];
      if (path.indexOf('/logs/') === 0) return [];
      if (isLiveControl()) rejectIfLiveControlBlocked(path);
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
    if (isLiveControl()) {
      lastState = path === '/state' || path === '/telemetry' ? normalizeLiveControlState(data) : lastState;
      mode = 'LIVE_CONTROL';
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

  function currentMotionDirection() {
    const t = lastState && lastState.telemetry;
    if (!t) return null;
    if (typeof t.speed_mps === 'number' && t.speed_mps > 0.01) return 'FORWARD';
    if (typeof t.speed_mps === 'number' && t.speed_mps < -0.01) return 'BACKWARD';
    return null;
  }

  function fullyStopped() {
    const t = lastState && lastState.telemetry;
    if (!lastState || lastState.fresh !== true) return false;
    if (t && t.stopped === true) return true;
    if (t && typeof t.speed_mps === 'number' && Math.abs(t.speed_mps) <= 0.01 && t.stopped !== false) return true;
    return lastState.phase === 'IDLE' || lastState.phase === 'READY' || lastState.phase === 'STOPPED' || lastState.phase === 'COMPLETE';
  }

  function assertDirectionAllowed(body) {
    if (!isLiveControl()) return;
    let preview;
    try { preview = previewPlan(body); } catch (_) { return; }
    const moving = currentMotionDirection();
    if (!moving || !preview.direction || preview.direction === 'HERE' || preview.direction === moving) return;
    if (!fullyStopped()) throw fail('direction_change_requires_stop', 409);
  }

  return {
    TOKEN_KEY, PHYSICAL_COMMANDS, probe, setToken, token, profile, errorText,
    getMode: () => mode,
    getError: () => lastError,
    hmiProfile: hmi,
    isLiveReadonly,
    isLiveControl,
    useLocalFixtures,
    liveControlHandshake: () => liveControlHandshake(lastState),
    liveControlCommandAllowed: (action) => liveControlCommandAllowed(action),
    protectiveChannelAvailable: () => protectiveChannelAvailable(lastState),
    confirmedAck: (ack) => confirmedAck(ack),
    commandsAllowed: () => {
      if (isLiveReadonly()) return false;
      if (isLiveControl()) return liveControlHandshake(lastState).ready === true;
      return true;
    },
    isPhysicalCommand: (action) => PHYSICAL_COMMANDS.includes(String(action || '').toUpperCase()),
    isDemo: () => !isLiveReadonly() && !isLiveControl() && (!lastState || lastState.transport === 'DEMO'),
    async state() {
      lastState = useLocalFixtures() ? await loadFixture() : await api('/state');
      adoptLive(lastState);
      return lastState;
    },
    async telemetry() { return useLocalFixtures() ? loadFixture() : api('/telemetry'); },
    async command(action) {
      rejectIfReadonly(action);
      rejectIfLiveControlBlocked(action);
      const data = await api('/commands', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({action})});
      if (isLiveControl() && data && (data.delivered === false || data.stage === 'refused' || data.ack == null && data.error)) {
        const code = (data.error && data.error.code) || 'physical_admission_unavailable';
        const err = fail(code, 503);
        err.payload = data;
        throw err;
      }
      return data;
    },
    async plan(body) {
      rejectIfReadonly('PLAN');
      rejectIfLiveControlBlocked('PLAN');
      assertDirectionAllowed(body);
      return api('/plan', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)});
    },
    async cyclePlan(body) {
      rejectIfReadonly('CYCLE_PLAN');
      rejectIfLiveControlBlocked('CYCLE_PLAN');
      return api('/cycle/plan', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)});
    },
    async defaultsPut(body) {
      rejectIfReadonly('DEFAULTS');
      rejectIfLiveControlBlocked('DEFAULTS');
      return api('/defaults', {method: 'PUT', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)});
    },
    async missions(q) {
      if (useLocalFixtures()) return [];
      const query = q ? ('?q=' + encodeURIComponent(q)) : '';
      return api('/missions' + query);
    },
    async missionSave(body, id) {
      rejectIfReadonly('MISSION_SAVE');
      rejectIfLiveControlBlocked('MISSION_SAVE');
      if (id) return api('/missions/' + encodeURIComponent(id), {method: 'PATCH', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)});
      return api('/missions', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)});
    },
    async missionCopy(id) {
      rejectIfReadonly('MISSION_COPY');
      rejectIfLiveControlBlocked('MISSION_COPY');
      return api('/missions/' + encodeURIComponent(id) + '/copy', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: '{}'});
    },
    async missionDelete(id) {
      rejectIfReadonly('MISSION_DELETE');
      rejectIfLiveControlBlocked('MISSION_DELETE');
      return api('/missions/' + encodeURIComponent(id), {method: 'DELETE'});
    },
    async missionImport(body) {
      rejectIfReadonly('MISSION_IMPORT');
      rejectIfLiveControlBlocked('MISSION_IMPORT');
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
