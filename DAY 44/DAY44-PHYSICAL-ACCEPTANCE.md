# DAY44 — FIRST MOTION: фізичне приймання (статус)

Базовий коміт: `c65c982`

## 1. Допуск на підключення двигунів

Форма: `DAY44-MOTOR-RECONNECT-ADMISSION.md`  
Статус: **AWAITING_OPERATOR**  

Спостереження live (без руху): VESC C/D **під напругою** (~63 V), RPM≈0, fault=0, APPLY 999/999.  
Формальний допуск після знеструмлення/підключення все одно потрібен перед RELEASE/hung.

## 2. Готовність FIRST MOTION (інсталяція)

| Перевірка | Результат |
| --- | --- |
| `--first-motion-traction` | так |
| пакет `/var/lib/ugv-day42-first-motion` | так |
| TRACTION.lock | немає |
| dual MT patch | немає |
| duty 0.02 / auto_resume | збережено / false |

Після підпису reconnect:  
`python3 evidence/confirm_fm_ready_after_reconnect.py --motor-reconnect-admitted`

## 3. RELEASE + фізичне підтвердження гальм

Скрипт: `evidence/run_release_physical_confirm.py`  
Лише після reconnect + FM ready + wheels hung + STOP + operator admit.  
Фізичне «гальма відпущені / колеса вільні» — окремий прапорець `--physical-brakes-free-confirmed`.

## 4–7. Hung UGVTRACTN1 / stop / E-STOP

**Зараз НЕ READY** для ненульового UGVTRACTN1.

Блокери (`evidence/day44-fm-physical-gates.json`):

- HOLD-only → milliduty 0  
- WEB MANUAL isolated → Lua SERVICE≠0 ріже тягу  
- STOP latch  
- inhibit  
- live `attach_owner_traction` **без** `admissions=` (контракт пакета не заповнений)

Потрібен окремий `DAY44-MOTION-WINDOW-ADMISSION.md` (без dual MT, без нових архітектурних функцій — лише існуючий контракт admissions / профіль).

## 8. Допуск на короткий виїзд

Форма готова в `DAY44-HUNG-SKID-AND-OUTING-PREP.md` — заповнювати **лише після** hung PASS + E-STOP PASS.

## Обмеження (дотримано)

- VESC conf без змін  
- duty 0.02  
- захисти не обходяться  
- auto-resume заборонено  
- reverse лише після повної зупинки  
- індивідуальні Motor Test не повторювались  
- dual MT не використовувався  
