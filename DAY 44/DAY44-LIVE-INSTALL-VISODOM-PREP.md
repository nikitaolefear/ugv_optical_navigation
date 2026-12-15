# DAY44 — live install інтегрованого hold_runner + підготовка VisOdom

## Допуск

- Силові фази обох двигунів фізично від’єднані.
- Допущено live-встановлення `hold_runner.py` з GitHub
  `fec2d1b999f5dd5f853afa28fc93ce20458fa160`, SHA256
  `fd2a6215b8c037c160b0df024882b18e957b29459a1f97a33826488912b9bc15`.
- ARM, RELEASE, Motor Test, ExternalNav TX — не виконувались.
- Lua і VESC не змінювались.

## Live install

| Крок | Результат |
| --- | --- |
| Backup | `/var/lib/ugv-day44-extnav-svc.xjxz8ax2/hold_runner.py.before` (було `1ad54b61…`) |
| Install | live SHA256 `fd2a6215…` |
| Restart Owner | PID **71044**, active, NRestarts 0 |
| HOLD-only | PASS |

Захищений стан після install:

- HOLD / DISARMED FRESH
- APPLY 999/999
- STOP true, inhibit true, movement false
- SERVICE MODE inactive
- Drop-in знову `current-hold-only` (без `VESC_ISOLATED_WEB_MANUAL`)
- Guards: SERVICE enter, `web_manual_visodom_tx`, auto HOLD-only — присутні

## VisOdom observe-only (без TX)

Зріз `/api/externalnav` + `/api/alignment-status` одразу після install:

| Поле | Значення |
| --- | --- |
| camera_thread_alive | true |
| marker | null |
| optical_measurement | null |
| finite_pose_count | 0 |
| pose_fresh | false |
| reason | `NO_CURRENT_VALID_POSE` |
| tx_enabled | false |
| sent | 0 |
| alignment_verified | false |
| alignment reason | `RECORD_BOOT_MISMATCH` |

**observe_ready_for_tx_admission: false**

Потрібно операторське підтвердження видимості штатного ArUco, свіжої валідної
pose і коректного alignment у observe-only. TX ще не запитується.

## Підготовлений штатний шлях після здорового observe

Автоматичний reboot профіль лишається HOLD-only observe (`current-hold-only`).

Окреме WEB MANUAL вікно (після окремого допуску, ще не застосовано):

```text
--brake-hold-only --observe-brake-pwm --functional-brake-boot-id <boot>
--isolated-brake-cycle VESC_ISOLATED_WEB_MANUAL --externalnav-observe-only
```

Після підтвердження ArUco / pose / alignment — окремий допуск на заміну
`--externalnav-observe-only` → `--externalnav-tx` у тому ж WEB MANUAL профілі.
STOP, inhibit, ARMING_CHECK і failsafe не послаблюються.

## Запит допуску

1. **Зараз потрібно від оператора:** забезпечити видимість маркера / повторити
   observe-зріз (або підтвердити фізичну причину `NO_CURRENT_VALID_POSE` /
   `RECORD_BOOT_MISMATCH`).
2. **Після здорового observe:** окремий допуск на ExternalNav TX під
   `VESC_ISOLATED_WEB_MANUAL`.

До отримання цього допуску ExternalNav TX / ARM / RELEASE / Motor Test —
**BLOCKED**.

## Докази Windows

- `DAY 44/evidence/acceptance-result.json`
- `DAY 44/evidence/install-meta.json`
- `DAY 44/evidence/visodom-observe.json`
- `DAY 44/evidence/live-install-and-visodom-probe.txt`

## GitHub SHA

`92ecd150a0334047c8893192424c131b1e43d7d0`
