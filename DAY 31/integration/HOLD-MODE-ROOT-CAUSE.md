CODEX | DAY 31

# HOLD → MANUAL · висновок діагностики

**Встановлений механізм:** Pixhawk перезапустився і повернувся у MANUAL,
що узгоджується з прочитаним після reconnect `INITIAL_MODE=0`.
**Першопричина самого перезапуску не встановлена.** Перед ним журнал
ядра Pi зафіксував USB over-current на кількох портах. Це сильний
зв'язок за часом, але конкретний порт, кабель, джерело живлення чи
периферію, що спричинили подію, журнал не ідентифікує.

## Хронологія · 1 грудня 2026 UTC

| Час | Джерело та доказ |
| --- | --- |
| 15:30:24.583 | SQLite STOP, seq 526: OWNER_START, latched=1 |
| 15:30:27.521 | SQLite STOP, seq 527: FRONT_RELEASED, latched=1 |
| 15:30:47.746 | Owner API: HOLD/DISARMED після recovery |
| 15:40:10.232–10.363 | Kernel: кілька USB over-current change |
| 15:40:10.502 | Kernel: USB 1-2 disconnect, device 2 |
| 15:40:11.959 | Той самий FC з'явився як Pixhawk6C-BL |
| 15:40:11–16 | Owner PID 11354: if02 відсутній, tty_stat ENOENT |
| 15:40:16.590 | Kernel: bootloader USB disconnect |
| 15:40:17.110–17.130 | Kernel: Pixhawk6C application, ttyACM1 повернувся |
| близько 15:40:23 | Owner після reconnect прочитав INITIAL_MODE=0, MODE_CH=6 та FS_ACTION=0, це лише readback |
| 15:59:15.667 | Перше збережене спостереження Owner MANUAL/DISARMED |
| 16:05:04.395 | Owner: MANUAL/DISARMED, heartbeat age 0.099 с, RC time_boot_ms 1487656, age 0.088 с |

За RC time_boot_ms отримуємо орієнтовний запуск FC близько
15:40:16.65 UTC, незалежно узгоджений з bootloader та application.
Момент входу у MANUAL на старті приблизно 15:40:17 UTC є висновком
із цих ознак. Точна мітка першого MANUAL heartbeat між reconnect і
15:59 у доступному журналі відсутня. Owner лишався active PID 11354,
NRestarts=0, і його незмінний PID сумісний з доведеним reboot FC.

## Альтернативи і STOP

- RC input / RC failsafe. Поточний знімок має порожній список RC каналів,
  а кеш STATUSTEXT містить пізніший PreArm: Radio failsafe on. Пізні повідомлення
  не встановлюють подію перед reboot. Історії RC/GCS failsafe за той момент немає.
- MAVLink. Поточний кеш echoed override порожній, повного журналу вхідних
  SET_MODE/COMMAND_LONG на всіх каналах немає. Джерельні журнали не дають
  доказу зовнішньої mode-команди.
- Lua. Пізніші S3SRC1 містять millis FC, а UGVB_HOLD_RX APPLY_ONLY підтверджує
  приймання команди гальм HOLD/APPLY. Цей пакет і mode HOLD є різними.
  Немає запису Lua-зміни режиму в момент події.
- STOP. Startup HOLD journal пише, що після запуску потрібен явний
  RESET. У production STOP записано OWNER_START latched до reboot FC,
  потім FRONT_RELEASED зі збереженим latch. У перевіреному інтервалі
  в STOP-журналі нової події натискання немає. STOP вже діяв до зміни режиму.
- USB. Поточний get_throttled=0x0 не ідентифікує джерело USB over-current.
- DataFlash. У перевірених каталогах Owner/локальної телеметрії немає
  .BIN/.tlog за інцидент. Чинний Owner API не віддає MODE records з FC.
  Mode reason і точний час першого кадру залишаються неперевіреними.
  Не відкривали другий serial, не запускали logging і не міняли LOG_DISARMED.

Owner продовжує блокування при MANUAL: STOP latched, FRONT RELEASED,
inhibit чинний, RESET false, web INACTIVE / BRAKE_SERVICE_REQUIRED,
brake_release HOLD, movement_allowed=false, ExternalNav tx_enabled=false,
sent=0. Свіжий PWM 999/999 є доказом команди. Фізичний APPLY підтверджено
оператором в попередньому прийманні. Live режим і захисти не змінювали.

КІНЕЦЬ ЗВІТУ CODEX.
