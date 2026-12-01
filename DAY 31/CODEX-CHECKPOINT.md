CODEX | DAY 31

Оновлено 2026-12-01 11:53 UTC. Гілка `codex/day31-brakes-integration`.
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

КІНЕЦЬ ЗВІТУ CODEX.

## 11:54 UTC — завершено nginx-preflight

Підтверджений попередній checkpoint `fb4d411c59ed8ac30107bce9b29b3d702ad82a54`.
Пакет Cursor збережено у `patches/hmi-nginx-bind`. [Перевірка і порядок](integration/NGINX-PREFLIGHT.md).
12 SHA й 8 тестів PASS. NetworkManager керує DHCP, dhcpcd hook несумісний.
Блокери — reservation, живий SAN .60, погоджена адаптація DHCP та допуск.
О 11:53–11:54 UTC Owner і nginx failed, HMI auth і gateway active,
відкритих дескрипторів обох ttyACM не виявлено. FC-знімок лишається історичним.
Наступна офлайн-дія — фінальна резервна гілка та перевірка remote.
