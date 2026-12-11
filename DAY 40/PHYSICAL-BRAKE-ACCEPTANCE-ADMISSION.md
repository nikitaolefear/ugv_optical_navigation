# DAY40 — PHYSICAL BRAKE ACCEPTANCE ADMISSION

**READY FOR PHYSICAL BRAKE TEST ADMISSION — NO.** Сценарій оператора готовий. Чинний Owner працює в HOLD-only. Потрібне окреме погодження профілю WEB MANUAL для фізичного тесту та підтвердження всіх передумов нижче.

## Read-only preflight

Stage B, IPC SHA256 c119bccd32d0326679482a519476613cb51f004ea9cc588b6b24333dd7bdd7bf, phase ACCEPTED та програмне приймання зафіксовано в [DAY40 installation report](STAGE-B-LIVE-INSTALLATION.md) на e8f1254c3a7a24087b45a76dbd61ae64e2b5ba1f. Ці приймальні випробування не повторювалися.

11.12.2026 14:37:46 UTC: Pi boot 405333c7-30c0-45ee-aedb-6fcb3f08fd68, Owner PID 240446, sole serial ownership, три служби active/running, NRestarts 0. HOLD/DISARMED, HEARTBEAT 0,535 с, FC uptime без регресії, свіжий PWM 999/999, STOP і trusted inhibit активні. Рух і STOP RESET заблоковані. ExternalNav observe-only, TX OFF/0, USB events 0. HTTPS /login 200 через pinned Root CA v2. У live argv підтверджено --brake-hold-only і відсутність вибору isolated service. Поточний API не повернув свіжих значень FC-параметрів. Збережено приватний JSON та HTTPS evidence на Windows.

## Причина блокування та штатний режим

У sealed реалізації owner_bridge.py повертає INACTIVE / BRAKE_SERVICE_REQUIRED, якщо активний гальмівний об'єкт не є isolated service. HOLD-only підтримує APPLY/HOLD. Для фізичного приймання операторська картка визначає ізольований WEB MANUAL, VESC_ISOLATED_WEB_MANUAL. Цю гілку інтеграційний Owner пов'язує з WebManualBrakeLink. Штатні передумови реалізації:

- Активний схвалений FC Lua-профіль для WEB MANUAL і свіжий readback: UGVB_SERVICE=3, UGVB_APPLY_ONLY=0, UGVB_CH_APPLY=999 і UGVB_CH_RELEASE=2000, виходи 5/6 з функціями Lua 94/95, біт 1 RC_OPTIONS блокує MAVLink RC override. Live FC Lua та цей профіль тут не підтверджено. Stage B Pi installer не встановлює код на FC.
- Актуальний boot ID у штатному функціональному профілі Owner, HOLD/DISARMED зі свіжим heartbeat, trusted inhibit, підтверджена защіпка STOP, свіжий GPIO17 і здоровий ланцюг HOLD. Сервісна готовність вимагає BENCH_READY та свіжого HOLD lease. Діагностичний цикл має бути неактивним. WEB MANUAL не використовує CH8 як передумову RELEASE.
- На планшеті після штатного входу авторизованого оператора має бути WEB ручне переміщення, сервер та Owner доступні, телеметрія свіжа, команда ЗАТИСНУТО. Перед окремим тестом перевірити відсутність блокера штатним статусом. Утримання RELEASE залежить від чинного lease; повторний зв’язок не створює нового дозволу.

Цей документ не є процедурою зміни профілю. Якщо бракує погодженого executable runbook активації та повернення до HOLD-only для поточного boot, отримати його і окремий допуск до будь-яких змін. Жодної команди активації, зміни параметрів або доступу до другого serial у цьому вікні не виконувати.

Джерела: [інтеграційний runbook DAY31](../DAY%2031/integration/README.md), [Owner mode selector](../DAY%2031/integration/owner-launch.patch), [реалізація WEB MANUAL](../DAY%2031/patches/web-manual-service/payload/production_stop/web_manual_link.py), [операторський runbook DAY36](../DAY%2036/POST-POWER1-EXECUTION-RUNBOOK.md).

## Картка оператора для майбутнього окремого допуску

Перед тестом оператор ставить дату, час і підпис навпроти всіх пунктів: платформа зафіксована механічно, силові канали VESC C і D фізично ізольовані, VESC ±2% без змін, ліве й праве гальма видно з безпечної позиції, незалежний STOP доступний, оператор біля обладнання, зона вільна, штатний WEB MANUAL підтверджено і окремий допуск отримано. Тяга залишається фізично ізольованою весь тест. Оператор фіксує L і R окремо оглядом механізмів, тримаючи руки поза зоною їхнього руху. PWM є командним показником. Позначку PASS ставити лише після збігу фізичного стану кожного боку з очікуваним.

| Крок після допуску | Дія й очікуваний стан | PASS і запис оператора | Негайно припинити |
|---|---|---|---|
| 1. Початкова фіксація | На планшеті підтвердити свіжий статус, натиснути «ЗАТИСНУТИ · APPLY». Екран ЗАТИСНУТО. | Ліве затиснуте, праве затиснуте. Записати L/R і підпис. | Сумнів в ізоляції, фіксації, STOP, телеметрії або одне гальмо не затиснуте. |
| 2. Штатний цикл | Один явний «ВІДПУСТИТИ · RELEASE», потім APPLY. Екран ВІДПУЩЕНО, далі ЗАТИСНУТО. | Окремо бачити відпускання й повторне затискання L/R. Записати час затискання кожного боку. Повторити один раз. | Рух платформи, асиметрія, суперечність екрана й механізму або втрата контролю. |
| 3. Утримання за карткою | Лише в окремому допущеному циклі провести перевірку утримання понад 15 с із безперервним оглядом L/R, потім APPLY. | Записати час, підтвердити відпускання обох весь інтервал і наступне затискання обох. | Будь-яке небажане переміщення, частковий затиск або втрата зв’язку. |
| 4. STOP | Виконати передбачений карткою APPLY як STOP із планшета. Якщо втрачено контроль або APPLY не підтверджено, негайно застосувати незалежний фронтальний STOP. | Екран ЗАТИСНУТО, обидва механізми затиснуті. Записати час для L і R, перевірити відсутність автоматичного RELEASE після повернення зв’язку. | Будь-який бік не затиснувся, STOP недоступний або стан не підтверджено. |
| 5. Втрата керування | За карткою окремо перевірити втрату Wi-Fi і закриття браузера. Після повернення зв’язку, входу, розблокування чи reload команда лишається ЗАТИСНУТО. | Обидва фізично затиснулися, записані часи для Wi-Fi, повторний вхід не створив RELEASE. | Будь-яке гальмо лишається відпущеним, з’явився самовільний RELEASE або платформа зрушила. |
| 6. Закінчення | Закінчити в APPLY. Залишити STOP, inhibit, HOLD/DISARMED та ізоляцію C/D. Повернення до підтвердженого HOLD-only виконувати лише за погодженою процедурою. | Окремо підтвердити L/R затиснуті, рух заблоковано, активного дозволу RELEASE немає, ExternalNav OFF/0. Записати час, підпис і висновок. | Хоч одна кінцева умова не підтверджена. Залишити фізичні захисти й ескалувати. |

За FAIL або ABORT припинити прогін. Якщо це безпечно, натиснути APPLY, застосувати незалежний STOP за потреби, підтвердити обидва механізми і не продовжувати без нового допуску. Не використовувати STOP RESET для відновлення тесту. Повний порядок та журнал результатів L/R наведені в [DAY31 operator checklist](../DAY%2031/OPERATOR-ACCEPTANCE-CHECKLIST.md).

**PHYSICAL BRAKE ACCEPTANCE — NOT RUN. LIVE MOTION — BLOCKED.**

## DAY41 sequencing and evidence

Use the [DAY41 physical brake execution plan](DAY41-PHYSICAL-BRAKE-EXECUTION-PLAN.md) for startup, admission, Lua/profile readback, traction isolation, brake-service readiness, left and right observation, STOP, communication loss, HOLD-only restoration and final evidence. The current HOLD-only blocker remains open until the live FC Lua/profile and approved transition/return method are confirmed. Preserve the seven operator prerequisites and record L/R separately.
