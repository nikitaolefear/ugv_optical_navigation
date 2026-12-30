# OPERATOR · CURSOR №1 / №29.4 · Owner packages

Цей агент Pi не чіпає. Фізичний apply — Codex, окремий допуск.

## Рекомендоване встановлення

```
python3 BETA1-OWNER-COMBINED-29.4/ugv-beta1-owner-combined-installer.py verify
python3 BETA1-OWNER-COMBINED-29.4/ugv-beta1-owner-combined-installer.py preflight
python3 BETA1-OWNER-COMBINED-29.4/ugv-beta1-owner-combined-installer.py apply
```

Порядок усередині: 29.2, потім 29.3. Owner не перезапускається.

Якщо ставити окремо:

1. `BETA1-OWNER-MISSION-IPC-29.2`
2. `BETA1-NAV-BOOT-29.3`

Не копіювати `hold_runner.py` з payload 29.3 поверх уже встановленого 29.2.

## Rollback

Спочатку 29.3, потім 29.2. Або combined rollback.

Незалежний rollback 29.2 після 29.3 відмовляє `REFUSE_ROLLBACK_WOULD_DROP_NAV_BOOT`.
Незалежний rollback 29.3 після пізнішого 29.2 відмовляє `REFUSE_ROLLBACK_WOULD_DROP_MISSION_IPC`.
