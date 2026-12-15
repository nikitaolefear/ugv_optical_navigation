# DAY44 — підготовка hung skid і першого виїзду

База: first-motion install після `ac0664a` (`DAY44-FIRST-MOTION-INSTALL.md`).

Індивідуальні Motor Test **не повторювати**. Dual MT **не використовувати**.

## 1. Після підключення двигунів + окремий допуск — hung skid

Мета: одночасне обертання вивішених C+D через UGVTRACTN1 (duty≤0.02).

Умови допуску на тест:

- колеса вивішені
- STOP у руці
- first-motion увімкнено (вже)
- окремий допуск на зняття HOLD-only / mission admissions (без auto-resume)
- RELEASE підтверджено фізично
- RPM mismatch лише вимірювати

Скрипт: `evidence/run_skid_hung_acceptance.py`  
Критерії: both spin, same-sign forward, штатна зупинка, потім окремий E-STOP PASS.

## 2. Після hung + E-STOP PASS — короткий виїзд без вантажу

```
OUTING_ADMISSION
base: <sha>
skid_hung: PASS
estop_during_skid: PASS
forward_dir: PASS
rpm_mismatch_noted: yes (no blind trim)
load: none
distance: short creep only
duty_limit: 0.02
operator: ________  date: ________
```

Захисти: STOP, inhibit, гальма, duty 0.02, no auto-resume — не обходити.
