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
