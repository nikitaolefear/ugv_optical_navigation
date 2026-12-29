# №24.2 виправлення детектора. Агент на Pi не виконує.

Інсталятор сам Owner не перезапускає, камеру не відкриває, TX не вмикає.

```sh
python3 ugv-beta1-id24-detect-fix-installer.py verify
sudo python3 ugv-beta1-id24-detect-fix-installer.py preflight
sudo python3 ugv-beta1-id24-detect-fix-installer.py apply
python3 ugv-beta1-id24-detect-fix-installer.py status
```

Після `apply` потрібен окремо допущений перезапуск Owner.

Перевірка після перезапуску, лише GET:

```sh
python3 - <<'PY'
import json,time,urllib.request
url='http://127.0.0.1:8084/api/externalnav'
t0=time.monotonic(); last=None
while time.monotonic()-t0<20:
    last=json.load(urllib.request.urlopen(url, timeout=2))
    time.sleep(1)
print({k:last.get(k) for k in (
 'tx_enabled','sent','diag_frames_processed','diag_id24_detected','diag_marker_absent',
 'diag_processing_fps','diag_valid_pose_hz','diag_pnp_failed','diag_geometry_rejected')})
if last.get('diag_frames_processed'):
    print('id24_rate', last['diag_id24_detected']/last['diag_frames_processed'])
PY
```

Відкат:

```sh
sudo python3 ugv-beta1-id24-detect-fix-installer.py rollback
```

Після rollback також потрібен окремо допущений перезапуск Owner.
