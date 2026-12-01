# CURSOR | DAY 30 — доступ агента до sudo (підготовка)

Дата: 30.11.2026. **Sudoers на Pi не змінювався.** Пароль ніде не зберігається.

## 1. Факти з живої системи

| Параметр | Значення |
|---|---|
| Користувач | `ugvs2` |
| `sudo -l` | `(ALL : ALL) ALL` + `NOPASSWD` лише `/usr/local/libexec/ugv-pixhawk-owners ""` |
| `Defaults` | `timestamp_type=global` (`/etc/sudoers.d/010_global-tty`) |
| `timestamp_timeout` | у файлах не перевизначено → типово Debian **15 хв** |
| Існуючий зразок | root:root `0755`, `NOSETENV`, порожній argv `""` |

Під час роботи агента `sudo -n true` / `systemctl` уже проходили **завдяки чинному timestamp-кешу**, а не через `NOPASSWD: ALL`.

Скрипти в `/home/ugvs2/day30-web-ready-fix/` зараз **writable ugvs2** — **непридатні** для NOPASSWD (ризик підміни).

## 2. Варіант A — `sudo -v` + кеш (без зміни sudoers)

**Підходить для рутини вже зараз.**

1. Оператор один раз на вікно робіт (інтерактивно):

```bash
ssh -t raspberrypi sudo -v
```

2. Агент далі використовує лише `sudo -n …` (BatchMode). Поки кеш живий — пароль не питається.
3. За ~12 хв роботи агент може спробувати `sudo -n -v` (подовжує кеш **лише якщо** він ще валідний). Якщо `sudo -n -v` падає — знову потрібен крок 1.
4. `timestamp_type=global` ⇒ кеш спільний для всіх сесій `ugvs2` (Cursor SSH і ваш термінал).

### Постійна SSH-сесія (ControlMaster) на Windows

Додати в `%USERPROFILE%\.ssh\config` (за бажанням оператора):

```
Host raspberrypi
    HostName 192.168.110.59
    User ugvs2
    ControlMaster auto
    ControlPath ~/.ssh/cm-%r@%h:%p
    ControlPersist 8h
```

Відкрити master + одразу оновити sudo-кеш:

```bash
ssh -O check raspberrypi 2>nul || ssh -fN raspberrypi
ssh -t raspberrypi sudo -v
```

**Обмеження:** кеш згорає через ~15 хв бездіяльності sudo; `sudo -k` / reboot скидає. Не обходить погодження фізичних тестів / RELEASE / ARM / тяги.

## 3. Варіант B — вузький NOPASSWD (чернетка, потребує погодження)

Каталог чернетки: `DAY 30/sudo-agent/`.

### Мінімальний список (захист від підміни)

Усі виконувані файли — **лише** `/usr/local/libexec/ugv-day30/…`, власник `root:root`, режим `0755` / sealed `0644`.  
Шляхи з `/home/ugvs2` і `/tmp` у sudoers **не** включати.

| Команда / обгортка | Призначення |
|---|---|
| `/usr/bin/systemctl start\|stop\|restart\|is-active\|status\|cat ugv-hmi.service` | HOLD-only Owner |
| `/usr/bin/systemctl daemon-reload` | після drop-in |
| `/usr/local/libexec/ugv-day30/clear-backend-sock ""` | стейл `backend.sock` |
| `…/install-web-ready-fix` `""` / `--rollback` | погоджені встановлення |
| `…/install-rc-receiver-blocker` `""` / `--rollback` | діагностичний патч |
| `…/bench-ready-only` `ready` / `prepare` / `restore` | READY-зонд **без** RELEASE |
| `/usr/bin/journalctl -u ugv-hmi.service --no-pager -n 200` | читання журналу |

Файл: `sudo-agent/ugv-day30-agent.sudoers.draft`  
Встановлення libexec (без sudoers): `sudo bash DAY\ 30/sudo-agent/install-libexec.sh`  
З sudoers лише після ОК: той самий скрипт з `--with-sudoers` + `visudo -cf`.

### Явно поза списком

- `NOPASSWD: ALL`
- довільний `/usr/bin/python`, `/bin/bash`, редактори
- `systemctl` для інших unit, окрім перелічених
- будь-які команди ARM / WEB RELEASE / Lua FTP / увімкнення тяги
- скрипти з home/`/tmp`

## 4. Рекомендація

1. **Негайно:** варіант A (`sudo -v` на старт вікна + ControlMaster).  
2. **Після вашого OK:** встановити libexec, потім — sudoers draft.  
3. Фізичні випробування, RELEASE, ARM, тяга — як і раніше лише за окремим допуском і вашим часом.

## 5. Команди оператора (погодження sudoers — ще НЕ виконувати)

```bash
# 1) лише libexec (можна окремо)
scp -r "DAY 30/sudo-agent" raspberrypi:/home/ugvs2/
ssh -t raspberrypi "sudo bash /home/ugvs2/sudo-agent/install-libexec.sh"

# 2) після рев’ю draft:
ssh -t raspberrypi "sudo bash /home/ugvs2/sudo-agent/install-libexec.sh --with-sudoers"
ssh -t raspberrypi "sudo -k; sudo -n /usr/local/libexec/ugv-day30/clear-backend-sock; echo ok"
```

Відкат sudoers: `sudo rm /etc/sudoers.d/ugv-day30-agent` (після погодження).
