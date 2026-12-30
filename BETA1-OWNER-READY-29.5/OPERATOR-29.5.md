# OPERATOR · CURSOR №1 / №29.5

Цей агент Pi не чіпає. Фізичний apply — Codex, окремий допуск.

Combined 29.4 має бути вже встановлений. Gateway 29.4 не змінюється.

## CAN marker directory

Один раз, щоб Owner міг створити штатний маркер:

```
sudo install -d -o ugvs2 -g ugvs2 -m 0750 /run/ugv-day43-vesc-rtdata
```

Або покласти `tmpfiles/ugv-day43-vesc-rtdata.conf` у `/etc/tmpfiles.d/` і виконати `systemd-tmpfiles --create`.

`CanForwardGate` не обходити. Маркер вручну більше не обов'язковий: Owner створює його сам на HOLD / DISARMED / STOP / inhibit.

## Встановлення

```
python3 BETA1-OWNER-READY-29.5/ugv-beta1-owner-ready-installer.py verify
python3 BETA1-OWNER-READY-29.5/ugv-beta1-owner-ready-installer.py preflight
python3 BETA1-OWNER-READY-29.5/ugv-beta1-owner-ready-installer.py apply
```

Owner не перезапускається цим інсталятором. Після окремо допущеного restart профіль `current-hold-only` сам запускає Origin → SRC2 readback → HOME. Overlay `--local-ekf-bench-action` не ставити.

Перевірка:

```
curl -s http://127.0.0.1:8084/api/nav-boot
```

Очікування після холодного старту без геометрії: Origin/SRC2/HOME можуть підтвердитись; `alignment_verified` лишається false; `motion_ready` false; TX false.

Геометрію alignment підтверджувати лише чинною процедурою 29.3. Не ставити `alignment_verified` вручну.

## Rollback

```
python3 BETA1-OWNER-READY-29.5/ugv-beta1-owner-ready-installer.py rollback
```

Після цього можна відкочувати Combined 29.4. Не відкочувати Combined, поки встановлений 29.5.
