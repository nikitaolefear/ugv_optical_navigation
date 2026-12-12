'use strict';
const button = document.getElementById('pixhawk-disarm');
const notice = document.getElementById('disarm-notice');
const recheck = document.getElementById('disarm-recheck');

function text(value) {
  if (notice) notice.textContent = value;
}

function described(payload) {
  const delivery = payload.delivery_state || 'UNKNOWN';
  const observation = payload.observation_state || 'UNKNOWN';
  if (observation === 'DISARMED_OBSERVED' && delivery === 'SENT') {
    return 'Спостереження heartbeat: DISARMED_OBSERVED. Це не доказ виконання команди.';
  }
  return 'Доставка: ' + delivery + '. Спостереження: ' + observation + '. Результат не підтверджено.';
}

function armRecheck(requestId) {
  if (!recheck) return;
  recheck.hidden = false;
  recheck.dataset.requestId = requestId;
}

async function readStatus(requestId) {
  const response = await hmiFetch('/api/pixhawk/disarm/' + encodeURIComponent(requestId), {method: 'GET'});
  let payload = {};
  try { payload = await response.json(); } catch (_) { payload = {}; }
  if (!response.ok) {
    text((payload.error || 'Перевірка стану відхилена.') + ' Спостереження: UNKNOWN. Повторного DISARM немає.');
    return payload;
  }
  text(described(payload));
  return payload;
}

if (button) {
  button.addEventListener('click', async () => {
    if (button.disabled) return;
    const requestId = crypto.randomUUID();
    let response;
    try {
      response = await hmiFetch('/api/pixhawk/disarm', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({request_id: requestId})
      });
    } catch (_) {
      text('Зв’язок обірвано. Доставка і стан UNKNOWN. Повторного DISARM немає.');
      armRecheck(requestId);
      return;
    }
    let payload = {};
    try { payload = await response.json(); } catch (_) { payload = {}; }
    if (!response.ok) {
      text((payload.error || 'DISARM відхилено.') + ' Спостереження: ' + (payload.observation_state || 'UNKNOWN') + '.');
      return;
    }
    text(described(payload));
    armRecheck(requestId);
    const pending = payload.observation_pending === true || payload.delivery_state === 'QUEUED' ||
      payload.observation_state === 'UNKNOWN' || !payload.observation_state;
    if (!pending) return;
    try {
      await readStatus(requestId);
    } catch (_) {
      text('Перевірка стану не вдалася. Результат UNKNOWN. Повторного DISARM немає.');
    }
  });
}

if (recheck) {
  recheck.addEventListener('click', async () => {
    const requestId = recheck.dataset.requestId;
    if (!requestId) {
      text('Немає request_id для перевірки. Повторного DISARM немає.');
      return;
    }
    try {
      await readStatus(requestId);
    } catch (_) {
      text('Перевірка стану не вдалася. Результат UNKNOWN. Повторного DISARM немає.');
    }
  });
}
