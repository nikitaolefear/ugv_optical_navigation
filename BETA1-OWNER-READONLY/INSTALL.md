# Встановлення Physical Owner Read-Only Adapter

Поточне вікно: лише локальна підготовка. На Raspberry Pi не встановлювати.

## Локальний staging

```bash
bash BETA1-OWNER-READONLY/bin/install.sh
bash BETA1-OWNER-READONLY/bin/install.sh --staging /tmp/ugv-beta1-readonly-trial
```

`--apply` завжди завершується `REFUSE_APPLY`.

## Майбутнє вікно після окремого допуску

Не виконувати зараз.

1. Read-only зріз: один serial Owner, STOP latched, HOLD-only, `movement_allowed=false`.
2. Backup чинного `ugv-hmi`, nginx 443 і `/etc/ugv-beta1`, без зупинки Owner.
3. Якщо DEMO Beta уже стоїть, зупинити лише `ugv-beta1-simulator-owner`. Фізичний Owner не зупиняти.
4. Покласти пакет у `/opt/ugv-beta1-readonly`.
5. Записати `/etc/ugv-beta1/live-readonly.env` з `config/live-readonly.env.example`.
6. Токени тримати окремо, не публікувати.
7. Backend слухає лише `127.0.0.1:5051`. Не займати gunicorn `8082` і nginx `443`.
8. Адаптер читає `8082`/`8084` методом GET. POST на Owner заборонений.
9. Стартувати адаптер лише після Backend. Simulator Owner не запускати разом з адаптером.
10. Перевірити `transport=LIVE_READONLY`, DISARMED, APPLY, PWM 999/999, traction false.

Units не enable автоматично. nginx 8443 лише після окремої перевірки. Чинний HTTPS HMI не замінювати.
