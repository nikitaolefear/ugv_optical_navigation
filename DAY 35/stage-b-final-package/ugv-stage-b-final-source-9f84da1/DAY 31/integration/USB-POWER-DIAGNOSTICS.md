CODEX | DAY 31

## Знімок перед оглядом · 2026-12-01 16:36:45 UTC

- Pi boot ID `1ac72003-e75a-413b-8dfe-065d6ddb1abd`. Owner active,
  PID 11354. Pixhawk 6C `3162:0053`, шина 001, порт 2, Dev 004,
  xHCI full-speed 12 Mbit/s, CDC ACM if00/if02 → ttyACM0/ttyACM1.
- Kernel: шість USB over-current змін о 15:40:10.232–10.363,
  від'єднання 1-2 о 15:40:10.502, Pixhawk6C-BL о 15:40:11.959,
  і application Pixhawk6C з ttyACM1 о 15:40:17.110–17.130.
  Під час reconnect Owner втратив if02 і відновив читання з тим самим PID.
  У вибірці до 16:36:45 наступних відповідних подій немає.
- FC `RC_CHANNELS.time_boot_ms=3388676`, age 0.672 с. Це близько
  56 хв 29 с після запуску, узгоджено з 15:40:17. Heartbeat age 0.644 с,
  MANUAL (0), DISARMED.
- `vcgencmd get_throttled=0x0`. Це стан прапорців Pi. Незалежної
  FC rail/POWER_STATUS телеметрії в чинному API немає. SYS_STATUS
  цього API дає health masks. Фізична причина USB over-current і
  перезапуску FC ще не локалізована.
- STOP latched, RELEASE заблоковано (`BRAKE_SERVICE_REQUIRED`),
  WEB INACTIVE, `movement_allowed=false`, `tx_enabled=false`, sent=0.
  Свіжий PWM 999/999 — команда APPLY. Знімок перед знеструмленням
  не переноситься на стан після нього.

Джерела: kernel journal, USB enumeration, systemd, Owner GET та
`vcgencmd`. [Часова кореляція](HOLD-MODE-ROOT-CAUSE.md).
Serial не відкривали. Сирі журнали на Pi не створювали.

## Відновлення після фізичного огляду

1. Оператор підтверджує завершення огляду, зміни кабелю/порту/джерела,
   фізичне від'єднання C/D, фіксацію ровера, наявність живлення Pi/FC,
   доступний STOP і фізичний APPLY L/R окремо після будь-якого
   знеструмлення. За відмови або асиметрії залишити фіксацію та ABORT.
2. Після повернення SSH звірити Pi boot ID, trusted inhibit,
   `lsusb -t`, наявність Pixhawk application (if02) та kernel USB
   events. Перевірити Owner PID і власників обох ACM без відкриття
   serial. Якщо Owner активний, використовувати лише його GET API.
   Якщо Owner неактивний або serial зайнятий невідомим процесом,
   зафіксувати стан і отримати окремий допуск на відновлення.
   Автоматичний старт, повтор минулої команди або takeover після SSH
   розриву не виконуються.
3. Підтвердити свіжий heartbeat, DISARMED, актуальний APPLY-only
   і SERVICE=0 через штатний readback. Якщо API не публікує параметри,
   потрібен погоджений незалежний read-only канал або окреме вікно з
   єдиним власником serial. PWM 999/999 підтверджує команду.
4. Якщо FC в MANUAL, потрібен окремий дозвіл на один перехід у HOLD.
   Перевірити незмінні фізичні умови, підтвердити mode 4 новим
   heartbeat. При неоднозначному результаті припинити без повтору.
5. Після допуску до контрольного випробування запустити recorder
   на Windows з уже відомим SSH host key. Він короткими читаннями
   опитує штатний API, kernel journal і стан Pi. Запис — на Windows.

   ```powershell
   python "DAY 31/integration/record_hold_stability.py" ugvs2@raspberrypi.local "D:/UGV-private/day31-hold.jsonl" --seconds 2100
   Get-FileHash -Algorithm SHA256 "D:/UGV-private/day31-hold.jsonl"
   ```

   Зафіксувати шлях, SHA256, час початку/кінця, SHA скрипта та
   фізичний стан у приватному MANIFEST. Вікно щонайменше 1800 секунд
   від першого справного знімка. Recorder позначає reboot Pi або
   регрес FC uptime, появу USB, disconnect, over-current, зміну
   режиму/PID, втрату телеметрії, активну undervoltage Pi та порушення
   захистів. Відсутні необов'язкові прапорці Pi лишаються unknown.
   Помилка SSH/API, відсутня обов'язкова телеметрія або подія
   зупиняє тест. Без journal доступу USB-критерій не приймається.
6. Після PASS повторити приймання А: Owner active, поточний boot ID,
   єдиний serial-власник, HOLD/DISARMED, APPLY-only, відсутній RELEASE,
   STOP/inhibit чинні, movement=false, TX=false/sent=0,
   `check_hold_only.py: ready=true` і окремий фізичний APPLY L/R.
   Один контрольний прогін не доводить довготривалої надійності.
   Етап Б залишається окремим допуском.

КІНЕЦЬ ЗВІТУ CODEX.
