# DAY44 — допуск на підключення двигунів

Базовий коміт: `c65c982`

Перед будь-яким UGVTRACTN1 / hung / виїздом.

## Мета

Безпечно підключити силові кола C/D після знеструмлення, не змінюючи VESC conf і duty 0.02.

## Чеклист оператора (знеструмлення → підключення → подача)

1. STOP у руці / GPIO доступний  
2. Owner: DISARMED, APPLY 999/999, SERVICE off, STOP latch, inhibit  
3. **Знеструмити силову частину** (тяга / VESC power)  
4. Підтвердити відсутність напруги на силових клемах  
5. Підключити двигуни C/D (штатна силова схема; без змін VESC параметрів)  
6. Візуально перевірити полярність / фіксацію роз’ємів  
7. Колеса **вивішені** або механічно заблоковані до hung-допуску  
8. Подати силове живлення  
9. Дочекатись VESC idle (fault=0, duty≈0, RPM≈0)  
10. Підпис оператора нижче  

```
MOTOR_RECONNECT_ADMISSION
base: c65c982
power_isolated_before_connect: ____
motors_connected: ____
power_restored: ____
vesc_conf_unchanged: YES
wheels_hung_or_locked: ____
stop_in_hand: ____
operator: ________  date: ________
```

**Без цього допуску** — не RELEASE для first-motion, не hung skid, не виїзд.

Після підпису: `evidence/confirm_fm_ready_after_reconnect.py` (готовність FIRST MOTION).
