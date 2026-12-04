CODEX | DAY 31

Оновлено 2026-12-01 11:55 UTC. Гілка `codex/day31-brakes-integration`.
Попередній підтверджений SHA `e8d237c310c4a4cebbc94033ea4b5b2a55c60ae7`.
Точний SHA цього checkpoint показує Git для коміту з цим файлом.

## Завершено — recovery

Усі шість SHA пакета recovery збіглися. У GitHub підготовлено
[запускач, drop-in, верифікатор і відкат](hold-only-recovery/README.md),
[порядок етапів](integration/PRACTICAL-START.md),
[критерії PASS/FAIL/ABORT](INSTALL-ACCEPTANCE-GATES.md) і
[журнал переходу](integration/STAGE-A-DIAGNOSTICS.md).
Інсталяційний комплект доступний через [bundle.py](integration/bundle.py).
Попередній результат recovery — 7 офлайн-тестів. У цьому блоці повторено
лише контрольні суми.

Останній знімок Pixhawk від 11:42:30.504 UTC — HOLD (4), DISARMED,
команда PWM 999/999. Параметри о 11:42:29.703 UTC — APPLY_ONLY=1,
SERVICE=0. Serial вільний о 11:42:30.505 UTC. Owner під час сеансу
failed, MainPID=0. Це історичні дані. Фізичні передумови підтверджував
оператор до переходу. Потрібне повторне підтвердження перед відновленням.

## Далі

Отримати nginx-пакет Cursor, визначити DHCP-клієнт, перевірити hook,
записати порядок окремого встановлення й відкату. Потім завершити
повне GitHub-резервування. На Pi лише читання. Recovery потребує окремого
дозволу та свіжих перевірок, nginx потребує окремого погодження.
Після втрати зв'язку повернутися до цього checkpoint і перевірити
актуальний стан до будь-яких дій з обладнанням.

## 11:54 UTC — завершено nginx-preflight

Підтверджений попередній checkpoint `fb4d411c59ed8ac30107bce9b29b3d702ad82a54`.
Пакет Cursor збережено у `patches/hmi-nginx-bind`. [Перевірка і порядок](integration/NGINX-PREFLIGHT.md).
12 SHA й 8 тестів PASS. NetworkManager керує DHCP, dhcpcd hook несумісний.
Блокери — reservation, живий SAN .60, погоджена адаптація DHCP та допуск.
О 11:53–11:54 UTC Owner і nginx failed, HMI auth і gateway active,
відкритих дескрипторів обох ttyACM не виявлено. FC-знімок лишається історичним.
Наступна офлайн-дія — фінальна резервна гілка та перевірка remote.

## 11:55 UTC — резервна точка на перерву

Останній підтверджений проміжний SHA `36533afe246faa05b1d49742697714db1fc1685c`.
Основна `codex/day31-brakes-integration` і резервна
`backup/ugv-day31-20261201-codex-lunch` мають вказувати на один коміт з
цим checkpoint. Точні SHA перевіряються через GitHub refs.

У DAY 31 збережено 73 файли, зокрема вихідний код, патчі, recovery,
побудову інсталяційного комплекту, приймання, діагностику, pose-tap,
nginx, тести, SHA та процедури відкату. Пакет nginx ідентичний Cursor.
Нових приватних чи великих артефактів до перенесення у Windows немає.
Файли з ключами або токенами не додавалися. Окремої резервної копії на
Pi не створювали.

Під час перерви живих операцій немає. Recovery та nginx не встановлено.
Після повернення зв'язку звірити remote checkpoint, boot ID, inhibit,
стан Owner і власників serial. Історичний HOLD не приймати за свіжий.
Після повернення оператора отримати повторне фізичне підтвердження і
окремий дозвіл тільки на recovery, потім почати з read-only перевірки
HOLD/DISARMED/APPLY-only. За зміни стану припинити підготовку без
автоматичного повтору команд. Для nginx потрібні окремий допуск, SAN,
reservation і рішення для NetworkManager.

КІНЕЦЬ ЗВІТУ CODEX.

## 15:24 UTC — передумови етапу А після обіду

База та обідня backup-гілка: `93b86675e53f8a77ac59c75d7b745ec2895a8bac`.
Оператор дав дозвіл на recovery після свіжої діагностики.
HOLD/DISARMED, APPLY_ONLY=1, SERVICE=0, 999/999 підтверджено о 15:24:03
UTC. Owner failed, inhibit довірений, boot ID і SHA чинного drop-in
збіглися. Усі шість SHA recovery PASS. Serial звільнено, змін Pi/FC немає.
Блокер запису — штатний sudo потребує автентифікації. Наступна дія після
штатного доступу: знову підтвердити актуальні передумови, зберегти і
звірити backup, встановити лише recovery та перевірити Owner за
`check_hold_only.py`. Етап Б і nginx поза допуском.

КІНЕЦЬ ЗВІТУ CODEX.

## 15:30 UTC — етап А, технічний PASS

Попередній SHA 0200ad5b99cd03e7eed20fc328c69905a06f0c3f.
Встановлено тільки HOLD-only launcher і drop-in. Owner active, PID 11354,
одноосібно володіє ttyACM1, ttyACM0 вільний. Verifier ready=true.
Свіжий Owner heartbeat HOLD/DISARMED, STOP latched, RELEASE заблоковано,
movement_allowed=false, ExternalNav TX off/sent=0, inhibit чинний.
FC APPLY_ONLY=1 і SERVICE=0 отримано виключним readback перед запуском.
Backup /var/backups/ugv-hold-only.g9WVYk перевірено за SHA.
[Повний протокол](integration/STAGE-A-DIAGNOSTICS.md).
Залишкова контрольна точка — підтвердження оператором фізичного APPLY
лівого та правого після технічного PASS. Етап Б і nginx поза дозволом.

КІНЕЦЬ ЗВІТУ CODEX.

## 15:59 UTC — фізичне приймання А, актуальна розбіжність

Фізичний APPLY L/R підтвердив оператор. Технічний PASS 15:30 UTC
історичний. Owner active, DISARMED, STOP/inhibit чинні, RELEASE/рух/TX
заблоковано. Свіжий heartbeat показує MANUAL (0), тому актуальний
сукупний PASS етапу А і встановлення Б заблоковано. Наступна дія —
погодити з оператором повернення та перевірку стійкого HOLD.

## Nginx/NM — фінальний пакет збережено

Пакет Cursor 47160a8 на tip 1c0687c, 17 SHA / 19 тестів PASS.
NetworkManager dispatcher включено. Перезапуск Owner не потрібний.
Живий TLS SAN не прочитано через відсутність sudo-автентифікації.
DHCP reservation та доступ до чинного CA не підтверджені. Nginx BLOCKED.
Порядок і rollback описано в integration/NGINX-PREFLIGHT.md.

## Етап Б — офлайн-комплект звірено

Проміжний SHA 4c1ab43ea11ebf87c288dc1b13008a41bc58828f. Інсталяційні
файли збігаються з 39075bad, SHA staging збігаються з маніфестом.
Етап Б BLOCKED: актуальний HOLD, фактична Lua-база та окремий допуск.
Owner не зупиняли. Поточний Owner не має read-only Lua API. Порядок
виключної перевірки та rollback збережено в integration/STAGE-B-PREFLIGHT.md.
Немає нових приватних або великих файлів чи rollback-копій на Pi.

КІНЕЦЬ ЗВІТУ CODEX.

## 16:05 UTC — причина повернення MANUAL

USB over-current 15:40:10, USB disconnect, Pixhawk6C-BL і повторна
поява application FC 15:40:17. FC boot counter узгоджується з reboot;
INITIAL_MODE=0, поточний MANUAL/DISARMED. Джерело over-current невідоме.
STOP latched від OWNER_START о 15:30:24, раніше за reboot FC.
Owner працює і зберігає блокування. DataFlash MODE недоступний через
поточний API. Докази в integration/HOLD-MODE-ROOT-CAUSE.md.

## План після діагностики HOLD

Проміжний SHA 506ac0aba8eceef3be8eee88a5cb13e03f0ef759. Підготовлено
план локалізації USB/живлення, одиничного погодженого HOLD, 30+ хв
спостереження, read-only експорту DataFlash і Lua в окреме вікно.
Owner працює, живих змін немає. TLS заблоковано sudo; підписант CA
та reservation не підтверджені. Блокери етапу Б чинні.

КІНЕЦЬ ЗВІТУ CODEX.

## 16:36 UTC — знімок USB перед оглядом

Попередній SHA 9c4525df71f626246c82dfc869099eff17bbc143. Owner 11354 active,
FC MANUAL/DISARMED, FC uptime 3388676 мс, APPLY PWM 999/999, Pi throttled=0x0.
Збережено USB enumeration і часові мітки reboot та over-current.
FC rail telemetry недоступна. Далі — офлайн recorder та процедура
після огляду. У разі розриву SSH live-діагностику не повторювати.

## Recorder офлайн

Попередній доказовий SHA 255141f4163fb7559fef92f5dad292d1bc69d37d.
Додано integration/record_hold_stability.py та 4 офлайн-тести PASS.
Результат пишеться на комп'ютері спостерігача. На Pi лише короткі
read-only probes через SSH, запису на Pi і serial немає. Повний тест
не запускали. Наступна дія — процедури після огляду та TLS.

## Процедура після апаратного огляду

Recorder SHA 2eb38ea42c97f70fe9c0ce571f8cf841d0d6500c.
USB-POWER-DIAGNOSTICS.md містить порядок повторного приймання А,
умови припинення і 35-хвилинний запуск з Windows. Наступна дія —
дочекатися результату фізичного огляду, підтвердити новий стан,
отримати окремі допуски за необхідності. Тест не запускали.

## TLS офлайн

Попередній SHA ee232afb700fe6379aa6a0c4bf19ab32a7f34d29.
Збережено порядок live TLS readback, CSR/SAN .60, підписання тим самим
CA, перевірки nginx/NM без Owner restart та rollback.
Ніяких TLS, DHCP або live-змін. Для наступної дії потрібні підтверджені
reservation і підписант та окреме погодження.

КІНЕЦЬ ЗВІТУ CODEX.

## 16:53 UTC — фінальне завершення DAY 31

Попередній SHA bbef057e221ec14bd97825ba28164a968eca4468.
Owner active PID 11354, єдиний власник ttyACM1, ttyACM0 вільний.
Pixhawk MANUAL/DISARMED, heartbeat 0.757 с, FC uptime 4400656 мс.
PWM 999/999, STOP latched, inhibit чинний, RELEASE blocked,
movement=false, TX=false/sent=0. Nginx failed. Оператор залишає USB-живлення
FC. Дозволи на HOLD і стабілізаційний прогін завершені.
[Фінальний звіт](CODEX-FINAL-REPORT.md), [DAY 32](CODEX-DAY32-HANDOVER.md).
Фінальний SHA — коміт цього checkpoint, спільний для основної та фінальної
backup-гілки. Lunch backup лишається окремим.

КІНЕЦЬ ФІНАЛЬНОГО ЗВІТУ CODEX | DAY 31.
