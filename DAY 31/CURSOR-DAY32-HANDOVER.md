# CURSOR | DAY 31 → DAY 32 HANDOVER

**Продовження:** 2026-12-02 (DAY 32)  
Не починати DAY 31 з нуля. Не ходити в DAY 27/29/30 working trees без потреби.

## Координати

| Поле | Значення |
|---|---|
| Робоча директорія | `C:\Users\user\UGV-Day30\wt` |
| Основна гілка | `feature/ugv-day31-web-manual-service` |
| Фінальний SHA DAY 31 | звірити `git rev-parse HEAD` / `origin/feature/ugv-day31-web-manual-service` |
| Backup | `backup/ugv-day31-20261201-cursor` |
| Nginx/NM пакет | `47160a88bf51e7c081a10396cd1f6af03c0cf3a5` |
| Інтеграція Б | `39075bad` (READY після стійкого А) |
| Secure Windows | `C:\Users\user\Documents\UGV-Day31-secure-20261201\` |
| Codex гілка | `codex/day31-brakes-integration` — **не** змінювати з Cursor |

## Документи для відновлення контексту (порядок)

1. `CURSOR-FINAL-REPORT.md`  
2. `CURSOR-CHECKPOINT.md` / `CURSOR-RESUME.md`  
3. `CURSOR-HOLD-MODE-REVIEW.md`  
4. `integration/USB-POWER-DIAGNOSTICS.md`  
5. `integration/POST-HARDWARE-RECOVERY.md`  
6. `CURSOR-DAY31-HOLD-STABILITY-ACCEPTANCE.md`  
7. `CURSOR-DAY31-STAGE-A-INDEPENDENT.md`  
8. `patches/hmi-nginx-bind/PACKAGE-FINAL.md` + `NGINX-TLS-OPERATOR.md`  
9. `CURSOR-DAY31-SIGMA-HMI-ACCEPTANCE.md` / `CURSOR-DAY31-STAGE-B-ACCEPTANCE.md`  
10. `CURSOR-DAY31-REVIEW-39075bad.md`

## Не повторювати

- Глобальні аудити WEB MANUAL / HMI / nginx renderer suite без нової зміни пакета.  
- Повторне «доведення» історичного 15:30 `ready=true` замість актуального HOLD.  
- Дублювання живих журналів Pi, які вже зняті Codex/Cursor (USB capture на Windows).  
- Install nginx / Stage B без окремих допусків.  
- Infinite force-HOLD loops.

## Залишилось (черговість)

1. Результат апаратного огляду USB/ЖК → усунення over-current (одна зміна).  
2. `POST-HARDWARE-RECOVERY.md` (нове фіз. підтвердження гальм після power cycle).  
3. За допуском: один HOLD → **35 хв** stability recorder (Windows JSONL).  
4. Повторне приймання етапу А.  
5. DHCP `.60` + TLS SAN `.60` → install nginx `47160a8` → Sigma HMI.  
6. Допуск → етап Б `39075bad`.  
7. Відкритий аналіз (не PASS): `INITIAL_MODE=4`; інвалідація RELEASE/lease після reboot FC; no auto traction/mission restore.  
8. Фізика В → Г → оптика 2 м.

## Критерії завтра

### 35-хвилинний тест стабільності HOLD

- HOLD (`custom_mode=4`) / DISARMED увесь час.  
- Свіжий heartbeat; inhibit незмінний.  
- RELEASE blocked; `movement_allowed=false`; `tx_enabled=false`.  
- STOP latch зафіксовано (не вимагати clear).  
- Немає USB over-current / disconnect / reboot FC/Pi / mode drift.  
- Recorder: `integration/hold_stability_recorder.py` → Windows.  
- **PASS / FAIL / ABORT** як у `CURSOR-DAY31-HOLD-STABILITY-ACCEPTANCE.md` (вікно 35 хв замість мінімум 30).  
- 35 хв **не** = повна надійність.

### Повторне приймання етапу А

- `check_hold_only` → `ready=true` / еквівалент 11/11.  
- Owner active; єдиний serial.  
- HOLD/DISARMED; APPLY-only; RELEASE/TX/рух blocked; inhibit.  
- Фізичний APPLY L/R **після** будь-якого знеструмлення.  
- Немає свіжого USB reboot у контрольному вікні.

### Nginx / HMI

- Пакет `47160a8`; DHCP+TLS `.60`; wlan0-only listen.  
- Sigma: `CURSOR-DAY31-SIGMA-HMI-ACCEPTANCE.md` (без вимог WEB MANUAL UI до Б).

### Етап Б

- `CURSOR-DAY31-STAGE-B-ACCEPTANCE.md` + SHA `39075bad` + окремий допуск.  
- Перший старт APPLY-only; без профілю 3 / авто-RELEASE.

### Далі фізика / оптика

А (стійкий) → nginx/HMI (за допуском) → Б → В (operator checklist) → Г (ручне переміщення без тяги) → оптика 2 м (окремий пакет/допуск; Cursor не змінює оптику).

## Перша конкретна дія 02.12.2026

```powershell
cd C:\Users\user\UGV-Day30\wt
git fetch origin
git checkout feature/ugv-day31-web-manual-service
git status -sb
git rev-parse HEAD
git rev-parse origin/feature/ugv-day31-web-manual-service
git rev-parse origin/backup/ugv-day31-20261201-cursor
```

Далі: прочитати `CURSOR-FINAL-REPORT.md` + статус апаратного огляду оператора; **не** стартувати recorder/HOLD без допуску.

КІНЕЦЬ HANDOVER
