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


## Доповнення 24.12.2026 — інтеграція Telemetry Status

Інтеграційна база `01bc970a56e019483e3088d8806c51d92fdb3db1`.
Лабораторне середовище Debian 13 x86_64, Python 3.12.16, Flask 3.1.3, Node 24.24.0.
Фізичний UGV та Raspberry Pi недоступні.

- Backend API та статуси: 20/20 PASS (зокрема незалежні UNKNOWN, STALE, FAULT на /state та /telemetry).
- Модель симулятора: 6/6 PASS.
- Наскрізні місії симулятора HOME → M4 та M4 → M2: 2/2 PASS (39,070 с загалом). Перший запуск не стартував через відсутність Flask у дочірньому Python; повтор з ізольованими залежностями пройшов. ARM/START використовувались лише у синтетичних тестових процесах на loopback.
- Frontend: 3 синтаксичні перевірки JS; 3/3 тести логіки DOM з імітованим API.
- bash -n усіх Linux-скриптів і py_compile запускачів: PASS.
- Локальні start-demo/status-demo/stop-demo: PASS, HMI 200, Owner через Frontend 403, інженерна сесія не авторизована, brakes.sqlite присутня.
- Стан симулятора: DEMO, fresh=true, IDLE, armed=false, traction_allowed=false, APPLY, АКБ OK, VESC C/D IDLE; live_confirmed=false.
- У локальному запуску не надсилались ARM/START/RELEASE; тестові кадри та команди у програмних тестах не є фізичним рухом.
- Повний check-offline.sh не виконувався (netlink ss недоступний у контейнері), systemd/nginx на Pi не перевірені.
- Реальна ARM64, LIVE Owner, фізична АКБ, VESC, фізичний Sigma та безпека руху не підтверджені.
