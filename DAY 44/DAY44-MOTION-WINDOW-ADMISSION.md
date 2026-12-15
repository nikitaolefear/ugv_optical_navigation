# DAY44 — допуск MOTION WINDOW (UGVTRACTN1 hung)

База: `c65c982`. Dual MT заборонено. Duty **0.02**. Auto-resume **ні**.

## Чому окремий допуск

FIRST MOTION увімкнено під **HOLD-only + WEB MANUAL isolated**.  
У цьому режимі milliduty UGVTRACTN1 **завжди 0** (контракт пакета).

Живий `attach_owner_traction(..., admissions=)` **не передає** admissions → навіть після зняття HOLD-only тяга лишається заблокованою, доки операторські admissions не будуть подані через існуючий контракт `owner_wiring`.

Поточні блокері (probe): `HOLD_ONLY_MILLIDUTY_ZERO`, `STOP_LATCH`, `WEB_MANUAL_SERVICE3_BLOCKS_LUA_TRACTION`, `INHIBIT_PRESENT`.

## Умови MOTION WINDOW (існуючий пакет, без нових функцій)

1. `MOTOR_RECONNECT_ADMISSION` підписаний  
2. FIRST MOTION ready PASS  
3. RELEASE + фізичне підтвердження гальм (колеса вивішені)  
4. STOP у руці  
5. Окремий допуск на вікно:
   - вийти з WEB MANUAL SERVICE=3 (Lua тоді може споживати UGVTRACTN1)
   - зняти HOLD-only лише на час вікна **або** подати admissions у існуючий `attach_owner_traction`
   - STOP/cutoff fail-closed; **немає** auto-resume
   - reverse лише після confirmed full stop
   - |duty| ≤ 0.02  
6. Після hung + E-STOP → негайно повернути захищений WEB MANUAL / HOLD-only / APPLY / STOP

```
MOTION_WINDOW_ADMISSION
base: c65c982
motor_reconnect: PASS
fm_ready: PASS
release_physical: PASS
wheels_hung: ____
stop_in_hand: ____
leave_web_manual_hold_only_for_window: ____
ugvtractn1_duty_max: 0.02
auto_resume: NO
vesc_unchanged: YES
operator: ________  date: ________
```

**Без цього допуску hung skid / виїзд не виконувати.**

## Після PASS вікна

1. Одночасне обертання C+D, запис RPM/duty/Im/Ib/fault/напрямок  
2. Штатна зупинка  
3. Динамічний E-STOP  
4. `OUTING_ADMISSION` — короткий виїзд без вантажу  
