# GATEWAY LIVE IPC · CURSOR №1 / №29.4

Транспортний контракт для Cursor №2. Фізичний Pi цим агентом не змінювався.

Owner-контракт лишається `OWNER-MISSION-IPC.md` ревізії 29.2. Цей файл описує лише Gateway.

## Шлях команди

```
LIVE Control Backend (окремий UID)
  → Unix LIVE ingress Gateway
  → Gateway
  → Unix /run/ugv-pixhawk-control/backend.sock
  → єдиний Owner
```

Legacy HMI як і раніше:

```
Frontend UID
  → /run/ugv-command/ingress.sock
  → Gateway
  → Owner
```

Новий serial, новий Owner і універсальний проксі довільних `op` не додаються.

## LIVE ingress

Окремий сокет, UID і GID. Усі три аргументи обов’язкові разом:

- `--live-socket`
- `--live-uid`
- `--live-gid`

LIVE UID має відрізнятися від frontend, gateway і owner. LIVE GID має відрізнятися від legacy ingress GID і backend GID.

Без цих аргументів Gateway лишається лише з legacy ingress.

`--enable-live` вмикає записи ARM / MISSION_PREVIEW / MISSION_REQUEST / MOTION_START / MOTION_PAUSE / MOTION_RESUME. Без прапорця ці op повертають `LIVE_DISABLED`.

Завжди доступні на LIVE ingress, якщо сокет піднятий:

- `STATUS`
- `DISARM` (чинні `--enable-disarm` та inhibit)
- `MOTION_STOP`
- `MOTION_STATUS`

## Явна маршрутизація LIVE

| op | payload | Owner |
|---|---|---|
| `STATUS` | ні | `STATUS` |
| `ARM` | ні | `ARM` |
| `DISARM` | ні | `DISARM` |
| `MISSION_PREVIEW` | так, object | `MISSION_PREVIEW` |
| `MISSION_REQUEST` | так, object | `MISSION_REQUEST` |
| `MOTION_START` | так, object | `MOTION_START` |
| `MOTION_PAUSE` | так, object | `MOTION_PAUSE` |
| `MOTION_RESUME` | так, object | `MOTION_RESUME` |
| `MOTION_STOP` | так, object | `MOTION_STOP` |
| `MOTION_STATUS` | так, object | `MOTION_STATUS` |

Будь-який інший `op` на LIVE ingress не маршрутизується. Немає `call(op)` для довільної команди.

Legacy ingress зберігає DISARM, STATUS, BRAKE_* і MISSION_STATUS. ARM і MOTION_* на legacy не додані.

## Кадр

Той самий JSON + `\n`, nonce 32 hex, один запит на з’єднання.

Без payload:

```json
{"op":"ARM","actor_id":1,"actor":"operator","request_id":"<uuid>","nonce":"<32 hex>"}
```

З payload:

```json
{"op":"MOTION_START","actor_id":1,"actor":"operator","request_id":"<uuid>","nonce":"<32 hex>","payload":{"profile":"linear_home_2m_home"}}
```

Порожній `{}` допустимий для PAUSE/RESUME/STOP/STATUS.

## Семантика

IPC `ok:true` означає, що Owner прийняв кадр. Це не фізичне завершення ARM/START.

Втрачену відповідь не повторювати. Читати `STATUS` / `MOTION_STATUS`.

`current-hold-only` як і раніше не реєструє ARM і MOTION_* на Owner. Gateway тоді поверне Owner `UNKNOWN_OPERATION`, не успіх.

## Пакет

`BETA1-GATEWAY-LIVE-29.4/`

Інсталятор змінює лише:

- `/opt/ugv-disarm/package/disarm_control/gateway.py`
- `/opt/ugv-disarm/package/disarm_control/ipc.py`

Owner payload не чіпає. Gateway не перезапускає.
