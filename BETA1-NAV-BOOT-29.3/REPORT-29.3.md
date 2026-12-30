# REPORT · CURSOR №1 / №29.3

Доповнення автоматичної ініціалізації навігації після фізичних результатів №28.3.1.

Pi не змінювався. Owner не перезапускався. ARM / RELEASE / START / TX цим агентом не виконувались. Codex лишається виконавцем фізичного apply.

## Причина розбіжності ACK і S3SRC1

Lua `stage3_src_observer.lua` завжди друкує префікс `S3SRC1`. Активний набір — друге поле:

- `S3SRC1 0 <fc_ms>` = SRC1
- `S3SRC1 1 <fc_ms>` = SRC2
- `S3SRC1 2 <fc_ms>` = SRC3

Після 90 с остання мітка `S3SRC1` очікувана навіть після успішного перемикання. Старий postcheck чекав `startswith("S3SRC2")`, якого цей observer ніколи не дає. Тому FAIL вікна SRC2 не є доказом, що набір лишився SRC1. Сирий дамп другого поля 28.3.1 у цьому каталозі відсутній, тож живе значення set після ACK тут не перевіряється. Хибний матчер лишається хибним у будь-якому разі.

ACK `COMMAND_LONG` 42007 `param1=2` на ArduPilot Rover 4.7.2 означає лише те, що команда прийнята. `handle_command_set_ekf_source_set` для валідного 1..3 завжди повертає `MAV_RESULT_ACCEPTED`. Owner досі ставив `SRC2_ACK_ACCEPTED_SOURCE_UNVERIFIED` і зупинявся. ACK не є readback набору.

## Rover 4.7.2 `MAV_CMD_SET_EKF_SOURCE_SET`

- команда 42007
- param1: 1 = SRC1, 2 = SRC2, 3 = SRC3
- Owner надсилає param1=2
- `setPosVelYawSourceSet` записує `active_source_set` і не перевіряє наявність ExternalNav / VisOdom
- перемикання набору не вимагає TX
- pre-arm VisualOdom — окрема перевірка

## Три різні факти

| Факт | Достовірний сигнал | Не є доказом |
|---|---|---|
| Застаріла мітка | `S3SRC1 …` до команди або `age_s > 1.5` | свіжий вибраний набір |
| Вибраний набір | свіжий `S3SRC1 1 <fc_ms>` після ACK | ACK; префікс `S3SRC1` |
| Фактичне використання оптичної позиції | TX увімкнено, `sent>0`, і EKF POS_HORIZ або `LOCAL_POSITION_NED` | ACK; вибір SRC2; observe-only VALID_POSE |

## SRC2 і ExternalNav

Вибір SRC2 не залежить від TX, `alignment_verified` і свіжої пози ID24. Статичне приймання ExternalNav і далі вимагає підтвердженої геометрії поточного boot. Циклічна залежність була в процедурі приймання: хибний SRC2 FAIL блокував наступні кроки alignment/TX, хоча SRC2 TX не потребує. Рух лишається заблокованим: `current-hold-only`, STOP, inhibit, TX=false.

Після холодного старту `RECORD_BOOT_MISMATCH` очікуваний. `alignment_verified` не ставиться без підтвердженої геометрії.

## Що змінено

Пакет `BETA1-NAV-BOOT-29.3/`:

- після ACK Owner чекає `WAIT_SRC2_READBACK` до 10 с
- підтвердження лише свіжим `S3SRC1 1` після ACK → `SRC2_SOURCE_SET_CONFIRMED`
- інакше `BLOCKED_SRC2_SOURCE_UNCONFIRMED`
- GET `/api/nav-boot` збирає origin, SRC2, alignment, HOME, aiding
- HOME підтверджується readback HOME_POSITION = origin 45/15/0; запис HOME лишається `--local-ekf-bench-action home`
- alignment після reboot: існуюча процедура DAY 44 з явними прапорцями; без них запис не змінюється
- heartbeat gate `< 1.5` збережено
- postcheck більше не чекає префікс `S3SRC2`

`current-hold-only` як і раніше не запускає origin/SRC2. Автоматичний cold boot потребує окремо допущеного профілю origin/SRC2. Цей пакет додає достовірне підтвердження і статус готовності, без послаблення блокувань руху.

## Тести

```
python BETA1-NAV-BOOT-29.3/ugv-beta1-nav-boot-installer.py verify
python BETA1-NAV-BOOT-29.3/tests/test_nav_boot_29_3.py -v
```

17/17 OK. Локальний apply/rollback на тимчасовому дереві пройшов для heartbeat `hold_runner` і для 29.2 `hold_runner`. Heartbeat baseline SHA256 `e64eda9c06baa2d4ad249bff2005e022711ba8444a81dd288f3c25f55f0e27ca` і diagnostics baseline `adc044562fd4c7810cdbfe37171bcd82e8f08d4c336b4703ab50b901804c11db` відновлюються rollback.

## Інсталятор

`BETA1-NAV-BOOT-29.3/ugv-beta1-nav-boot-installer.py`

SHA256: `8f6f26a1b171746cb70cf4ace27c27fd1cb6387c7329f05edd0e536832628435`

Rollback відмовляє `REFUSE_ROLLBACK_WOULD_DROP_MISSION_IPC`, якщо після 29.3 уже стоїть 29.2, а backup 29.3 його не містить.

Команди: `verify | preflight | apply | status | rollback`

Не записує `alignment-verified.json`. Не перезапускає Owner.
