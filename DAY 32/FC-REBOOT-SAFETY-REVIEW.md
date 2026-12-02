# CURSOR | DAY 32

# FC reboot safety — фіналізація патча

**Дата:** 2026-12-02  
**Уточнення оператора:** сьогоднішній reboot Pi/FC = штатне живлення; повторний аварійний USB over-current **не** підтверджено; схему живлення не змінюємо.

## Патч

`DAY 32/patches/fc-reboot-safety/` — фінальний офлайн-кандидат для Codex → етап Б.

### Сценарії (offline)

| # | Сценарій | Результат тесту |
|---|---|---|
| 1 | Reboot FC, PID Owner той самий | reboot |
| 2 | Регрес time_boot_ms | reboot |
| 3 | uint32 overflow | wrap ≠ reboot |
| 4 | Запізнілий пакет | ignore, watermark intact |
| 5 | Неупорядковані | ignore |
| 6 | Дублікат | no-op |
| 7 | Чужий sysid/compid | reject |
| 8 | Немає достовірного uptime | untrusted; не відновлює permit |
| 9 | USB reconnect без reboot FC | advance, no reboot |
| 10 | Reboot без довгого HB gap | reboot |
| 11 | Кілька reboot | reboot_count++ |
| 12 | Втрата HB + відновлення | invalidate session; no auto RELEASE |

**Тести:** `test_fc_boot_guard` + `test_permission_invalidation` → **20 OK**.

## Інвалідація дозволів

Підтверджений reboot → `ControlSession.invalidate`: bump `heartbeat_safety_serial`, clear permit/lease/ready_epoch/last_command, telemetry generation++, session_id++, TX/mission/movement false, brake APPLY; STOP latch **не** знімається.  
Після reconnect: потрібні новий `bind_ready_epoch` + явний `authorize_release`; авто RELEASE/тяга/місія/TX заборонені.

## Дефекти

| | |
|---|---|
| Виявлено (раніше) | Немає uptime-гейта при short-gap reboot |
| Усунуто офлайн | `BootGuard` + session invalidation model + 20 tests |
| На Pi | **не встановлено** |

КІНЕЦЬ ЗВІТУ CURSOR
