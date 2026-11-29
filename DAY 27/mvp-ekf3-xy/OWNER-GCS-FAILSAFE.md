# Rover 4.7.2 — HOLD при втраті Owner

## Підтверджені передумови

Для чинного одноосібного Owner десятисекундний пасивний USB OUT запис відновив усі 92 кадри `NAMED_VALUE_INT` (252) від 255/190 і нуль `HEARTBEAT` (0). У чинному пакеті є енкодер 255/190, але немає генератора періодичного heartbeat. Запис перевірив USB Owner, інші фізичні канали Pixhawk цей запис не охоплював.

Rover відстежує GCS за system ID. `MAV_GCS_SYSID=255`, `MAV_GCS_SYSID_HI=0` задають лише 255. Компонент, порт і тип heartbeat не відокремлюють процес Owner. Інший sender із sysid 255, зокрема GCS або роутер на іншому каналі, може підживлювати таймер HEARTBEAT, MANUAL_CONTROL або RC_CHANNELS_OVERRIDE. ELRS у штатному RC-шляху перевіряється окремо. Перед тестом зарезервувати 255 для Owner, відключити або змінити sysid інших MAVLink-клієнтів на їхньому боці та зафіксувати список вхідних джерел кожного активного порту. Не вмикати MAV_GCS_ENFRCE як заміну цій перевірці. [Перевірка sysid](https://github.com/ArduPilot/ardupilot/blob/Rover-4.7.2/libraries/GCS_MAVLink/GCS.cpp#L655) · [Оновлення heartbeat](https://github.com/ArduPilot/ardupilot/blob/Rover-4.7.2/libraries/GCS_MAVLink/GCS_Common.cpp#L4044)

Мінімальна зміна Owner — у наявному serial tick, тим самим енкодером/дескриптором, додати 2 Гц HEARTBEAT від 255/190. Надсилання має припинятися при втраті Owner або критичної працездатності керувального циклу. Окремий процес heartbeat не використовувати. Підтвердити CRC, ID, частоту та припинення потоку незалежним USB-записом. Rover не запускає цей failsafe, доки не побачить прийнятий heartbeat. [Таймер GCS](https://github.com/ArduPilot/ardupilot/blob/Rover-4.7.2/Rover/Rover.cpp#L324)

## Мінімальний набір для стенда

| Параметр | BIN №76 | Стенд |
|---|---:|---:|
| FS_GCS_ENABLE | 0 | 1, дія поширюється на AUTO |
| FS_GCS_TIMEOUT | 5 с | 2 с, нижня документована межа |
| FS_ACTION | 0 | 2, HOLD |
| FS_TIMEOUT | 1,5 с | залишити 1,5 с; спільна затримка реакції |
| MAV_GCS_SYSID / MAV_GCS_SYSID_HI | 255 / 0 | залишити; виключити інших sender із 255 |
| FS_OPTIONS | 0 | залишити; перевірку переходу робити з AUTO |
| FS_THR_ENABLE / FS_THR_VALUE | 1 / 910 | залишити; FS_ACTION=2 вплине також на цей тригер |
| FS_EKF_ACTION / FS_EKF_THRESH | 1 / 0,8 | залишити |

За чистого GCS-тригера дія настає приблизно через 2+1,5 с від останнього прийнятого heartbeat плюс дискретність циклу. За 0,10 м/с це близько 0,35 м до гальмування. Допуск визначити за виміряним часом до нейтралі та механічної зупинки і фізичним запасом, з урахуванням затримки, похибки пози й корпусу. Стендове значення не є допуском до короткого коридору. [Таймаут і дія Rover](https://github.com/ArduPilot/ardupilot/blob/Rover-4.7.2/Rover/failsafe.cpp#L42)

Перед зміною незалежно перечитати й приватно зберегти вихідні значення з ідентичністю FC та часом. У HOLD/DISARMED та з C/D фізично ізольованими записати FS_ACTION, FS_GCS_TIMEOUT, потім FS_GCS_ENABLE. Після кожного запису окремий PARAM_REQUEST_READ. При відмові припинити тест. Відкат до збереженого baseline: спершу FS_GCS_ENABLE, потім FS_GCS_TIMEOUT і FS_ACTION, незалежний readback трійки. Після відкату відновити вихідний Owner. Постійних записів у цій сесії не виконано.

## Ізольована перевірка без reboot

1. З C/D фізично знеструмленими, механічно зафіксованим шасі й окремо живим Pixhawk та серворейкою перевірити heartbeat Owner. Забезпечити незалежний запис режиму з Pixhawk DataFlash або пасивного штатного каналу без heartbeat 255. Не запускати семафор у другому процесі. Активувати AUTO у DISARMED лише якщо штатні передумови виконані. Зупинити тільки Owner, без штатної команди HOLD/DISARM від процесу; зіставити останній heartbeat, повідомлення GCS Failsafe та MODE AUTO→HOLD. Після повернення Owner підтвердити відсутність повернення в AUTO. Якщо AUTO блоковано, dry test лишається підготовкою до переходу, без висновку про HOLD.
2. Для приймального доказу в окремо дозволеному активному AUTO використати закріплений стенд із фізично виключеним передаванням руху машині, з погодженою схемою живлення та незалежними вимірюваннями. До втрати Owner зафіксувати реальну ненульову команду на обидва C/D і механічно відпущені гальма. Після втрати записати останній heartbeat, GCS Failsafe, MODE→HOLD, припинення ненульових DroneCAN RawCommand та фактичний стан C/D, час механічного притиску обох гальм. Підтвердити відсутність повторного тягового дозволу при відновленні Owner. HOLD задає нульову тягу в Rover, але Pixhawk може далі посилати нейтральні CAN-кадри. PWM не є механічним доказом. Наявний Pixhawk Lua у APPLY_ONLY і збережені стендові lease не доводять накладання гальм із відпущеного стану при ARM/AUTO. Потрібен підтверджений незалежний перехід гальм саме в руховому профілі; не обходити inhibit або STOP заради тесту. [Rover HOLD](https://github.com/ArduPilot/ardupilot/blob/Rover-4.7.2/Rover/mode_hold.cpp) · [DroneCAN RawCommand](https://github.com/ArduPilot/ardupilot/blob/Rover-4.7.2/libraries/AP_DroneCAN/AP_DroneCAN.cpp#L752)
3. За окремого дозволу на живлення, без ARM і руху, через VESC Tool у read-only зберегти firmware та App Configuration для C і D: CAN mode/ID, ESC index, timeout, timeout brake current, доступний timeout/kill status. Вимкнути Send alive і не використовувати команди мотора. Під час окремої стендової перевірки перервати потік RawCommand на вході кожного VESC, не знімаючи його живлення, і зафіксувати timeout та фактичну реакцію. Нульові оберти в початковому стані або продовження нульових CAN-команд самі по собі timeout не доводять. Зіставити поведінку саме з прочитаною версією firmware. [UAVCAN VESC](https://github.com/vedderb/bldc/blob/master/libcanard/canard_driver.c) · [VESC timeout](https://github.com/vedderb/bldc/blob/master/timeout.c)
