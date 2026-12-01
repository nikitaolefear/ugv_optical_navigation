CODEX | DAY 31

# Передача на DAY 32 · 02.12.2026

Дозволи DAY 31 на HOLD і 35-хвилинний тест завершені. Знімок DAY 31
історичний. Будь-яка live-операція після перерваного SSH починається
з read-only перевірки, без автоматичного поновлення.

1. Звірити фінальні refs codex/day31-brakes-integration і
   backup/ugv-day31-20261201-codex. Прочитати [звіт](CODEX-FINAL-REPORT.md)
   та [checkpoint](CODEX-CHECKPOINT.md).
2. **Перша live-дія:** через штатні джерела перевірити Pi boot ID,
   Owner PID/статус, serial ownership, USB-журнал і свіжий heartbeat.
   Другий serial не відкривати.
3. Оператор наново підтверджує ізоляцію C/D, фіксацію, фізичний APPLY
   L/R окремо, STOP і живлення. Уточнити результат огляду. Рішення
   оператора — живлення Pixhawk через USB.
4. Свіжий APPLY-only та SERVICE=0 отримати через погоджений
   read-only канал, або в окреме вікно з єдиним serial-власником,
   якщо Owner цих параметрів не публікує.
5. Якщо FC у MANUAL, після нового окремого допуску виконати один
   штатний HOLD у DISARMED/APPLY-only. Перевірити custom_mode=4
   новим heartbeat. При невизначеності припинити без повтора.
6. Після нового допуску провести 35 хв read-only recorder із Windows
   за [USB/POWER](integration/USB-POWER-DIAGNOSTICS.md). JSONL зберігати
   з MANIFEST/SHA256. Reboot, USB-подія, stale або порушення захистів
   завершують прогін із FAIL.
7. Повторно прийняти А: ready=true, Owner active, єдиний serial, чинні
   STOP/inhibit, HOLD/DISARMED/APPLY-only, RELEASE blocked, рух і TX
   вимкнені та окремий фізичний APPLY L/R.
8. Підтвердити DHCP reservation .60, живий TLS SAN і доступ до
   захищеного підписанта чинного CA. Якщо потрібно, CSR і випуск за
   [TLS preflight](integration/NGINX-PREFLIGHT.md).
9. Після допуску встановити nginx/NM Cursor 47160a8 з backup та
   rollback. Перевірити HTTPS лише wlan0 і незмінний PID Owner.
10. Звірити фактичний Lua й модулі FC. Якщо немає погодженого
    незалежного каналу, окремо погодити виключне read-only вікно
    з поверненням лише HOLD-only Owner.
11. Після PASS А, звірки Lua й окремого допуску встановити WEB MANUAL
    SERVICE за [етапом Б](integration/STAGE-B-PREFLIGHT.md).
    Перший запуск лише HOLD-only/observe-only, APPLY-only і заблокований RELEASE.
12. Окремо погодити фізичне приймання гальм за
    [карткою оператора](OPERATOR-ACCEPTANCE-CHECKLIST.md).
13. Після PASS гальм та окремого допуску провести ручне переміщення
    без тяги й [оптичний тест 2 м](pose-tap/README.md) на точках
    0 / 0,5 / 1 / 1,5 / 2 м із ExternalNav TX off.

Завершені офлайн-тести повторювати лише після конкретної зміни або
розбіжності. Незалежний ELRS заблокований.

КІНЕЦЬ ФІНАЛЬНОГО ЗВІТУ CODEX | DAY 31.
