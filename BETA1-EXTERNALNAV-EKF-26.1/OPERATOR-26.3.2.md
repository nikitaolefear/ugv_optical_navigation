# №26.3.2 — origin і SRC2 після reboot

Фізичне розгортання виконує Codex Local після окремого допуску. Агент цей лист не виконує.

Інсталятор змінює лише поріг свіжості heartbeat у `local_ekf_safe()` з `< 1.0 с` на `< 1.5 с`. HOLD, DISARMED, inhibit, STOP, brake-hold-only, SRC2-параметри, одноразовий claim і `BLOCKED_EKF_SAFETY_CHANGED` лишаються.

Після apply потрібен reboot Pi. Новий boot дає новий UUID і новий origin claim. Старі PID і boot UUID не використовувати.

TX, ARM, RELEASE, START і рух заборонені.

## Інсталятор

SHA-256 файлу: `43bc85958f5c67ea6f46a150d995bddf0630a7a6ac7ed10c18fbe8f033df1d9e`.

На Pi, файл `ugv-beta1-ekf-heartbeat-gate-installer.py`:

```sh
sha256sum ugv-beta1-ekf-heartbeat-gate-installer.py
python3 ugv-beta1-ekf-heartbeat-gate-installer.py verify
python3 ugv-beta1-ekf-heartbeat-gate-installer.py preflight
python3 ugv-beta1-ekf-heartbeat-gate-installer.py apply
python3 ugv-beta1-ekf-heartbeat-gate-installer.py status
```

Очікування: hash збігається, `VERIFY_OK`, `PREFLIGHT_OK`, `APPLY_OK`, `STATE INSTALLED`. Інсталятор Owner не перезапускає.

Rollback:

```sh
python3 ugv-beta1-ekf-heartbeat-gate-installer.py rollback
```

Після apply: reboot Pi. Далі виконувати кроки нижче лише після reboot.

## 0. Поточний захищений стан після reboot

```powershell
$ssh = @('-o','BatchMode=yes','-o','IdentitiesOnly=yes','-o','StrictHostKeyChecking=yes','-i',"$env:USERPROFILE\.ssh\id_ed25519",'ugvs2@192.168.110.60')
Get-Content -Raw "C:\Users\user\UGV-Day30\ugv-beta1-externalnav-diagnostics\BETA1-EXTERNALNAV-EKF-26.1\op_precheck.py" | ssh @ssh "python3 -"
```

Очікування: `PRECHECK_OK`. Взяти поточні boot UUID і PID з цього виводу.

## 1. Підтвердження ізоляції тяги

На місці: VESC ізольовані, платформа нерухома, гальма APPLY.

```sh
read -r CONFIRM
test "$CONFIRM" = "VESC_PHYSICALLY_ISOLATED"
```

Повторити перед кожним restart Owner. Без цього рядка restart заборонений.

## 2. Вікно origin

Не редагувати `zzzzzzz-protected-hold.conf`. Overlay ставиться після нього. Boot UUID взяти поточний після reboot.

```sh
BOOT=$(cat /proc/sys/kernel/random/boot_id)
sudo tee /etc/systemd/system/ugv-hmi.service.d/zzzzzzzz-local-ekf-origin.conf >/dev/null <<EOF
# TEMPORARY origin window. Restore by deleting this file only.
[Service]
WorkingDirectory=/var/lib/ugv-day30-4e59f5a/payload/owner
Environment=PYTHONPATH=/var/lib/ugv-day30-4e59f5a/payload/owner:/var/lib/ugv-day30-4e59f5a/payload/optical:/var/lib/ugv-day30-4e59f5a/payload
ExecStart=
ExecStart=/opt/ugv-disarm/venv-owner/bin/python -u -m stop_latch_test.hold_runner --journal /home/ugvs2/.local/state/ugv-hmi/hold-bench.jsonl --web-disarm-socket /run/ugv-pixhawk-control/backend.sock --web-disarm-db /var/lib/ugv-pixhawk/disarm.sqlite3 --web-disarm-client-uid \${UGV_GATEWAY_UID} --web-disarm-client-gid \${UGV_OWNER_RPC_GID} --inhibit-file /run/ugv-disarm-policy/inhibit --externalnav-observe-only --observe-brake-pwm --brake-hold-only --functional-brake-boot-id ${BOOT} --navigation-readback --local-ekf-bench-action origin
EOF
sudo systemctl daemon-reload
```

```powershell
Get-Content -Raw "C:\Users\user\UGV-Day30\ugv-beta1-externalnav-diagnostics\BETA1-EXTERNALNAV-EKF-26.1\op_pending_ekf.py" | ssh @ssh "python3 - origin"
```

Очікування: `PENDING_OK`. Інакше overlay прибрати, restart не робити.

Повторити крок 1, потім:

```sh
sudo systemctl restart ugv-hmi.service
```

Одразу після старту:

```powershell
Get-Content -Raw "C:\Users\user\UGV-Day30\ugv-beta1-externalnav-diagnostics\BETA1-EXTERNALNAV-EKF-26.1\op_window_postcheck.py" | ssh @ssh "python3 - origin"
```

Очікування: `WINDOW_POSTCHECK_OK`, origin 45/15/0, `ORIGIN_CONFIRMED`, TX=false. Postcheck чекає до 90 с. `WAIT_SAFE_OWNER` до завершення цього вікна — проміжний стан.

## 3. Вікно SRC2

Лише після `WINDOW_POSTCHECK_OK` для origin. Той самий overlay переписати з `--local-ekf-bench-action src2`. Boot UUID знову взяти поточний.

```sh
BOOT=$(cat /proc/sys/kernel/random/boot_id)
sudo tee /etc/systemd/system/ugv-hmi.service.d/zzzzzzzz-local-ekf-origin.conf >/dev/null <<EOF
# TEMPORARY SRC2 window. Restore by deleting this file only.
[Service]
WorkingDirectory=/var/lib/ugv-day30-4e59f5a/payload/owner
Environment=PYTHONPATH=/var/lib/ugv-day30-4e59f5a/payload/owner:/var/lib/ugv-day30-4e59f5a/payload/optical:/var/lib/ugv-day30-4e59f5a/payload
ExecStart=
ExecStart=/opt/ugv-disarm/venv-owner/bin/python -u -m stop_latch_test.hold_runner --journal /home/ugvs2/.local/state/ugv-hmi/hold-bench.jsonl --web-disarm-socket /run/ugv-pixhawk-control/backend.sock --web-disarm-db /var/lib/ugv-pixhawk/disarm.sqlite3 --web-disarm-client-uid \${UGV_GATEWAY_UID} --web-disarm-client-gid \${UGV_OWNER_RPC_GID} --inhibit-file /run/ugv-disarm-policy/inhibit --externalnav-observe-only --observe-brake-pwm --brake-hold-only --functional-brake-boot-id ${BOOT} --navigation-readback --local-ekf-bench-action src2
EOF
sudo systemctl daemon-reload
```

```powershell
Get-Content -Raw "C:\Users\user\UGV-Day30\ugv-beta1-externalnav-diagnostics\BETA1-EXTERNALNAV-EKF-26.1\op_pending_ekf.py" | ssh @ssh "python3 - src2"
```

Очікування: `PENDING_OK`. Інакше overlay прибрати, restart не робити.

Повторити крок 1, restart Owner, потім не знімати overlay раніше завершення postcheck:

```sh
sudo systemctl restart ugv-hmi.service
```

```powershell
Get-Content -Raw "C:\Users\user\UGV-Day30\ugv-beta1-externalnav-diagnostics\BETA1-EXTERNALNAV-EKF-26.1\op_window_postcheck.py" | ssh @ssh "python3 - src2"
```

Очікування: `WINDOW_POSTCHECK_OK`, `S3SRC2`, origin 45/15/0, TX=false, `SRC2_ACK_ACCEPTED_SOURCE_UNVERIFIED`. Postcheck чекає до 90 с.

SRC2 не стартує, доки в кеші немає `AHRS_EKF_TYPE=3`, `EK3_ENABLE=1`, `EK3_SRC2_POSXY=6`, `EK3_SRC2_YAW=6`.

## 4. Повернення current-hold-only

```sh
sudo rm -f /etc/systemd/system/ugv-hmi.service.d/zzzzzzzz-local-ekf-origin.conf
sudo systemctl daemon-reload
systemctl show ugv-hmi.service -p DropInPaths -p ExecStart -p MainPID
sha256sum /etc/systemd/system/ugv-hmi.service.d/zzzzzzz-protected-hold.conf
```

SHA захищеного drop-in: `f67e042cc80e7ce55331f97411a11cf5ccb63ac5d052129fdb841e9a621cb2ab`.

Повторити крок 1, restart Owner, знову крок 0. Очікування: `PRECHECK_OK`.

## Заборони

ARM, RELEASE, START, рух, TX, запис параметрів Pixhawk, зміна калібрування, карти, HMI і захищеного drop-in.
