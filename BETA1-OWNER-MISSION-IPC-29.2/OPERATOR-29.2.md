# OPERATOR · CURSOR №1 / №29.2

Пакет підготовлений локально. Цей агент Pi не чіпає.

## Не робити зараз

- не SSH на Pi
- не apply / rollback на Pi
- не restart `ugv-hmi.service`
- не ARM, RELEASE, START, motion
- не змінювати Pixhawk, камеру, marker map, HMI, protected drop-in

Codex виконує №28.3. Фізичний apply цього пакета — окремий допуск після 28.3.

## Локальна перевірка

```
python BETA1-OWNER-MISSION-IPC-29.2/ugv-beta1-owner-mission-ipc-installer.py verify
python BETA1-OWNER-MISSION-IPC-29.2/tests/test_motion_ipc_29_2.py -v
```

Очікування: `VERIFY_OK`, `NO_INSTALL`, `PI_UNCHANGED`, 16 тестів OK.

## Майбутній apply (лише Codex, окремий допуск)

На Pi, після того як heartbeat gate уже стоїть або installer сам підніме `< 1` до `< 1.5`:

Рекомендований порядок: 29.2, потім 29.3. Або `BETA1-OWNER-COMBINED-29.4`.

```
python3 ugv-beta1-owner-mission-ipc-installer.py preflight
python3 ugv-beta1-owner-mission-ipc-installer.py apply
```

Потрібен окремо допущений restart Owner, інакше процес тримає старий код у пам’яті.

`current-hold-only` після apply як і раніше не дає `MOTION_*`. Для LIVE motion потрібен окремий місійний або first-motion профіль.

## Rollback

```
python3 ugv-beta1-owner-mission-ipc-installer.py rollback
```

Повертає файли з `/var/tmp/ugv-beta1-owner-mission-ipc-backup`. Owner не рестартує.
