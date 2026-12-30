# OPERATOR · CURSOR №1 / №29.4 · Gateway

Цей агент Pi не чіпає.

## Локальна перевірка

```
python BETA1-GATEWAY-LIVE-29.4/ugv-beta1-gateway-live-installer.py verify
wsl -d Ubuntu-24.04 -- python3 BETA1-GATEWAY-LIVE-29.4/tests/test_gateway_live_29_4.py -v
```

## Майбутній apply (лише Codex)

Спочатку Owner-пакети 29.2 і 29.3. Потім Gateway:

```
python3 ugv-beta1-gateway-live-installer.py preflight
python3 ugv-beta1-gateway-live-installer.py apply
```

Після apply потрібен окремо допущений restart `ugv-command-gateway.service` з додатковими аргументами `--live-socket --live-uid --live-gid`. `--enable-live` лише окремим допуском.

Не змінювати Owner unit цим пакетом.
