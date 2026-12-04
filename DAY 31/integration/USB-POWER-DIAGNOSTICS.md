# CURSOR | DAY 31

# USB / POWER діагностика перед апаратним оглядом

**Захоплення:** 2026-12-01T16:37:33.366Z (read-only SSH; **без** другого serial).  
**Pi boot ID:** `1ac72003-e75a-413b-8dfe-065d6ddb1abd` (незмінний зранку Stage A).  
**Сирі логи:** Windows  
`C:\Users\user\Documents\UGV-Day31-secure-20261201\usb-power-pre-inspection\`  
(+ `MANIFEST-SHA256.txt`). У Git лише цей підсумок.

> Бриф був позначений як CODEX; знімок зроблено з Cursor, бо Pi був доступний до фізичного огляду. Гілку `codex/day31-brakes-integration` **не** змінювали.

## Поточний стан (на момент знімка)

| Показник | Значення |
|---|---|
| Owner | active, PID **11354**, NRestarts=0, start 15:30:23 UTC |
| Serial ownership | Owner fd → `/dev/ttyACM1` only |
| USB device | Bus 001 Port 002 · Holybro Pixhawk6C `3162:0053` · S/N `260025000C51333336373039` |
| Topology | `xhci-hcd` → `1-2` → cdc_acm if00=`ttyACM0`, if02=`ttyACM1` |
| Mode | **MANUAL (0)**, DISARMED |
| Heartbeat age | ~0.37 s |
| PWM SERVO5/6 | 999/999 FRESH (команда) |
| STOP latch | true |
| Inhibit | root:root, mode 444 (present) |
| movement_allowed | false |
| tx_enabled / sent | false / 0 |
| Pi `get_throttled` | `0x0` |
| Pi `measure_volts` | `0.8295V` (**core**, не 5V USB / не живлення Pixhawk) |

**Важливо:** відсутність undervoltage flag на Pi **не** доводить стабільність живлення Pixhawk.

## Апаратні ознаки (історичні + підтверджені повторним знімком журналу)

| Час UTC | Подія |
|---|---|
| 15:40:10 | `over-current change` на **usb1/2/3/4-port1** та **usb1/3-port2** |
| 15:40:10 | `usb 1-2: USB disconnect` (Pixhawk application) |
| 15:40:11 | `Pixhawk6C-BL` (bootloader) на тому ж `1-2` |
| 15:40:16–17 | disconnect BL → `Pixhawk6C` application знову на `1-2` |
| Після reconnect | `INITIAL_MODE=0` → MANUAL (див. Codex `HOLD-MODE-ROOT-CAUSE.md`) |

**Висновок ознак:** сильна кореляція multi-port USB over-current → path `1-2` → reboot FC. Конкретний кабель/порт Pi / джерело струму **ще не** ідентифіковані оператором. Інших USB device на шині під час знімка немає (лише Pixhawk).

## Телеметрія живлення Pixhawk

Через Owner API без другого serial **немає** окремого каналу «Pixhawk 5V rail». Доступні лише USB enumeration + FC uptime/heartbeat після reconnect. Повний power rail — фізичний замір оператора.

## Recorder

`integration/hold_stability_recorder.py` — READY (офлайн-тести event detection PASS).  
Довгий ≥30 хв прогін **не** запускався (чекає апаратний фікс + допуск).

## Наступне

Оператор: кабелі / роз’єми / живлення.  
Після огляду: `POST-HARDWARE-RECOVERY.md` → за допуском один HOLD → recorder ≥30 хв.

КІНЕЦЬ ЗВІТУ CURSOR
