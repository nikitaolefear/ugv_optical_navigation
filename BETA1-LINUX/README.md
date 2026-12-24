# Linux-пакет Web HMI Beta 1.0

Обгортка для подальшого контрольованого встановлення на Raspberry Pi 5. Репозиторій містить інтегровану DEMO-версію гальмівної системи і статусів телеметрії АКБ/VESC: Web HMI, Backend, Simulator Owner і окремі PWM-канали.

Інструкція: [`../DEPLOY-RPI5.md`](../DEPLOY-RPI5.md).  
Інженерна авторизація: [`ENGINEERING-AUTH.md`](ENGINEERING-AUTH.md).

## Єдиний інтегрований DEMO-пакет

```bash
python3 BETA1-LINUX/bin/build-package.py --archive ugv-beta1-demo.tar.gz
```

Архів містить тільки файли повного checksum-маніфесту. Докладніше
[`RELEASE-DEMO.md`](RELEASE-DEMO.md). Для тесту підготовленого пакета
(з Flask 3.1.3, Linux, вільними локальними портами) використати
`python3 BETA1-LINUX/bin/verify-package.py`. Потрібен Python 3.12+.

## Швидкий лабораторний запуск у Linux

Не виконувати на Pi без окремого допуску. Не використовувати Windows-шляхи.

```bash
python3 -m venv BETA1-LINUX/.venv
BETA1-LINUX/.venv/bin/pip install -r BETA1-LINUX/requirements.txt
bash BETA1-LINUX/bin/start-demo.sh
bash BETA1-LINUX/bin/status-demo.sh
bash BETA1-LINUX/bin/stop-demo.sh
```

Профіль DEMO. Serial, CAN, GPIO, Pixhawk і VESC не відкриваються. ARM/START/RELEASE автоматично не надсилаються.

Після старту відкрийте `http://127.0.0.1:8765/`. Операторський екран не дає інженерних прав. Інженерний вхід описано в `ENGINEERING-AUTH.md`.

## Скрипти

| Скрипт | Дія |
|---|---|
| `bin/install.sh` | dry-run / staging / `--apply` лише після допуску |
| `bin/start-demo.sh` | запуск Backend, ізольованого Owner, Frontend |
| `bin/stop-demo.sh` | зупинка |
| `bin/status-demo.sh` | стан, заборона `/owner/*`, доступність інженерного входу, наявність `brakes.sqlite` |
| `bin/backup.sh` | backup разом із SQLite калібрування |
| `bin/rollback.sh` | rollback разом із SQLite калібрування |
| `bin/check-offline.sh` | мінімальна офлайн-перевірка |
