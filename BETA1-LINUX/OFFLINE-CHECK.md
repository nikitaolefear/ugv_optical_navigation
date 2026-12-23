# Офлайн-перевірка Linux-пакета

Дата: 23.12.2026  
Середовище: WSL2 Ubuntu 24.04.5 LTS, x86_64, Python 3.12.3, systemd PID 1.  
Raspberry Pi 5, ARM64 і Debian 13 у цьому прогоні **не використовувались**.  
Пакет на Raspberry Pi не встановлювався.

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
| Після лабораторного старту: `IDLE`, `stop=false` | PASS |
| Frontend HTTP 200 | PASS |
| Frontend `/api/beta1/owner/request` → 403 | PASS |
| Інженерний вхід Frontend доступний, сесія стартує як operator | PASS |
| Операторський токен на `/engineering/brakes/calibration` → 403 | PASS |
| `BETA1_DATA/brakes.sqlite` створено | PASS |
| Simulator Owner без serial/CAN fd | PASS |
| Windows DEMO наскрізні сценарії гальм | виконані окремо, у цьому Linux-прогоні не повторювались |

Автоматичного ARM, START, RELEASE і LIVE не було. Ізоляція DEMO від фізичного обладнання збережена: serial, CAN, GPIO, Pixhawk і VESC не відкривались.

## Неперевірено

- Raspberry Pi 5 ARM64
- Debian 13
- встановлення `python3-venv` / pip на цільовій ОС
- `systemctl start/enable` на Pi
- nginx TLS і reload на Pi
- фактична IPv4-адреса чинного HTTPS HMI
- фізичний UGV, Pixhawk, CAN, GPIO, VESC
- фізичний планшет Sigma A1035

Симулятор не є фізичним прийманням ровера. Браузерна емуляція Sigma A1035 не замінює фізичне приймання планшета.
