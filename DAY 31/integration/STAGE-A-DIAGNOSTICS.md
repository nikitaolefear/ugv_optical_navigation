CODEX | DAY 31

# Етап А · діагностика Pixhawk 1 грудня 2026 UTC

Оператор підтвердив від’єднання VESC C/D від живлення, механічну фіксацію,
фізичний APPLY обох гальм, доступність фронтального STOP і живлення Pi/FC.
Дозвіл охоплював діагностику та підготовку.

| Джерело | Час отримання UTC | Результат |
| --- | --- | --- |
| HEARTBEAT, ArduPilot Rover, sysid/compid 1/1 | 11:28:55.876 | custom_mode=0 (MANUAL), base_mode=65, DISARMED |
| HEARTBEAT, 1/1 | 11:29:25.379 | custom_mode=0 (MANUAL), base_mode=65, DISARMED |
| PARAM_VALUE, 1/1 | 11:29:25.422 | UGVB_APPLY_ONLY=1, UGVB_SERVICE=0 |
| SERVO_OUTPUT_RAW, 1/1, port 0 | 11:29:25.379 | SERVO5=999, SERVO6=999, команда APPLY |

Джерело — штатний USB-інтерфейс Pixhawk 6C if02 (/dev/ttyACM1).
Owner failed, MainPID=0. На обох ttyACM до відкриття власників не було.
Штатний helper перевірив ідентичність порту та власника до й після
відкриття з flock/TIOCEXCL. Інший інтерфейс if00 не відкривали.
У завершальному сеансі надіслано лише два PARAM_REQUEST_READ о
11:29:25.378 UTC. Дескриптор закрито о 11:29:25.423, після закриття обидва
ttyACM вільні. Початковий сеанс перервано до передачі запитів через
помилкову перевірку відкритого if02 як сусіднього інтерфейсу. Після
уточнення штатного порту перевірку повторено. Зміни FC, ARM, RELEASE,
тягу або зміни режиму не передавали. PWM є телеметрією команди.
Фізичний результат — окреме спостереження оператора.

**BLOCKED для recovery.** DISARMED та APPLY-only підтверджено на час
знімка. HOLD не підтверджено: потрібний custom_mode=4, фактичний 0.
Оператор має штатним погодженим способом перевести FC у HOLD за збережених
ізоляції, фіксації та DISARMED. Потім потрібні свіжий HEARTBEAT із HOLD
та окремий дозвіл встановити лише recovery. Якщо погоджений спосіб
перемикання недоступний, етап А лишається заблокованим.

Boot ID Pi — 1ac72003-e75a-413b-8dfe-065d6ddb1abd. Inhibit root:root
0444 в каталозі root:root 0755. SHA256 чинного drop-in —
874de44cfc74d419e9fe0aee6d073d202118a6e9d61e2375213a620d4d3e751a.
Усі шість SHA recovery збіглися. Порядок backup і rollback готовий,
копію на Pi створювати тільки в погоджене вікно. Drop-in, запускач і
стан системних служб не змінювали. Етап Б не відкрито.

КІНЕЦЬ ЗВІТУ CODEX

## Контрольна точка перед допуском Codex на HOLD

1 грудня о 11:34:05.631 UTC Pixhawk Rover 1/1 знову підтвердив
MANUAL (custom_mode=0), DISARMED (base_mode=65) і команду 999/999 на
SERVO5/6. О 11:34:05.669 UTC отримано UGVB_APPLY_ONLY=1 та UGVB_SERVICE=0.
Owner лишався failed, MainPID=0. Виключний if02 /dev/ttyACM1 закрито
о 11:34:05.670 UTC. Після закриття обидва serial-інтерфейси вільні.

Після окремого допуску на зміну режиму повторно підтвердити MANUAL,
DISARMED, APPLY-only і відсутність сторонніх власників. На штатному
виключному каналі виконати один перехід через наявний HOLD sender Owner.
Успіх підтверджує новий HEARTBEAT зі значенням custom_mode=4 і DISARMED.
Після команди повторно зчитати два параметри й доступний PWM, закрити
канал. При невідповідності припинити без повторної команди або зміни
параметрів. Recovery потребує іншого допуску після підтвердження HOLD.

КІНЕЦЬ ЗВІТУ CODEX.

## Результат дозволеного переходу — PASS

Оператор повторно підтвердив усі шість фізичних умов і дозволив один
перехід MANUAL → HOLD. Використано виключний USB if02 (/dev/ttyACM1),
джерело MAVLink 1/1. Owner був failed, MainPID=0. Обидва інтерфейси були
вільні перед відкриттям, а if00 лишався вільним під час сеансу.

| Подія | 1 грудня 2026, UTC | Результат |
| --- | --- | --- |
| Попередній HEARTBEAT і PWM | 11:42:29.556 | MANUAL (0), DISARMED (base_mode=65), 999/999 |
| Попередній PARAM_VALUE | 11:42:29.602 | UGVB_APPLY_ONLY=1, UGVB_SERVICE=0 |
| Штатний SET_MODE HOLD | 11:42:29.622 | Один виклик, без повтору |
| Повторний PARAM_VALUE після heartbeat HOLD | 11:42:29.703 | UGVB_APPLY_ONLY=1, UGVB_SERVICE=0 |
| Заключний HEARTBEAT і PWM | 11:42:30.504 | HOLD (4), DISARMED (base_mode=1), 999/999 |
| Закриття каналу | 11:42:30.505 | Обидва serial-інтерфейси вільні |

Режим HOLD підтверджено зворотним heartbeat. 999/999 — телеметрія команди
APPLY. Пакет recovery READY до окремого дозволу оператора. Перед його
запуском повторно перевірити актуальні передумови, backup і SHA. Owner
не запускався. Параметри FC, ARM, RELEASE і тяга залишилися поза операцією.

Ознайомлено з [встановленням і відкатом nginx Cursor](https://github.com/nikitaolefear/ugv_optical_navigation/blob/6aeb0a2113346ff70952c046f950ba025744bbb4/DAY%2031/patches/hmi-nginx-bind/INSTALL-ROLLBACK.md).
Окреме вікно потребує перевірки резервування DHCP, IP SAN, backup і
wlan0-only HTTPS. Відкат на .59 потребує доступності цієї адреси для
відновлення nginx. Конфігурація nginx не змінювалась.

КІНЕЦЬ ЗВІТУ CODEX.

## Передумови після обіду — 15:24 UTC

Оператор повторно підтвердив ізоляцію C/D, фіксацію, фізичний APPLY лівого
й правого гальма, доступність STOP та живлення Pi/FC. Дозвіл на recovery
отримано. 1 грудня 2026 о 15:24:03.669 UTC свіжий HEARTBEAT Pixhawk 1/1
через if02 підтвердив HOLD (4), DISARMED (base_mode=1). О 15:24:03.668
SERVO5/6 передали 999/999 як команду. О 15:24:03.699 отримано
UGVB_APPLY_ONLY=1 та UGVB_SERVICE=0. Канал закрито о 15:24:03.700,
обидва ttyACM вільні. Надіслано лише два запити читання параметрів.

Pi boot ID 1ac72003-e75a-413b-8dfe-065d6ddb1abd. Owner failed, MainPID=0.
Inhibit root:root 0444, каталог root:root 0755. SHA базового drop-in
874de44cfc74d419e9fe0aee6d073d202118a6e9d61e2375213a620d4d3e751a.
Усі шість SHA recovery збіглися. Read-only перевірка підтвердила, що
запускача за цільовим шляхом немає. `sudo -n /usr/bin/true` повернув
`a password is required`. Backup та install не починались.

## Recovery встановлено · 15:30 UTC

Після штатної автентифікації sudo повторний виключний знімок до запуску
Owner, закритий о 15:30:23.254 UTC, підтвердив HOLD (4), DISARMED
(base_mode=1), APPLY_ONLY=1, SERVICE=0, PWM 999/999 і вільні ttyACM.
Звірено boot ID, inhibit, базовий drop-in та всі SHA256 recovery.
Backup /var/backups/ugv-hold-only.g9WVYk містить оригінальний drop-in
зі SHA256 874de44cfc74d419e9fe0aee6d073d202118a6e9d61e2375213a620d4d3e751a.
Запускача за цільовим шляхом раніше не було. Встановлено два схвалені
файли, звірено байти, запущено лише Owner. Відкат не знадобився.

Перші дві проби в інтервалі запуску отримали connection refused та
timeout. Після готовності Owner verifier повернув:

```json
{
  "ready": true,
  "checks": {
    "heartbeat_fresh": true,
    "hold_disarmed": true,
    "fc_apply_only": true,
    "pwm_apply_command": true,
    "release_blocked": true,
    "movement_blocked": true,
    "externalnav_tx_off": true,
    "no_active_release": true,
    "owner_active": true,
    "fixed_current_boot_profile": true,
    "inhibit_present": true
  },
  "operator_apply_only_readback": 1
}
```

Owner active, PID 11354 — єдиний власник ttyACM1. ttyACM0 вільний.
15:30:47.746 UTC Owner: heartbeat age 0.580 с, HOLD/DISARMED, свіжий
командний PWM 999/999, STOP latched, RESET недоступний,
BRAKE_SERVICE_REQUIRED, movement_allowed=false, tx_enabled=false, sent=0.
Базовий Owner не публікує ці два параметри. Verifier використав APPLY_ONLY=1
з виключного readback безпосередньо перед запуском; SERVICE=0 з того ж
знімка. Параметри й режим не змінювали. Технічний PASS, повний PASS очікує
окремого фізичного підтвердження APPLY кожного гальма після встановлення.
Етап Б та nginx не розпочато.

КІНЕЦЬ ЗВІТУ CODEX.

## Фізичне підтвердження та повторна перевірка · 15:59 UTC

Після встановлення оператор окремо підтвердив фізичний APPLY лівого
та правого механізмів. Технічний PASS о 15:30 UTC збережений як
історичний результат. APPLY-only=1 та SERVICE=0 — передстартовий
readback, а не публікація Owner після запуску.

О 15:59:15.667 UTC Owner active PID 11354, heartbeat age 0.356 с,
DISARMED, але custom_mode=0 (MANUAL). STOP latched, RESET недоступний,
brake_release=HOLD, WEB INACTIVE, BRAKE_SERVICE_REQUIRED,
movement_allowed=false, tx_enabled=false, sent=0. Inhibit root:root 0444.
Фізичний критерій пройдено, актуальний сукупний PASS етапу А заблоковано
через режим FC. Причину зміни режиму не встановлено. Owner не зупиняли,
другий serial не відкривали, режим FC не змінювали. Перед Б потрібні
свіжий HOLD/DISARMED і погоджений розгляд зміни режиму.

КІНЕЦЬ ЗВІТУ CODEX.
