# Встановлення LIVE_READONLY

Поточне вікно: лише локальна підготовка. На Raspberry Pi не встановлювати.
Чинний Owner, serial, CAN, GPIO і фізичний командний контур не чіпати.
DEMO installer лишається окремим перевіреним пакетом.

## Локальний staging

```bash
bash BETA1-LIVE-READONLY/bin/install.sh
bash BETA1-LIVE-READONLY/bin/install.sh --staging /tmp/ugv-beta1-live-readonly-trial
```

`--apply` завжди завершується `REFUSE_APPLY`.

## Майбутнє вікно після окремого допуску

Не виконувати зараз.

1. Read-only зріз: один serial Owner, STOP latched, HOLD-only, `movement_allowed=false`.
2. Backup чинного `ugv-hmi`, nginx 443, DEMO Beta і `/etc/ugv-beta1`. Owner не зупиняти.
3. Покласти цей пакет окремо від DEMO installer.
4. Backend LIVE_READONLY слухає лише `127.0.0.1:5051`.
5. Frontend читає Backend, не fixtures.
6. Адаптер читає `8082`/`8084` методом GET. POST на Owner заборонений.
7. Якщо `8082/api/telemetry` повертає 401, зупинитись і надати сесію окремо. Не обходити автентифікацію.
8. Перевірити `transport=LIVE_READONLY`, DISARMED, APPLY, PWM 999, STOP як фізичний статус, `409 readonly` на всі операторські POST.

Units не enable автоматично. nginx 8443 лише після окремої перевірки. Чинний HTTPS HMI не замінювати.
DEMO one-file installer не запускати як LIVE_READONLY.
