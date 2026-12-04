CODEX | DAY 31

# Відновлення базового HOLD-only

## Діагноз

Активний постійний drop-in
`/etc/systemd/system/ugv-hmi.service.d/zzzz-day30-4e59f5a.conf`
містить `--functional-brake-boot-id cef49ed0-a4cc-41fe-9d6e-c7026f7a2376`.
Поточний boot ID ядра — `1ac72003-e75a-413b-8dfe-065d6ddb1abd`.
Той самий старий UUID є в копії DAY 30. `ugv-hmi.service` enabled, але
поточного завантаження завершився з кодом 1 на перевірці в `hold_runner.py:379`.
Початковий drop-in має SHA256
`874de44cfc74d419e9fe0aee6d073d202118a6e9d61e2375213a620d4d3e751a`.

| Подія | Час UTC за journalctl |
| --- | --- |
| Перший запис ядра поточного завантаження | 2026-12-01 09:06:33 |
| systemd-tmpfiles-setup завершився | 09:06:34 |
| systemd запустив Owner | 09:06:37 |
| Owner відхилив boot ID | 09:06:38 |
| Перша синхронізація системного часу | 09:08:32 |

`/proc/stat btime` відповідає 09:07:58 UTC. Ранні записи журналу
передують синхронізації годинника, тому час старту наведено разом із
джерелом. Постійного журналу попереднього boot немає. Причину самого
перезавантаження за наявними записами встановити неможливо.

Штатний `/etc/tmpfiles.d/ugv-disarm.conf` відтворив каталог
`/run/ugv-disarm-policy` як root:root 0755 і inhibit як root:root 0444.
Автоматичного оновлення статичного UUID у конфігурації HOLD-only не
виявлено. Сокет backend під час preflight був відсутній.

## Мінімальне відновлення після окремого погодження

1. Оператор підтверджує механічну фіксацію ровера, фізично від’єднану тягу
   C/D, стан DISARMED/HOLD, доступний фронтальний STOP та фізичний APPLY
   обох гальм. Командного PWM для цього підтвердження недостатньо.
2. Перевірити штатний inhibit та SHA чинного drop-in. При відсутньому
   inhibit зупинитися й відновити штатне provisioning через погоджену
   процедуру systemd-tmpfiles. Не створювати маркер вручну.
3. Зберегти чинний drop-in поза каталогом `.service.d`. Перевірити
   `sha256sum -c SHA256SUMS` у теці цього пакета. Встановити тільки
   запускач і drop-in, обидва root-owned. Ці команди призначені для
   погодженого сервісного вікна.

   ```sh
   target=/etc/systemd/system/ugv-hmi.service.d/zzzz-day30-4e59f5a.conf
   backup=$(sudo mktemp -d /var/backups/ugv-hold-only.XXXXXX)
   sudo cp -a -- "$target" "$backup/"
   sudo install -D -o root -g root -m 0644 start_hold_only.py /usr/local/libexec/ugv/start_hold_only.py
   sudo install -o root -g root -m 0644 zzzz-day30-4e59f5a.conf "$target"
   sudo systemctl daemon-reload
   sudo systemctl start ugv-hmi.service
   ```

4. Перевірити `systemctl status ugv-hmi.service` та журнал поточного boot.
   Запустити `sudo python3 -B check_hold_only.py` з теки пакета. Якщо
   штатний профіль не публікує `UGVB_APPLY_ONLY`, отримати свіже значення
   з Pixhawk погодженим read-only шляхом і лише після підтвердження 1
   додати `--operator-apply-only-readback 1`. Значення, яке вже є в
   діагностиці, має пріоритет. Зберегти результат перевірки з `ready=true`.
   Через наявні read-only статуси перевірити актуальний heartbeat Pixhawk,
   HOLD/DISARMED, inhibit, блокування RELEASE, команду APPLY для обох гальм,
   ExternalNav observe-only та `tx_enabled=false`. Якщо Pixhawk
   недоступний, чекати штатного reconnect, залишаючи фізичну фіксацію
   й ізоляцію. Стан unit active сам по собі не підтверджує свіжого heartbeat.
5. Оператор повторно підтверджує фізичний APPLY обох механізмів.
   До стабільної бази інтегрований WEB MANUAL пакет не встановлювати.

Якщо потрібен відкат, залишити фізичну фіксацію та ізоляцію, зупинити Owner,
повернути збережений drop-in, виконати `daemon-reload` і прибрати новий
запускач, якщо його не було раніше. Старий drop-in відновлює попередню
конфігурацію із застарілим UUID і лишається непридатним для старту цього
boot. Тримати Owner зупиненим до погодженого виправлення.

## Запуск після майбутніх reboot

Запускач виконує лише фіксований профіль HOLD-only, observe-only і пасивне
спостереження PWM. Перед exec він перевіряє довірений inhibit та читає
канонічний boot ID лише з ядра. Штатний Owner повторно звіряє boot ID.
Два параметри запускача — числові UID і GID чинного RPC. Аргументи із
WEB MANUAL, ARM, місійним або ExternalNav TX він не приймає. Запуск із
мінімальним drop-in не змінює існуючий порядок systemd після tmpfiles,
політику restart або enable.

Власник відкриває новий процес на кожному старті. Запускач не читає,
не відновлює й не створює дозволів RELEASE. Якщо Pixhawk відсутній,
штатний BrakeLink не надсилає кадру до появи свіжого heartbeat, а
після відновлення зв’язку надсилає лише HOLD. Окремий допуск
функціональних профілів і далі потребує їхнього штатного boot-bound
процесу.

Офлайн пройшли сім тестів із реальним парсером та BrakeLink чинної
бази. Покрито зміну boot ID і повторний старт, відсутній або
некоректний boot ID, відсутній або недовірений inhibit, відхилення
додаткових параметрів і відновлення heartbeat без RELEASE. Відмову
зі старим UUID також підтвердив журнал живого Owner. Фізичного reboot
та перезапуску служби під час підготовки не виконували.

КІНЕЦЬ ЗВІТУ CODEX.
