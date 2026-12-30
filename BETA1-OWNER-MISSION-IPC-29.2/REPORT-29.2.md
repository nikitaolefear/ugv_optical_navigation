# REPORT · CURSOR №1 / №29.2

Реалізація фізичного Mission IPC за прийнятим контрактом `OWNER-MISSION-IPC.md`.

Pi не змінювався. Owner не перезапускався. ARM / RELEASE / START на ровері не виконувались. Codex лишається виконавцем фізичного apply і зараз на №28.3.

## Результат

Підготовлено локальний пакет `BETA1-OWNER-MISSION-IPC-29.2/`:

- операції `MOTION_START`, `MOTION_PAUSE`, `MOTION_RESUME`, `MOTION_STOP`, `MOTION_STATUS` на наявному Unix IPC
- тонкий фасад `MotionIpc` над `ProductionTractionLoop` і `MissionOwner`
- ARM лишається окремим `ARM` / `ARM_READY` / `ARM_STATUS`
- upload маршруту лишається `MISSION_PREVIEW` / `MISSION_REQUEST` / `MISSION_STATUS`
- прихований START з `motion-admit.json` прибрано
- реверс чекає `|speed| <= 0.02`
- невідома швидкість не підставляється як `0.0`
- PAUSE не завершує місію як COMPLETE
- після COMPLETE first-motion можна знову стартувати в тому ж процесі Owner
- після STOP auto-resume немає
- єдиний власник MAVLink збережений
- `current-hold-only` як і раніше не реєструє motion ops
- heartbeat gate `< 1.5 с` збережено

## Тести

```
python BETA1-OWNER-MISSION-IPC-29.2/tests/test_motion_ipc_29_2.py -v
```

16/16 OK. Локальний installer apply/rollback на тимчасовому дереві пройшов. Heartbeat-patched `hold_runner` baseline SHA256 `e64eda9c06baa2d4ad249bff2005e022711ba8444a81dd288f3c25f55f0e27ca` відновлюється rollback.

## Інсталятор

`BETA1-OWNER-MISSION-IPC-29.2/ugv-beta1-owner-mission-ipc-installer.py`

SHA256: `70a01d6d133010949143d2ef0d47dc9d68972f253c0b618e712805532ca7c377`

Rollback відмовляє `REFUSE_ROLLBACK_WOULD_DROP_NAV_BOOT`, якщо після 29.2 уже встановлено 29.3. Рекомендований порядок: 29.2, потім 29.3, або єдиний `BETA1-OWNER-COMBINED-29.4`.

Команди: `verify | preflight | apply | status | rollback`

Не рестартує Owner. Не вмикає TX. Якщо live `mission_owner.py` не має унікальних сайтів Stage2/`0783e1f`, installer відмовляє `REFUSE_PATCH_SITE`. Якщо live first-motion hash не збігається з DAY 42 baseline і файл ще не patched, installer відмовляє `REFUSE_LIVE_HASH_MISMATCH`.

Backup: `/var/tmp/ugv-beta1-owner-mission-ipc-backup`

Зміна підхоплюється лише після окремо допущеного restart Owner.

## Контракт для Cursor №2

Актуальний файл: `OWNER-MISSION-IPC.md` (ревізія 29.2).

Поки пакет не встановлений на Pi, LIVE Backend має відхиляти START/PAUSE/RESUME.
