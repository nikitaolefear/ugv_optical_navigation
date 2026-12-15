# DAY44 — фізичний Motor Test після усунення PreArm VisOdom

Базовий коміт: `39a4f21`

## 1. Стенд і готовність

| Перевірка | Результат |
| --- | --- |
| Inhibit / STOP latch / movement | true / true / false |
| WEB MANUAL + ExternalNav TX | PASS (`VALID_POSE`, sentΔ>0) |
| PreArm / Vision healthy | PASS (після TX; свіжих `VisOdom: not healthy` немає) |
| Ліміти MT | 15% / 5 с / duty abort **0.02** (не послаблено) |
| Незалежний STOP | доступний; під час прогону спрацював `GPIO_PRESSED` |

Операторський допуск: motors reconnected / platform secured / STOP in hand.

## 2. Lua fix перед повторним MT

Попередній прогін (до fix): `Throttle armed` → `Throttle disarmed` ≈ **60 ms**, RPM≈0 — Lua WEB MANUAL при `arming:is_armed()` робив APPLY+cutoff+disarm.

Встановлено `ugv_brake_mt_release.lua` SHA `7df64b67…` (було `bcd21b2f…`):

- ARM дозволено лише з активним `UGVSRVMT01` **або** свіжим RELEASE lease;
- `Scripting: restarted` підтверджено;
- Owner: MT permit burst + re-assert після KEEP.

Докази: `evidence/lua-arm-mt-fix-install.json`, `evidence/ugv_brake_mt_release.lua`.

## 3. SERVICE + RELEASE

| Поле | Значення |
| --- | --- |
| SERVICE MODE | ENTERED (штатний) |
| SERVO5/6 PWM | **2000 / 2000** |
| `brake_command` | RELEASE |
| `mechanical_brake_state` | UNCONFIRMED (лише PWM Pixhawk) |

Інструментальне відпускання обох каналів — **PASS**.

## 4. Motor Test C 5% / 1 с

| Поле | Значення |
| --- | --- |
| MOTOR_TEST_TX | ok (instance 3, throttle_type 0) |
| STATUSTEXT | `Throttle armed` → `Throttle disarmed` |
| Вікно ARM | **≈ 1.35 с** (не ~60 ms) |
| RPM peak | **0.0** |
| \|duty\| peak | **0.02698** (> 0.02) |
| I peak | **9.84 A** |
| fault | 0 |
| Оберт | НІ |
| premature ARM | НІ |
| duty abort | **ТАК** |

Ескалація 10%/15% і Motor Test D — **не виконувались** (за процедурою: не піднімати команду навмання після abort).

### Локалізація

1. Блокер VisOdom PreArm — усунутий (TX у SERVICE).
2. Блокер Lua ~60 ms disarm — усунутий (ARM тримається на тривалість команди).
3. На C 5%/1с з’явився вимірюваний **duty > ±0.02** і **високий струм при RPM=0** → картина stall / привід не вільний; спрацював захист duty abort; SERVICE завершено `GPIO_PRESSED`.
4. COMMAND_ACK / SERVO_OUTPUT_RAW у журналі цього кроку майже відсутні (залишились MOTOR_TEST_TX, ARM_STATE, STATUSTEXT).

Докази: `evidence/physical-mt-duty-abort.json`, `evidence/physical-mt-run.log`, `evidence/pre-mt-verify.json`.

## 5. Захищений стан після завершення

| Поле | Значення |
| --- | --- |
| SERVICE | inactive |
| Armed | DISARMED |
| Гальма | APPLY **999 / 999** |
| STOP / movement | true / false |
| VESC | без змін конфігурації |
| Захисти | не обходилися |

## 6. Висновок

- Ланцюг SERVICE → RELEASE 2000/2000 → DO_MOTOR_TEST → soft_armed тепер **тримає ARM** на час команди.
- Фізичне контрольоване обертання **не підтверджено**: duty abort на першому кроці C 5%.
- Подальше підвищення throttle **заборонене** до усунення причини stall (механіка гальм / вільність колеса) без послаблення duty ±0.02.

## GitHub

Tip гілки після коміту цього звіту та evidence.
