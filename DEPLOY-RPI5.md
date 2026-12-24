# Розгортання Web HMI Beta 1.0 на Raspberry Pi 5

Пакет: `BETA1-LINUX/`  
База: `a6af0b2f8b3257260d18c4de28d3a4ef769480af`  
Гілка підготовки: `integration/ugv-beta1-telemetry-demo`  
Інтеграційна база телеметрії: `01bc970a56e019483e3088d8806c51d92fdb3db1`
Контрольна точка ПЗ: `47b136d418d28eec0912fb0850be4d7c6b5872e6`

Цей документ описує **майбутнє контрольоване встановлення**. У поточному завданні ПЗ на реальний RPi5 не ставилось, фізичний UGV не підключався, LIVE не активувався.

Симулятор не є доказом фізичного приймання ровера.

## Межі

- Профіль лише `DEMO`.
- Немає доступу до Pixhawk, CAN, GPIO, VESC і serial.
- Не запускати другий LIVE Owner.
- Не змінювати чинні `ugv-hmi`, nginx-сайт HMI, Lua, параметри Pixhawk/VESC.
- Немає автоматичного ARM, START, RELEASE і переходу в LIVE після встановлення, запуску чи перезапуску.
- Встановлення не змінює інтегрований API.md; перед встановленням звірити SHA-256 із MANIFEST.md та перевірити повний PACKAGE-SHA256SUMS через build-package.py --verify.

## Склад

Див. `BETA1-LINUX/MANIFEST.md`, `BETA1-LINUX/RELEASE-DEMO.md`
і `BETA1-LINUX/DEPENDENCIES.md`.

Підготувати один перевірений архів з актуального інтеграційного checkout
(без обладнання, служб, runtime, токенів і старого checkout):

```bash
python3 BETA1-LINUX/bin/build-package.py --archive ugv-beta1-demo.tar.gz
```

В окремій порожній папці розпакувати архів і перевірити:
```bash
python3 BETA1-LINUX/bin/build-package.py --verify
```

Тільки після окремого допуску перейти до реальної інсталяції. Архів
містить вихідні файли, не Python wheels; залежності потрібні окремо.

На Pi після допуску:

| Шлях | Зміст |
|---|---|
| `/opt/ugv-beta1` | Backend, Frontend, Simulator, Linux-обгортка |
| `/etc/ugv-beta1` | `demo.env`, токени ролей, окремі `operator.env` / `engineer.env` / `simulator.env` |
| `/var/lib/ugv-beta1` | дані Backend і `brakes.sqlite` калібрування |
| `/etc/systemd/system/ugv-beta1-*` | служби DEMO |
| `/etc/nginx/sites-available/ugv-beta1-demo.conf` | окремий HTTPS listener, не заміна чинного сайту |

Користувач служби: `ugvbeta1` без `dialout`.

Порти loopback: Backend `5051`, Frontend `8765`. Чинний HMI лишається на своїх портах gunicorn/nginx.

## Порядок контрольованого встановлення

Виконувати лише після окремого допуску на конкретний Pi.

1. Звірити, що serial Owner один і чинні служби працюють як раніше.
2. Переконатися, що порти `5051` і `8765` вільні.
3. Зняти backup: `BETA1-LINUX/bin/backup.sh`.
4. Створити файл допуску `/etc/ugv-beta1/CONTROLLED-INSTALL-ADMITTED`.
5. Встановити без старту служб:

```bash
sudo bash BETA1-LINUX/bin/install.sh --apply
```

6. Переглянути unit-файли і `systemd-analyze verify`.
7. Підставити фактичну адресу Pi та TLS у nginx-чернетку. Не змінювати чинний сайт `443`.
8. `nginx -t` і лише після успіху окремий reload.
9. Запуск лише в погодженому вікні:

```bash
sudo systemctl start ugv-beta1-demo.target
sudo UGV_BETA1_USE_SYSTEMD=1 bash /opt/ugv-beta1/BETA1-LINUX/bin/status-demo.sh
```

Очікуваний стан після старту: `transport=DEMO`, `armed=false`, тяга вимкнена. ARM виконує лише оператор окремою дією. Інженерний вхід описано в `BETA1-LINUX/ENGINEERING-AUTH.md`. Код інженера в документацію і чат не записується.

Скрипт `install.sh` відмовляє в `--enable-units`: автозапуск після reboot у цьому пакеті не вмикається.

## Зупинка

```bash
sudo systemctl stop ugv-beta1-demo.target
```

Або без systemd, у лабораторному Linux:

```bash
bash BETA1-LINUX/bin/stop-demo.sh
```

## Rollback

`BETA1-LINUX/BACKUP-ROLLBACK.md`

## Офлайн-перевірка

Мінімальна перевірка виконується в доступному Linux без Pi:

```bash
bash BETA1-LINUX/bin/check-offline.sh
```

Неперевірені пункти фіксуються в `BETA1-LINUX/OFFLINE-CHECK.md` і `OPEN-QUESTIONS.md`.

## Заборонено в цьому пакеті

- `LIVE`
- встановлення без backup
- підміна чинного HTTPS HMI
- другий процес, що відкриває serial Pixhawk
- merge у `main`
