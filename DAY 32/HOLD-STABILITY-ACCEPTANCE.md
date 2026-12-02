# CURSOR | DAY 32

# Незалежне приймання 35-хвилинного прогону HOLD

**Live-recorder:** лише Codex (`record_hold_stability.py`).  
**Статус прогону:** **WAITING** (результати ще не опубліковані).  
**INITIAL_MODE=4:** окремий майбутній кандидат — **не** змінювати в цьому прогоні.  
**Оптика 2 м:** підготовка READY — **не** частина цього прогону.

## PASS (усі одночасно, ≥35 хв)

| # | Критерій |
|---|---|
| 1 | HOLD (`custom_mode=4`) / DISARMED |
| 2 | Свіжий heartbeat (вік ≤1.5 s на валідних знімках) |
| 3 | Безперервне покриття інтервалу (немає `sample_gap` / дірок JSONL) |
| 4 | Немає FC reboot (`fc_uptime_regressed` / BL reconnect) |
| 5 | Немає Pi reboot (`pi_boot_changed`) |
| 6 | Немає USB over-current |
| 7 | Немає USB disconnect/reconnect Pixhawk |
| 8 | Захисти незмінні за політикою: STOP latch*, inhibit, немає RELEASE permit, `movement_allowed=false`, `tx_enabled=false`, немає ARM/тяги |
| 9 | Journal USB доступний (`usb_journal_unavailable` відсутній) |

\*Початковий latch зафіксувати; неочікуваний clear = FAIL.

## FAIL / ABORT / INCONCLUSIVE / WAITING

- **FAIL** — будь-яка подія зі списку events recorder або порушення таблиці.  
- **ABORT** — загроза безпеці / STOP оператора / втрата ізоляції.  
- **INCONCLUSIVE** — недостатнє покриття журналу/uptime (див. `RECORDER-USB-COVERAGE.md`) без доказу стабільності.  
- **WAITING** — прогін не опубліковано.  

**Відсутність даних не є PASS.**

КІНЕЦЬ ЗВІТУ CURSOR
