# OPERATOR · CURSOR №1 / №29.3

Пакет підготовлений локально. Цей агент Pi не чіпає.

## Не робити зараз

- не SSH на Pi
- не apply / rollback на Pi
- не restart `ugv-hmi.service`
- не ARM, RELEASE, START, motion
- не вмикати TX
- не писати `alignment-verified.json`
- не змінювати Pixhawk, камеру, marker map, HMI, protected drop-in

Фізичний apply — окремий допуск Codex.

## Локальна перевірка

```
python BETA1-NAV-BOOT-29.3/ugv-beta1-nav-boot-installer.py verify
python BETA1-NAV-BOOT-29.3/tests/test_nav_boot_29_3.py -v
```

Очікування: `VERIFY_OK`, `NO_INSTALL`, `PI_UNCHANGED`, 17 тестів OK.

## Майбутній apply (лише Codex, окремий допуск)

На Pi, heartbeat gate має лишитися `< 1.5`. Рекомендований порядок: спочатку 29.2, потім 29.3. Або єдиний пакет `BETA1-OWNER-COMBINED-29.4`.

```
python3 ugv-beta1-nav-boot-installer.py preflight
python3 ugv-beta1-nav-boot-installer.py apply
```

Apply не перезапускає Owner. Зміна з’являється після окремо допущеного restart.

Rollback:

```
python3 ugv-beta1-nav-boot-installer.py rollback
```

## SRC2 після apply

Тимчасовий операторський overlay лишається процедурою статичного приймання.

1. Origin як раніше.
2. SRC2 overlay з `--navigation-readback --local-ekf-bench-action src2`.
3. Чекати до 90 с.
4. Успіх: `local_ekf_setup=SRC2_SOURCE_SET_CONFIRMED` і свіжий STATUSTEXT `S3SRC1 1 <fc_ms>`.
5. ACK без свіжого `S3SRC1 1` — не PASS.
6. Префікс `S3SRC1` після успіху очікуваний.
7. Postcheck: `BETA1-NAV-BOOT-29.3/op_window_postcheck.py src2`.
8. TX під час SRC2 лишається false. Alignment на цьому кроці не вимагається.

`GET /api/nav-boot` показує гейти. `current-hold-only` origin/SRC2 не запускає.

## Alignment після холодного старту

`RECORD_BOOT_MISMATCH` очікуваний. Свіжа поза ID24 не є підтвердженням геометрії.

Спочатку лише читання:

```
python3 procedures/confirm_alignment_cold_boot.py
```

Очікування: `AWAITING_PHYSICAL_CONFIRMATION`, `alignment_verified=false`.

Запис лише після підтвердженої геометрії і всіх прапорців:

```
python3 procedures/confirm_alignment_cold_boot.py --apply-approved --physical-home-and-heading-confirmed --i-have-live-admission
```

Без цих прапорців файл не змінюється. TX на цьому кроці лишається вимкненим.

## HOME після холодного старту

```
python3 procedures/confirm_home_cold_boot.py
```

Потрібні `--navigation-readback` і origin 45/15/0. Якщо HOME збігається з origin: `HOME_CONFIRMED`. Якщо ні: `HOME_MISMATCH` і окремо допущений `--local-ekf-bench-action home`. Цей скрипт HOME не пише.

Після HOME Owner повернути в `current-hold-only`.
