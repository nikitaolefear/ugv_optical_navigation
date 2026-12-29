# Операторські команди. Не виконувати агентом на Pi.

Базовий payload: `/var/lib/ugv-day30-4e59f5a/payload`

Інсталятор не відкриває камеру, не вмикає TX і сам не перезапускає Owner.

Після `apply` лічильники з’являться в `/api/externalnav` лише після окремо допущеного перезапуску Owner.

30-секундна діагностика (лише читання API):

```sh
python3 - <<'PY'
import json,time,urllib.request
url='http://127.0.0.1:8084/api/externalnav'
keys=('tx_enabled','sent','reason','pose_fresh','pose_age_s','marker','last_reject_reason','diag_frames_processed','diag_id24_detected','diag_marker_absent','diag_pnp_failed','diag_geometry_rejected','diag_timestamp_invalid','diag_other_rejected','diag_poses_accepted','diag_processing_fps','diag_valid_pose_hz','diag_valid_pose_interval_s_last','diag_valid_pose_interval_s_mean','diag_valid_pose_interval_s_min','diag_valid_pose_interval_s_max')
t0=time.monotonic(); last=None; n=f=0
print('EXTERNALNAV_DIAG_30S_START')
while time.monotonic()-t0<30:
    last=json.load(urllib.request.urlopen(url, timeout=2)); n+=1; f+= last.get('pose_fresh') is True
    print('t=%5.1f'% (time.monotonic()-t0), ' '.join('%s=%s'%(k,last.get(k)) for k in keys))
    time.sleep(1)
print('EXTERNALNAV_DIAG_30S_END samples=%d pose_fresh_true=%d/%d'%(n,f,n))
print('COUNTERS', json.dumps({k:last.get(k) for k in keys}, ensure_ascii=False))
PY
```
