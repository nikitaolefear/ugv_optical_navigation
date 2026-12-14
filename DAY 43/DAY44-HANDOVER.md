# DAY44 HANDOVER — CODEX LOCAL (після 14.12.2026)

Передача з Cursor DAY43 FINAL. **Не merge у main.**

## 1. Фактичний стан обладнання (read-only closeout 14.12.2026)

| Параметр | Значення |
|----------|----------|
| SERVICE MODE | **inactive** (`service_mode: false`) |
| Armed | **DISARMED** |
| Mode | **HOLD** (`custom_mode=4`) |
| Гальма | APPLY, PWM **999/999** (servo5/6, rc8) |
| STOP latch | **true** |
| Motion permitted | **false** (`BRAKE_HOLD_ONLY`) |
| Timed permit / MT | **відсутні** |
| Sole serial owner | **true** (`/dev/ttyACM1`) |
| VESC config | **незмінна** |
| Boot ID | `3a16863c-1c07-436b-8b0e-2325415dd751` |

Готовність до **штатного вимкнення ровера** підтверджена. Агент не вимикає.

## 2. Що на Pi та Pixhawk (live зараз)

**На Pi (live Owner):** попередній SERVICE MODE з `eb5f14b` епохи — enter/exit, auto-KEEP, bench MT API, ліміти 15%/5s.  
**На Pixhawk:** `ugv_brake.lua` = встановлений SERVICE=3 варіант **до** offline-fix disarm (тобто live Lua ще може викликати `arming:disarm()` під timed permit).

**Не встановлено сьогодні:** новий `ugv_brake_service3.lua` (no-disarm під MT), `motor_test_journal.py`, оновлений `hold_runner`.

## 3. Що лише offline (у Git)

- Fix конфлікту MT ↔ continuous DISARM у `ugv_brake_service3.lua`
- Motor Test journal + wiring у `live_hold_runner.py`
- Оновлений `install_service_mode_live.py` (копіює journal)
- Документи FINAL / COMMIT-INDEX / цей HANDOVER
- Offline тести: `python -m unittest "DAY 43.test_service_mode" -v` → 13 OK

## 4. Точні гілки / SHA

| Ref | SHA |
|-----|-----|
| `feature/ugv-day43-vesc-commissioning` / `backup/ugv-day43-20261214-final` | `ed62e27fa30f780758224c10dc0e5fb27f550ac4` |
| Content (fix+docs) | `819100fdf727c9a44a7d25fcf6d4565aa3759f77` |
| `feature/ugv-day43-vesc-hmi` | `ba86a5038ca38d60013bbb0202d1d5a2ed2c52d8` |
| База сесії FINAL | `eb5f14beadaebfaa828646fb8fae8b5d7f296017` |

## 5. Причина конфлікту Motor Test

Під активним timed permit (`UGVSRVMT01` / `mt_deadline`) Lua викликала `request_cutoff()` → `arming:disarm()` і `hold_throttle()` **паралельно** з вікном DO_MOTOR_TEST.  
Rover **4.7.2** у такому стані відхиляє/обнуляє Motor Test → TX COMMAND ок, RPM/duty ≈ 0.

**Fix (offline):** у гілках `elseif mt_ms` / `mt_permit_active` — **не** викликати disarm/hold_throttle. Збережено: STOP → clear permit + cutoff; поза вікном → cutoff; втрата permit/тайм-аут → cutoff; без авто-повторного запуску; reboot → захищений стан; межі 15%/5s; duty ±0.02.

## 6. Підтверджено кодом vs фізично

| Що | Код | Фізика |
|----|-----|--------|
| SERVICE enter/exit / STOP / ліміти | так (live + offline) | enter/exit API |
| WEB RELEASE / APPLY PWM | так | RELEASE підтверджено оператором (ЕТАП A) |
| Owner auto-KEEP | так | RELEASE утримувався після fix KEEP |
| DO_MOTOR_TEST TX C/D | так | **оберту коліс НЕ було** |
| Fix no-disarm під permit | offline тести OK | **не встановлено / не перевірено live** |

## 7. Шлях install підготовленого виправлення (після допуску оператора)

1. Checkout tip `feature/ugv-day43-vesc-commissioning` (або `backup/ugv-day43-20261214-final`).
2. Скопіювати на Pi `/tmp/day43-service-mode/`:
   - `ugv_brake_service3.lua`
   - `service_mode.py`, `bench_motor_test.py`, `motor_test_journal.py`
   - `live_hold_runner.py` → payload `hold_runner.py`
   - `live_server.py` → `server.py`
3. Root: `python3 install_service_mode_live.py`  
   - MAVFTP put **з** `process_ftp_reply(CreateFile/OpenFileRO)`  
   - backup у `/var/lib/ugv-day43-service-mode/`  
   - **не** запускати фізичний spin у installer
4. Rollback: відновити `pixhawk-before-service-mode.lua` з BACKUP_DIR + попередній payload; `systemctl restart ugv-hmi`.
5. Лише після підтвердження захищеного стану і готовності коліс — фізичний MT.

SSH: `ugvs2@192.168.110.60`, BatchMode, identity `%USERPROFILE%\.ssh\id_ed25519`.

## 8. Перший крок CODEX LOCAL завтра

1. Read-only перевірити захищений стан (як у §1).  
2. За допуском оператора — **install offline-fix** (§7).  
3. Приймання SERVICE MODE (enter/exit/STOP/ліміти).  
4. Фізичне обертання **вивішених** коліс: MT C потім D з 5%, журнал ACK/ARM/SERVO/VESC.  
5. APPLY + exit; зафіксувати результат у DAY44.

## 9. Завдання DAY44 (коротко)

- Install fix після допуску  
- Приймання SERVICE MODE  
- Фізичне обертання вивішених коліс (C→D, ramp лише після контрольованого spin+stop)  
- Не змінювати VESC; не другий serial; не обхід захистів  

