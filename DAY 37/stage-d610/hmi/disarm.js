'use strict';
const button = document.getElementById('pixhawk-disarm');
const notice = document.getElementById('disarm-notice');
if (button) {
  button.addEventListener('click', async () => {
    if (button.disabled) return;
    const requestId = crypto.randomUUID();
    const response = await hmiFetch('/api/pixhawk/disarm', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({request_id: requestId})
    });
    let payload = {};
    try { payload = await response.json(); } catch (_) { payload = {}; }
    if (!notice) return;
    notice.textContent = response.ok
      ? 'DISARM надіслано.'
      : (payload.error || 'DISARM відхилено.');
  });
}
