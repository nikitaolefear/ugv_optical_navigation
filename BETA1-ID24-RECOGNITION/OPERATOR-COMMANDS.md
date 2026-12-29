# №24.2 — команди оператора. Агент на Pi не виконує.

Пакет лише додає діагностику кадрів у наявний camera worker. Детектор пози, калібрування, карта, геометрія, поріг 0,2 с і TX не змінюються. Другий потік камери не відкривається.

Інсталятор сам Owner не перезапускає.

## Встановлення після окремого погодження

```sh
python3 ugv-beta1-id24-recognition-installer.py verify
sudo python3 ugv-beta1-id24-recognition-installer.py preflight
sudo python3 ugv-beta1-id24-recognition-installer.py apply
python3 ugv-beta1-id24-recognition-installer.py status
```

Після `apply` потрібен окремо допущений перезапуск Owner, щоб уже запущений camera thread підхопив нові файли.

## Зняття кадрів з уже відкритої камери

```sh
printf '16\n' > /var/tmp/ugv-beta1-id24-dump.request
# зачекати до появи /var/tmp/ugv-beta1-id24-frames/DONE
python3 compare_id24_dump.py /var/tmp/ugv-beta1-id24-frames
```

Скопіювати кадри на робочу станцію:

```sh
scp -r raspberrypi:/var/tmp/ugv-beta1-id24-frames .
```

Читання поточних лічильників без дампу кадрів:

```sh
python3 - <<'PY'
import json,urllib.request
d=json.load(urllib.request.urlopen('http://127.0.0.1:8084/api/externalnav', timeout=2))
keys=('tx_enabled','sent','reason','pose_fresh','diag_id24_detected','diag_marker_absent','diag_rejected_candidates_last','diag_frames_with_rejected_candidates','diag_last_frame')
print(json.dumps({k:d.get(k) for k in keys}, ensure_ascii=False, indent=2))
PY
```

## Відкат

```sh
sudo python3 ugv-beta1-id24-recognition-installer.py rollback
```

Після rollback також потрібен окремо допущений перезапуск Owner.
