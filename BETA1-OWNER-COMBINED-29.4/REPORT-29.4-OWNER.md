# REPORT · CURSOR №1 / №29.4 · Owner packages

Публікація пакетів Owner. Pi не змінювався.

## Пакети

| Пакет | Інсталятор SHA256 |
|---|---|
| `BETA1-OWNER-MISSION-IPC-29.2` | `70a01d6d133010949143d2ef0d47dc9d68972f253c0b618e712805532ca7c377` |
| `BETA1-NAV-BOOT-29.3` | `8f6f26a1b171746cb70cf4ace27c27fd1cb6387c7329f05edd0e536832628435` |
| `BETA1-OWNER-COMBINED-29.4` | `d89977375dc76e685e97f2426401d24fa68b597fdc9e0de647693774cbab2f29` |

## Сумісність

Обидва пакети змінюють `hold_runner.py`. Apply в будь-якому порядку зберігає `MOTION_OPERATIONS`, `/api/nav-boot` і heartbeat `< 1.5`.

Не копіювати payload `hold_runner.py` цілком: 29.3 payload не містить Mission IPC 29.2.

Незалежний rollback одного пакета після встановлення другого відмовляє, щоб не стерти чуже виправлення.

Рекомендований порядок: 29.2 → 29.3. Rollback: 29.3 → 29.2.

Або:

```
python3 ugv-beta1-owner-combined-installer.py apply
python3 ugv-beta1-owner-combined-installer.py rollback
```

## Тести

- 29.2: 16/16 OK
- 29.3: 17/17 OK
- сумісність 29.4: 3/3 OK
