'use strict';

window.UgvAdapter = (() => {
  const TOKEN_KEY = 'ugv-beta1-operator-token';
  let mode = 'API_DOWN';
  let lastError = '';
  let lastState = null;

  function token() { return localStorage.getItem(TOKEN_KEY) || ''; }
  function setToken(value) {
    if (value) localStorage.setItem(TOKEN_KEY, value);
    else localStorage.removeItem(TOKEN_KEY);
  }

  const ERROR_UK = {
    forbidden: 'Немає доступу для ролі оператора.',
    blocked: 'Команду відхилено.',
    backend_unavailable: 'Немає зв’язку з локальним API /api/beta1.',
    too_large: 'Запит завеликий.',
    invalid: 'Некоректні дані.',
    no_profile: 'Немає карти коридору.',
    cycle_count: 'Кількість циклів має бути цілим числом від 1 до 20.',
    cycle_home_required: 'Цикл дозволено лише з HOME за підтвердженого спокою і APPLY, без STOP.',
    cycle_unavailable: 'Багатоциклова місія доступна лише в ізольованому DEMO.',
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

  async function api(path, options) {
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
        lastError = 'Потрібен операторський токен. Інженерний і simulator токени в цей клієнт не передаються.';
      }
      const err = fail(code, response.status);
      err.payload = data;
      throw err;
    }
    mode = 'API';
    lastError = '';
    return data;
  }

  async function probe() {
    try {
      lastState = await api('/state');
      return mode;
    } catch (err) {
      if (err.status === 401 || err.status === 403) mode = 'API_AUTH';
      else if (err.status === 503 && mode !== 'API_UNAVAILABLE') mode = 'API_DOWN';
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
    TOKEN_KEY, probe, setToken, token, profile, errorText,
    getMode: () => mode,
    getError: () => lastError,
    isDemo: () => !lastState || lastState.transport === 'DEMO',
    async state() { lastState = await api('/state'); return lastState; },
    async telemetry() { return api('/telemetry'); },
    async command(action) {
      return api('/commands', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({action})});
    },
    async plan(body) {
      return api('/plan', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)});
    },
    async cyclePlan(body) {
      return api('/cycle/plan', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)});
    },
    async defaultsPut(body) {
      return api('/defaults', {method: 'PUT', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)});
    },
    async missions(q) {
      const query = q ? ('?q=' + encodeURIComponent(q)) : '';
      return api('/missions' + query);
    },
    async missionSave(body, id) {
      if (id) return api('/missions/' + encodeURIComponent(id), {method: 'PATCH', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)});
      return api('/missions', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)});
    },
    async missionCopy(id) {
      return api('/missions/' + encodeURIComponent(id) + '/copy', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: '{}'});
    },
    async missionDelete(id) {
      return api('/missions/' + encodeURIComponent(id), {method: 'DELETE'});
    },
    async missionImport(body) {
      return api('/missions/import', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)});
    },
    async logs(level, query) {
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
