# CURSOR | DAY 33 — НЕЗАЛЕЖНЕ ПРИЙМАННЯ RECORDER + PREFLIGHT

**Дата:** 2026-12-03  
**Джерело Codex:** `codex/day32-recovery-stability`  
**SHA:** `10b73abcbdfce683c5c2a7ccb8be336aa1d73d34`  
**Метод:** офлайн review + unit tests; **без** live-recorder / serial / Pi write  
**База Cursor:** `f0d0e53e8a4390a0509159df9980f4e53e8b1bb8`

## Підсумок

| Компонент | Вердикт | Тести |
|---|---|---|
| `DAY 31/integration/record_hold_stability.py` | **READY** (офлайн приймання цієї версії) | **8 OK** |
| `DAY 32/preflight.py` | **READY** (офлайн; READY компонента ≠ live-допуск) | **6 OK** |
| Разом | **14 OK** | локально 2026-12-03 |

Live 35-хв / preflight на стенді: **не виконувались** (USB over-current ABORT).

---

## 1. Recorder — цільові сценарії

| # | Сценарій | Очікування | Фактичний результат | PASS/FAIL/UNKNOWN |
|---|---|---|---|---|
| 1 | Короткі USB між samples | Подія в наступному cursor-вікні → FAIL | `journal_window` + `--cursor` / anchor include; `test_short_disconnect_and_reconnect_between_samples` | PASS |
| 2 | Безперервність journal cursor | Наступний запит з anchor; якір має існувати | `--cursor` + перевірка `entries[0].__CURSOR == anchor` | PASS |
| 3 | Journal rotation | Fail-closed | `anchor missing` / boot mismatch → `usb_journal_unavailable` | PASS |
| 4 | Втрачений cursor | Не PASS | `journal_cursor=None` → `usb_journal_unavailable` | PASS |
| 5 | Зміна boot ID | FAIL | `pi_boot_changed`; boot mismatch у journal | PASS |
| 6 | SSH disconnect | FAIL, не PASS | `ssh_or_sample_lost` → return 1 | PASS |
| 7 | Пропущені знімки | FAIL | `sample_gap` якщо gap > 10 s | PASS |
| 8 | Застарілий ATTITUDE | Не дає uptime | `uptime_sources` вимагає fresh+valid; інакше continuity unknown/invalid | PASS |
| 9 | Неузгоджений uptime джерел | Не мовчазний PASS | різні ключі → `fc_uptime_continuity_unknown` (FAIL) | PASS |
| 10 | USB disconnect/reconnect без long HB gap | Виявлення за journal, не лише HB | classify USB + cursor window; ATTITUDE fallback для reboot | PASS |
| 11 | Неповне покриття вікна | Не PASS | PASS лише після чистих samples на всю `--seconds` | PASS |
| 12 | Групування інцидентів | Не ховає окремі over-current | `correlate_usb` ставить `incident_id`, але `events_for` додає **кожен** новий cursor/`kind` у FAIL | PASS |
| 13 | Відсутність даних ≠ PASS | Fail-closed | journal/telemetry/hold invalid → events ≠ [] | PASS |

### Закриття зауважень DAY 32 (`RECORDER-USB-COVERAGE.md`)

| Рекомендація Cursor DAY 32 | Статус у `10b73ab` |
|---|---|
| Persistent `__CURSOR` / after-cursor | **Зроблено** (`kernel_journal` + anchor) |
| Boot ID validation | **Зроблено** |
| USB incident grouping | **Зроблено**; не приглушує FAIL подій |
| ATTITUDE uptime fallback | **Зроблено** (`uptime_sources`) |

### Дефекти recorder

Конкретних блокуючих дефектів у `10b73ab` **не виявлено**. Новий recorder не створювався.

---

## 2. Preflight — незалежне приймання

| Перевірка | Результат |
|---|---|
| READY / BLOCKED / UNKNOWN | Так: усі True → READY; будь-який False → BLOCKED; інакше UNKNOWN |
| Єдиний serial owner | `serial_sole_owner` (preflight sample) |
| Свіжість heartbeat | `fresh(age)` + `heartbeat_reason is None` |
| Актуальність параметрів | `fresh_parameter` ≤30 s; APPLY_ONLY/SERVICE readback |
| Немає підтвердженого APPLY-only | `apply_only_readback` UNKNOWN/FAIL → не READY |
| STOP / inhibit | у checks |
| FC reboot | `fc_reboot` + usb_bootloader → BLOCKED |
| USB journal coverage | потребує continuous anchored window |
| Boot/session generation | `pi_boot_unchanged` / `owner_unchanged` |
| Фізичний стан гальм | **не стверджується**; `physical_confirmation=OPERATOR_REQUIRED` |
| Фізична ізоляція тяги | **не підтверджується програмою**; лише software `movement_blocked` / TX |

### Preflight не виконує (підтверджено кодом)

- Зміну режиму / SET_MODE  
- Recovery / install пакету  
- Видачу RELEASE permission  
- Автостарт наступного етапу  

### Важливо

**READY preflight ≠ загальний допуск до live.** USB over-current апаратно OPEN; live ABORT до усунення. Перший знімок без baseline = UNKNOWN (не continuity PASS).

### Дефекти preflight

Блокуючих дефектів немає. Рекомендація Codex (не блокер): явно додати в JSON `physical_brake_state: UNKNOWN` і `physical_traction_isolation: UNCONFIRMED`, щоб UI/лог не плутали software READY з фізикою.

---

## 3. Команда регресії (офлайн)

Джерело: дерево `10b73ab` (extract у робочу теку). Очікування: **14 OK**.

```text
python -m unittest test_record_hold_stability test_preflight
```

КІНЕЦЬ
