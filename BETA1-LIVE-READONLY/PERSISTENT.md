# Постійний LIVE_READONLY — локальний кандидат

Не виконувати на Pi до окремого допуску. Остаточний пакет має містити
погоджений Frontend Cursor №1 та перевірені залежності Flask і Gunicorn.
Не використовувати staging-інсталятор з `--apply`.

## Після погодження

1. Перевірити, що 8444 вільний; штатно завершити лише старий ручний
   LIVE_READONLY launcher і перевірити, що 5052 та 8766 звільнилися.
   DEMO, фізичний Owner та його HMI не зупиняти.
2. Зберегти попереднє посилання `current`, якщо воно існує, та конфігурацію
   тільки цього сайту/target. Після зупинки старого LIVE_READONLY зберегти
   його каталог даних у root-only backup. Не копіювати токени в реліз.
3. Розпакувати перевірений реліз у root-owned каталог
   `/opt/ugv-beta1-readonly/releases/<SHA>` зі збереженням структури репозиторію.
   Підготувати `/opt/ugv-beta1-readonly/venv` із перевірених залежностей.
   Створити, якщо відсутній, каталог
   `/var/lib/ugv-beta1/live-readonly/backend-data` з власником
   `ugvbeta1:ugvbeta1` і режимом `0700`. Наявні дані не перезаписувати.
4. Спрямувати `/opt/ugv-beta1-readonly/current` на каталог релізу.
   Встановити чотири файли `systemd/` в `/etc/systemd/system/`.
   Не змінювати дозволи `/etc/ugv-beta1`: systemd читає `EnvironmentFile`
   до запуску процесу від `ugvbeta1`. Frontend отримує лише операторський
   токен, адаптер — лише simulator. Процеси не бачать каталог секретів.
5. Виконати `sudo systemctl daemon-reload`, потім
   `sudo systemctl enable --now ugv-beta1-live-readonly.target`.
   Перевірити статус усіх трьох служб і loopback binding 5052/8766.
   За відсутності Owner не підміняти дані DEMO: очікується UNKNOWN/STALE.
6. Підставити погоджені TLS-файли в nginx-приклад та створити окремий
   `htpasswd`. Активувати тільки конфігурацію 8444 і виконати
   `sudo nginx -t && sudo systemctl reload nginx`. Конфігурації 443/8443
   не редагувати. Перевірити доступ через 8444 та `409 readonly` на
   операторський POST; фізичні команди не надсилати.

## Відкат

Зупинити `sudo systemctl stop ugv-beta1-live-readonly.target`. Повернути
`current` на попередній реліз і запустити той самий target. При відкаті
першої активації вимкнути target (`sudo systemctl disable
ugv-beta1-live-readonly.target`), прибрати лише новий сайт 8444 і виконати
`sudo nginx -t && sudo systemctl reload nginx`. За потреби повернути
попередній окремий launcher. Не відновлювати старі копії журналів поверх
поточних записів. DEMO, `/etc/ugv-beta1` і фізичний Owner не змінювати.
