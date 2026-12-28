# Rollback LIVE_READONLY

Поточне вікно змін на Pi не створює, тому Pi rollback не потрібен.

## Локальний runtime

```bash
bash BETA1-LIVE-READONLY/bin/rollback.sh --local-runtime
```

Зупинити процеси Frontend, Backend LIVE_READONLY і адаптера. Fixture Owner зупиняється разом із перевіркою.

## Майбутній Pi rollback після допуску

1. Зупинити лише процеси/units LIVE_READONLY: Frontend, Backend, адаптер.
2. Не зупиняти `ugv-hmi`, nginx 443 і фізичний serial Owner.
3. Повернути попередній DEMO Simulator Owner і DEMO Frontend/Backend, якщо вони були активні.
4. Відновити backup `/opt/ugv-beta1`, `/etc/ugv-beta1`, `/var/lib/ugv-beta1`.
5. Перевірити: Owner ACTIVE, STOP latched, HOLD-only, SERVO5/6 = 999/999, один serial owner.
6. Перевірений DEMO installer лишається чинним пакетом відкату DEMO.

`rollback.sh` без `--local-runtime` зараз відмовляє, щоб не змінювати Pi.
