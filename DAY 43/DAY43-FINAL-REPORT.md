# DAY43 FINAL REPORT — 14.12.2026

**Статус дня: CLOSED (з відкритим offline-виправленням для DAY44)**  
**Базовий SHA сесії:** `eb5f14beadaebfaa828646fb8fae8b5d7f296017`  
**Фінальна tip closeout content:** `819100fdf727c9a44a7d25fcf6d4565aa3759f77`  
**Backup tip:** `ed62e27fa30f780758224c10dc0e5fb27f550ac4` (ackup/ugv-day43-20261214-final).

## Що зроблено

- VESC C/D map, RTData (L ID=2 / R ID=1), Owner/HMI огляд, SERVICE MODE (enter/exit).
- Lua `ugv_brake_service3.lua` (SERVICE=3), WEB brakes, timed permit `UGVSRVMT01`.
- DO_MOTOR_TEST шлях ≤15% / ≤5s, duty abort ±0.02, STOP пріоритет, Owner auto-KEEP.
- ЕТАП A: фізичний RELEASE підтверджено оператором (після відновлення Lua/MAVFTP).
- ЕТАП B: TX Motor Test C/D виконано; **фізичного обертання коліс не зафіксовано** (RPM≈0).
- Offline fix: під активним timed permit Lua **не** викликає `arming:disarm()` / `hold_throttle` (конфлікт Rover 4.7.2 з DO_MOTOR_TEST).
- Offline тести SERVICE MODE: 13 OK (у т.ч. no-disarm у MT-вікні).
- Журнал Motor Test (COMMAND_ACK / ARM / SERVO2-3 / VESC) — готовий offline у Owner-кандидаті.
- Installer + rollback: `install_service_mode_live.py` (оновлено mapping журналу). **Сьогодні на Pixhawk НЕ встановлено.**

## Що НЕ зроблено сьогодні (навмисно)

- Install виправлення Lua/Owner на Pixhawk/Pi live.
- Фізичний Motor Test / ARM / RELEASE.
- Merge у `main`.

## Обладнання (read-only зріз closeout)

- SERVICE MODE: inactive  
- HOLD (`custom_mode=4`), DISARMED  
- PWM APPLY 999/999  
- STOP latch: true; motion_permitted: false  
- Permit / MT: відсутні  
- Sole serial owner: true  
- VESC config: не змінювалась  

**Готовність до штатного вимкнення ровера — ТАК (агент не вимикає).**

## Гілки

| Гілка | SHA (на момент звіту) |
|-------|------------------------|
| `feature/ugv-day43-vesc-commissioning` | tip після final commit |
| `feature/ugv-day43-vesc-hmi` | `ba86a5038ca38d60013bbb0202d1d5a2ed2c52d8` |
| `backup/ugv-day43-20261214-final` | = tip commissioning (+ індекс HMI) |

Деталі SHA після push — у `DAY43-COMMIT-INDEX.md`.

