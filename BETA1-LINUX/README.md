# Linux-пакет Web HMI Beta 1.0

Обгортка для подальшого контрольованого встановлення на Raspberry Pi 5. Поточний репозиторій містить найновішу інтегровану DEMO-версію з виправленнями Frontend.

Інструкція: [`../DEPLOY-RPI5.md`](../DEPLOY-RPI5.md).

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

## Скрипти

| Скрипт | Дія |
|---|---|
| `bin/install.sh` | dry-run / staging / `--apply` лише після допуску |
| `bin/start-demo.sh` | запуск Backend, ізольованого Owner, Frontend |
| `bin/stop-demo.sh` | зупинка |
| `bin/status-demo.sh` | стан і заборона `/owner/*` на Frontend |
| `bin/backup.sh` | backup |
| `bin/rollback.sh` | rollback |
| `bin/check-offline.sh` | мінімальна офлайн-перевірка |
