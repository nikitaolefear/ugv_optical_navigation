# Backup і rollback Linux-пакета Beta 1.0

LIVE не активується. Чинні служби HMI та серійний Owner не зупиняються цими скриптами.

## Backup перед контрольованим встановленням

```bash
sudo bash /opt/ugv-beta1/BETA1-LINUX/bin/backup.sh /var/backups/ugv-beta1/<stamp>
```

Зберігаються:

- `/opt/ugv-beta1`
- `/etc/ugv-beta1` (`demo.env`, `tokens.env`, `operator.env`, `engineer.env`, `simulator.env`, права 0640)
- `/var/lib/ugv-beta1`, включно з `backend-data/brakes.sqlite`
- каталог `BETA1_DATA`, якщо лабораторний запуск тримає дані поза `/var/lib`
- окрема копія `brakes.sqlite`, якщо файл уже створено
- unit-файли `ugv-beta1-*`
- чернетка nginx `ugv-beta1-demo.conf`, якщо її вже скопійовано

`brakes.sqlite` містить ревізії незалежного калібрування SERVO5/SERVO6. Без цього файла після rollback Backend створить демонстраційну ревізію 1 з типовими PWM.

Архів із токенами не публікувати.

## Rollback

```bash
sudo bash /opt/ugv-beta1/BETA1-LINUX/bin/rollback.sh /var/backups/ugv-beta1/<stamp>
```

Rollback зупиняє лише `ugv-beta1-*`, відновлює файли пакета, дані Backend і `brakes.sqlite`, потім виконує `daemon-reload`. Units лишаються зупиненими. Автоматичного ARM, START, RELEASE і переходу в LIVE немає.

Якщо пакет ще не ставився на Pi, rollback не потрібен: достатньо не копіювати файли на пристрій.
