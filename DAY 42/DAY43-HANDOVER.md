# DAY 43 HANDOVER — 13.12.2026

DAY42 закритий документально. LIVE MOTION лишається BLOCKED.
Не починати DAY43 з повторних перевірок пульта, загальних аудитів, 5MIN USB, 35MIN HOLD, 92-parameter readback чи нового PARAM_SET.

Дата передачі: 13.12.2026.
Наступна практична дата: 14.12.2026.

## Рішення оператора

- Сьогоднішня робота завершена.
- VESC C/D зараз фізично знеструмлені. Це заява оператора на закриття DAY42.
- Після фінального збереження оператор сам вимикає Raspberry Pi і повністю знеструмлює ровер.
- Агент Pi не вимикає.
- 14.12.2026 оператор підключає живлення VESC C/D на повністю знеструмленому ровері, потім подає живлення за погодженою процедурою.

## Фізичне підтвердження оператора перед вимкненням DAY42

13.12.2026 оператор підтвердив перед вимкненням:

- ровер нерухомий
- обидва гальма затиснуті
- VESC C/D знеструмлені
- SA вгору, SB вгору, SC вгору, SD вгору
- лівий стік у нейтралі
- правий стік у нейтралі
- оператор сам вимикає Raspberry Pi і повністю знеструмлює ровер

Агент Pi не вимикає. Програмний зріз цього підтвердження не замінює.
Після вимкнення DAY43 починається з нового boot. Це підтвердження не є допуском руху і не переноситься як live admission на новий boot.

## Почати звідси

1. `DAY 42/DAY43-VESC-COMMISSIONING-PLAN.md`
2. `DAY 42/DAY42-FINAL-REPORT.md`
3. `DAY 42/DAY42-COMMIT-INDEX.md`
4. `DAY 42/VESC-POWER-ON-PROCEDURE.md`
5. `DAY 42/VESC-TELEMETRY-INTERFACE.md`
6. `DAY 42/DRIVE-ACCEPTANCE-PROCEDURE.md`
7. `DAY 42/STOP-TRACTION-CUTOFF.md`

Backup: `backup/ugv-day42-20261213-final` = `fe48408bb06413473bc9980d0c523b17c1b7c7a5` після pin і remote verification.
Робоча гілка CURSOR №1: `feature/ugv-day42-stop-traction-cutoff`.
`main` не зливати.

## Останній live baseline DAY42

Read-only зріз 13.12.2026 17:51:48 UTC. Boot `b1efeac9-4748-4679-8426-54d46ab4f252`.
Owner PID 14112. HOLD/DISARMED. STOP latched. Inhibit YES. Movement blocked.
PWM 999/999 APPLY. ExternalNav TX OFF, sent 0. Sole serial owner 14112.
`--first-motion-traction` вимкнений. Persist cutoff валідний. `UGVSTOPC1` 88 кадрів за 3 s.

Цей snapshot не переноситься на новий boot після вимкнення.
DAY43 починається з короткого захищеного startup check на новому boot.
Допуски зі старого boot на новий boot не переносяться.

## Вимоги DAY43

- Лише наявне обладнання. Нових датчиків, card reader та інших компонентів немає.
- Найвищий пріоритет: практичний рух ровера.
- Не повторювати завершені перевірки пульта.
- Не повторювати загальні аудити.
- Не підміняти програмними припущеннями фактичні виміри.
- Не послаблювати обов’язкові захисти.
- Рух лише вперед і назад.
- Реверс лише після повної зупинки.
- VESC duty ±0.02.
- STOP термінальний.
- Немає автоматичного resume.

Керування називати SA/SB/SC/SD, лівий стік, правий стік.

## Перший практичний етап DAY43

1. Ровер повністю знеструмлений.
2. Оператор підключає живлення VESC C/D.
3. Оператор подає живлення за погодженою процедурою.
4. Короткий захищений startup check на новому boot.
5. Отримати фактичну телеметрію VESC: duty, RPM, motor current, battery current, faults.
6. Підтвердити нейтральний стан тяги.
7. Лише після потрібних допусків готувати practical drive acceptance і контрольований рух.

Не повторювати stick checks при знеструмлених VESC.
PWM не вважати duty VESC.
Якщо наявного інтерфейсу телеметрії знову немає — записати точну відсутність. Нову шину, новий датчик і новий card reader не додавати.

## Що вже закрито і не повторювати

- Startup snapshot DAY42
- HOLD restore
- 5MIN USB PASS
- RC readback 92/92
- PARAM_SET і rollback
- Карта SA/SB/SC/SD і стіків
- ELRS connection PASS
- ELRS failsafe PASS у HOLD/DISARMED
- DISARMED stick/PWM спостереження при ізольованих C/D
- Фізичний аварійний STOP з повним зняттям живлення
- Підтвердження оператора, що обидва гальма лишились затиснутими без живлення
- Persistent STOP після reboot на boot `b1efeac9-4748-4679-8426-54d46ab4f252`

## Що лишається BLOCKED до окремих допусків

- ARM
- RELEASE
- STOP RESET
- рух
- PARAM_SET
- `--first-motion-traction`
- перший ручний прогін
- practical drive acceptance
- live install production traction як motion path
- safety bypass

`native_elrs_interlock=UNVERIFIED` і `physical_drive_interlocked=false` лишаються відкритими.
`BRAKE_POSITION_SENSOR_ABSENT` лишається hardware blocker. Новий датчик не додається. На закритті DAY42 оператор підтвердив фізичний затиск обох гальм. На новому boot DAY43 фізичний стан підтверджується знову.

## Не робити

- Не зливати `main`.
- Не видаляти гілки і worktrees.
- Не робити force push.
- Не вважати офлайн traction або PWM доказом live motion PASS.
- Не переносити допуски зі старого boot.
- Не повторювати фізичний STOP як плановий тест.
- Не вимикати Pi агентом.

Windows evidence: `C:\Users\user\Documents\UGV-Day42-secure-20261213\`

LIVE MOTION: BLOCKED.
