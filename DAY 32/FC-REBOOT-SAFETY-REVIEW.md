# CURSOR | DAY 32

# FC reboot safety — завершення пропущеного аналізу DAY 31

**Дата:** 2026-12-02  
**Гілка:** `feature/ugv-day32-fc-reboot-safety`  
**База:** DAY 31 tip `e48b614`  
**Метод:** офлайн аналіз коду Stage A + packaged WEB MANUAL; Pi не змінювався.

## Матриця подій

| Подія | Stage A (встановлено) | WEB MANUAL (пакет, не встановлено) |
|---|---|---|
| Втрата heartbeat (>timeout) | safety_serial++; HOLD-only | lease/permit cancel via epoch |
| USB disconnect / reconnect | DISCONNECTED + owner_lost + serial++ | same; reconnect ≠ RELEASE |
| Регрес FC `time_boot_ms` (PID той самий) | **Немає явного гейта** | **Немає явного гейта** |
| Перезапуск Owner | in-memory permits gone; OWNER_START latches STOP | same |
| Перезапуск Pi | boot-id bound launcher; без авто RELEASE/TX/місії | N/A until reinstall |

## Пункти приймання

| # | Вимога | Stage A | WEB MANUAL пакет | Доказ |
|---|---|---|---|---|
| 1 | Інвалідація старих RELEASE permissions після reboot FC | **PASS** (шлях не видає RELEASE: `BRAKE_HOLD_ONLY`) | **FAIL*** без USB/gap; incidental PASS якщо gap/disconnect | `brake_link.web_release_blocker`; немає `time_boot_ms`→clear |
| 2 | Інвалідація старих lease | **PASS** (lease не використовується для RELEASE) | **FAIL*** dedicated; PASS при safety_serial bump | `web_manual_link` `ready_epoch` |
| 3 | Інвалідація застарілої телеметрії | **PASS** на disconnect/stale/epoch | **PASS** (той самий reader) | diagnostics epoch clear |
| 4 | Немає авто-RELEASE | **PASS** | **PASS** | `reconnect_sends_release=False`; `on_link_restored` |
| 5 | Немає авто-тяги | **PASS** | **PASS** | `traction_ready→False`; `movement_allowed=False` |
| 6 | Немає авто-місії | **PASS** | **PASS** | немає resume на link return; Stage A без mission flags |
| 7 | STOP latch | **PASS** | **PASS** | in-process latch; Day 31: latched до й після reboot |
| 8 | Немає авто ExternalNav TX | **PASS** | **PASS** | `--externalnav-observe-only` / `tx=False` |

\*FAIL = відсутній **явний** FC-uptime гейт при незмінному Owner PID (клас події DAY 31).

## Висновок щодо permissions/lease

- **Stage A зараз:** старі RELEASE/lease **не можуть** лишатися активними (шлях закритий).  
- **Після етапу Б:** без патча існує **залишковий ризик** збереження lease epoch, якщо reboot FC пройде з gap ≤ heartbeat timeout і без повного USB drop.  
- Day 31 live: protections лишились blocked — узгоджено з Stage A PASS, **не** знімає дефект відсутнього uptime-гейта для майбутнього WEB MANUAL.

## Дефект і виправлення

| | |
|---|---|
| Дефект | Немає bump `heartbeat_safety_serial` на регрес `time_boot_ms` |
| Патч | `DAY 32/patches/fc-reboot-safety/` (`fc_boot_guard.py` + тести) |
| Встановлення | **Ні** (офлайн only) |
| Тести | `python -m unittest test_fc_boot_guard` → OK |

## Загальний вердикт FC reboot safety

**PASS з застереженням для Stage A** · **CONDITIONAL FAIL для майбутнього WEB MANUAL без патча** · патч-кандидат READY offline.

КІНЕЦЬ ЗВІТУ CURSOR
