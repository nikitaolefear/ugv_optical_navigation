# Backup і rollback Linux-пакета Beta 1.0

LIVE не активується. Чинні служби HMI та серійний Owner не зупиняються цими скриптами.

## Backup перед контрольованим встановленням

```bash
sudo bash /opt/ugv-beta1/BETA1-LINUX/bin/backup.sh /var/backups/ugv-beta1/<stamp>
```

Зберігаються:

- `/opt/ugv-beta1`
- `/etc/ugv-beta1` (токени, права 0640)
- `/var/lib/ugv-beta1`
- unit-файли `ugv-beta1-*`
- чернетка nginx `ugv-beta1-demo.conf`, якщо її вже скопійовано

Архів із токенами не публікувати.

## Rollback

```bash
sudo bash /opt/ugv-beta1/BETA1-LINUX/bin/rollback.sh /var/backups/ugv-beta1/<stamp>
```

Rollback зупиняє лише `ugv-beta1-*`, відновлює файли пакета і виконує `daemon-reload`. Units лишаються зупиненими. Автоматичного ARM, START, RELEASE і переходу в LIVE немає.

Якщо пакет ще не ставився на Pi, rollback не потрібен: достатньо не копіювати файли на пристрій.
