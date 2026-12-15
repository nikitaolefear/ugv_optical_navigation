# DAY44 — запит допуску: одночасне skid-керування C/D

Базовий коміт: `ac0664a` (first-motion enable — див. `DAY44-FIRST-MOTION-INSTALL.md`)  
Рішення FC: `DAY44-FC-MOTOR-TEST-SIMULTANEOUS.md` — dual Motor Test **неможливий**; патч Owner dual MT **не ставити**.

## Мета після допуску

1. Одночасне обертання вивішених C+D через штатний skid (`UGVTRACTN1` → `set_steering_and_throttle(0, duty)`).
2. Фіксація RPM / duty / Im / Ib / fault обох VESC.
3. Підтвердження напрямку «вперед».
4. Штатна зупинка обох.
5. Окремий аварійний STOP під час обертання.
6. Повернення в захищений стан.
7. Конкретний допуск до короткого прямолінійного виїзду без вантажу.

Автономний `DUTY_LIMIT=0.02` і VESC conf — **без змін**. Індивідуальні Motor Test / попередні аудити — **не повторювати**.

## Мінімальне необхідне оновлення (до встановлення)

Щоб Owner міг TX milliduty `UGVTRACTN1` (одночасний skid), потрібно:

1. Розгорнути пакет first-motion (`owner_wiring` / transport) у `UGV_FIRST_MOTION_ROOT` (зараз на live **немає** цих файлів у payload).
2. Переконатись, що немає `TRACTION.lock`.
3. Увімкнути `--first-motion-traction` у `ugv-hmi` unit (зараз **вимкнено**).
4. **Перезапуск Owner** лише після окремого допуску й підтвердження фізичних умов нижче.

**Не** входить у оновлення: `patch_service_dual_mt.py`, зміна Lua 0.02, зміна VESC, обхід STOP/inhibit.

Скрипт готовності (без руху за замовчуванням):  
`evidence/run_skid_hung_acceptance.py --prepare-only`

## Фізичні умови ПЕРЕД перезапуском Owner

Підтвердити оператором (чеклист):

- [ ] Колеса **вивішені** (або чітко позначено «на землі — лише після окремого outing-допуску»)
- [ ] STOP у руці / GPIO доступний
- [ ] Inhibit присутній
- [ ] Стенд у захисті: DISARMED, APPLY 999/999, SERVICE off, STOP latch
- [ ] Зона чиста; ніхто під платформою
- [ ] Немає активного Motor Test / RELEASE keep
- [ ] Оператор готовий негайно натиснути STOP при нештатній поведінці

Без цього чеклиста Owner **не перезапускати**.

## Умови руху після встановлення (окремий допуск на тест)

Для hung skid creep:

- `UGVB_SERVICE=0` (вийти з WEB MANUAL SERVICE=3)
- MANUAL mode, ARMED лише після RELEASE і допусків профілю
- milliduty ≤ **200** (|duty| ≤ **0.02**)
- RPM mismatch фіксувати; **не** компенсувати навмання
- Після тесту: cutoff/STOP → DISARMED → APPLY → SERVICE/WEB MANUAL захист за штатною процедурою

## Форма допуску на встановлення

```
INSTALL_ADMISSION_SKID_SIMULTANEOUS
base: 38b7322 (або наступний doc commit)
install_dual_mt_patch: NO
install_first_motion_traction: YES (requested)
lua_duty_0.02: unchanged
vesc: unchanged
physical_pre_restart: ________ (operator initials)
wheels_hung: ________
stop_in_hand: ________
operator: ________  date: ________
```

## Форма допуску на hung тест (після install)

```
HUNG_SKID_ACCEPTANCE
base: <sha після install>
both_spin: ____
same_sign_forward: ____
normal_stop: ____
estop_during_spin: ____
rpm_mismatch_noted: yes (no blind trim)
protected_after: ____
operator: ________  date: ________
```

## Допуск на перший короткий виїзд

Лише після hung PASS + E-STOP PASS; окрема форма в `DAY44-DUAL-HUNG-ACCEPTANCE.md` (оновлена під skid).
