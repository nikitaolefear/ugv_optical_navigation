# Офлайн-перевірка Linux-пакета

Дата: 22.12.2026  
Середовище: WSL2 Ubuntu 24.04.5 LTS, x86_64, Python 3.12.3, systemd PID 1.  
Raspberry Pi 5, ARM64 і Debian 13 у цьому прогоні **не використовувались**.

Команда:

```bash
bash BETA1-LINUX/bin/check-offline.sh
```

## Результат

`PASS_WITH_UNVERIFIED_MARKS`

| Перевірка | Результат |
|---|---|
| `bash -n` усіх скриптів | PASS |
| `py_compile` Linux-запускачів | PASS |
| `systemd-analyze verify` unit-файлів із лабораторними шляхами | PASS |
| Flask 3.1.3 | PASS, колеса розпаковано; `python3-venv` у цьому WSL відсутній |
| Старт Backend + ізольований Owner + Frontend | PASS |
| `GET /state`: `transport=DEMO`, `armed=false`, тяга вимкнена | PASS |
| Після повторного старту: `STOPPED`, `stop=true` | PASS |
| Frontend HTTP 200 | PASS |
| Frontend `/api/beta1/owner/request` → 403 | PASS |
| Simulator Owner без serial/CAN fd | PASS |
| Staging `install.sh --staging` без старту служб | PASS |
| Windows DEMO функціональні сценарії | не повторювались |

Після першого лабораторного старту стан був `IDLE` / DISARMED. Після повторного старту Backend штатно виставив STOP. Автоматичного ARM, START, RELEASE і LIVE не було.

## Неперевірено

- Raspberry Pi 5 ARM64
- Debian 13
- встановлення `python3-venv` / pip на цільовій ОС
- `systemctl start/enable` на Pi
- nginx TLS і reload на Pi
- фактична IPv4-адреса чинного HTTPS HMI
- фізичний UGV, Pixhawk, CAN, GPIO, VESC

Симулятор не є фізичним прийманням ровера.
