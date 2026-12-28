# Rollback Physical Owner Read-Only Adapter

Поточне вікно змін на Pi не створює, тому Pi rollback не потрібен.

## Локальний runtime

```bash
bash BETA1-OWNER-READONLY/bin/rollback.sh --local-runtime
```

Зупинити процеси Backend LIVE_READONLY і адаптера. Fixture Owner зупиняється разом із перевіркою.

## Майбутній Pi rollback після допуску

1. Зупинити лише процеси/units read-only адаптера і LIVE_READONLY Backend.
2. Не зупиняти `ugv-hmi`, nginx 443 і фізичний serial Owner.
3. Повернути попередній DEMO Simulator Owner, якщо він був активний до read-only вікна.
4. Відновити backup `/opt/ugv-beta1`, `/etc/ugv-beta1`, `/var/lib/ugv-beta1`.
5. Перевірити: Owner ACTIVE, STOP latched, HOLD-only, SERVO5/6 = 999/999, один serial owner.

`rollback.sh` без `--local-runtime` зараз відмовляє, щоб не змінювати Pi.
