# CURSOR | DAY 31

**Дата:** 2026-12-01  
**Пакет:** `codex/day31-brakes-integration` `f136b4945ab0b4a597a4a5f9299ddeae1358ab51`  
**База recovery:** `db6496de68c14ff189101d7066366778697b8545` (запускач і drop-in без змін)  
**Висновок для recovery:** READY  
**На Raspberry Pi пакет не встановлювався і служби не перезапускались.**

## Що змінилось відносно `db6496d`

| Файл | Зміна |
|---|---|
| `start_hold_only.py` | Без змін. SHA `6c4c0ac8…75672c7` |
| `zzzz-day30-4e59f5a.conf` | Без змін. SHA `64aa4a5f…40b4af` |
| `check_hold_only.py` | Новий runtime-контроль готовності HOLD-only |
| `test_check_hold_only.py` | Офлайн-відмови для свіжості, RELEASE і ExternalNav TX |
| `integration/bundle.py` | `require_recovery()` до і після install/rollback |
| `integration/README.md` | Перший старт лише recovery HOLD-only; WEB MANUAL профіль пізніше |
| `pose-tap/README.md` | Сумісність із recovery; монтаж після приймання гальм |

`SHA256SUMS` пакета recovery перевірено локально: усі шість записів збігаються.

## Перевірка

| Питання | Результат |
|---|---|
| Запускач | Той самий фіксований HOLD-only / observe-only / observe-brake-pwm. Лише UID і GID. Немає WEB MANUAL, ARM, TX, isolated-cycle |
| Довірений inhibit | Перед `execv` і знову в `check_hold_only.runtime()`: каталог і звичайний root-owned файл без групового/чужого запису, не symlink |
| Поточний boot ID | Читається з `/proc/sys/kernel/random/boot_id`, канонічний ненульовий UUID. Runtime звіряє, що cmdline Owner закінчується цим самим ID |
| Старий RELEASE | Запускач не читає журнал і не передає ідентифікатор дозволу. Перевірка вимагає `brake_release=HOLD`, `permit is None`, `reset_available=False` |
| `check_hold_only.py` | Loopback без проксі й без redirect. Потребує active Owner із точним HOLD-only cmdline, свіжий heartbeat, DISARMED/HOLD, APPLY PWM-команду 999/999, блокування руху, ExternalNav `tx_enabled=false` і `sent=0`. PWM тут лише командна телеметрія, не фізичне підтвердження |
| Встановлення і відкат | Recovery README лишає відкат drop-in із застарілим UUID; Owner треба тримати зупиненим. Інтеграційний `bundle.apply` відхиляє install/rollback, якщо живі SHA recovery не збігаються з пакетом |
| Сумісність із WEB MANUAL | Перший старт Owner лишається recovery HOLD-only. `VESC_ISOLATED_WEB_MANUAL`, профіль 3 і зняття APPLY-only винесені за окремий допуск. pose-tap монтується після recovery і не змінює гальмівний запускач |
| Офлайн-тести | `test_check_hold_only.py` — OK. Сім тестів `test_start_hold_only.py` на цій машині не запускались: вони імпортують Owner з `/var/lib` на Pi і потребують `pymavlink`. Логіку запускача звірено з кодом і з попереднім READY для `db6496d` |

## Обмеження висновку

READY стосується саме HOLD-only recovery і захисту першого інтегрованого старту. Це не допуск до фізичного RELEASE і не підтвердження, що HMI-правки Cursor уже в staging-комплекті Codex.

КІНЕЦЬ ЗВІТУ CURSOR
