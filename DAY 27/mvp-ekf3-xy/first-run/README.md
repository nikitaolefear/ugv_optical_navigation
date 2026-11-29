# Cursor + Owner HEARTBEAT — офлайн-кандидат

Архів Cursor отримано 29.11.2026. SHA-256 — `98f5c54fee8dcbaef9df4c967ca3ed46db5d872a8a6815518cf2d6f21ec6a039`. Усі 10 записів внутрішнього SHA256SUMS збіглися. Відтворено базу Cursor з перевіреного B2-LOG і `../combined/stage.sh`. Усі три закріплені хеші збіглися. Cursor-патч застосовано без fuzz. HEARTBEAT перенесено в змінені Cursor контексти парсера і serial tick. Інтервал 0,5 с, єдиний FD/енкодер і перевірки DISARMED/STOP/inhibit/ізоляції збережені. Парсер відхиляє одночасний heartbeat-стенд та статичне EKF XY вікно.

Для відтворення на Pi, без відкриття serial і без служб:

```bash
base=/opt/stage3-b2-log.xTv13C
stage=$(mktemp -d /tmp/ugv-ekf-xy.XXXXXX)
bash ./stage.sh "$base" "$stage"
export PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH="$stage/owner:$stage/optical:$stage"
python=/opt/ugv-disarm/venv-owner/bin/python
"$python" ./test_first_run.py -q
"$python" ../test_owner_gcs_heartbeat.py -q
"$python" ../combined/test_combined.py -q
B2_REFERENCE=/run/ugv-stage3-operator/B2.conf "$python" -m unittest discover -s ../../06-operator/b2-log-overlay -q
```

Linux/POSIX без Windows-заглушок: 39 тестів Cursor, 3 HEARTBEAT, 9 EKF XY, 34 B2-LOG. Тести використовують справжній Linux-парсер і локальні IPC-сокети та тестові підставні пристрої. Живий heartbeat раніше перевірено на окремому патчі, не на цьому кандидатові. Архів, логи тестів Windows, приватні журнали та реальні boot-bound дозволи не публікували. JSON-шаблон містить незаповнені поля й не надає допуску.

## Що інтегровано та що блокує AUTO

| Ділянка | Результат |
|---|---|
| HOME | Одноразова дія в TX-off HOLD-only з перевіркою origin, можливістю замінити наявну HOME та незалежним читанням ID242/ID49. |
| ID32 | Runtime-запит 100000 мкс або відновлення стандартного інтервалу, з ACK. Фактичні 10 Гц ще треба виміряти. У B2-LOG bench цей side effect заборонений парсером. |
| Alignment і місія | Read-only причини відмови alignment; наявні перевірки актуального boot і хешів залишено. Root boot/request marker викликає наявний `MissionOwner.admit_execution()` одного разу. Місія має пройти штатні backup/upload/readback і мати підтверджене покриття. |
| Failsafe-параметри | Штатний `LogQueue.exchange` дає єдиний транспорт, timeout і guard на Owner tick. Наступний мінімальний крок — окремий фіксований apply/rollback для FS_ACTION=2, FS_GCS_TIMEOUT=2, FS_GCS_ENABLE=1 з актуальним baseline та durable intent, без довільних ID/значень. Незалежний PARAM_REQUEST_READ із перевіреним індексом та джерелом після кожного запису. Відкат спершу FS_GCS_ENABLE. Цей запис у кандидата ще не реалізовано. Протокол LOG_DISARMED не змінено. |
| Переходи фаз | `safety_ready` вимагає HOLD-only для upload, а `traction_readiness` відхиляє HOLD-only для виконання. Перезапуск знищує поточний proof місії. Пропозиція для узгодження з Cursor — залишити одну сесію Owner із явною зміною фази після VERIFIED і незалежного підтвердження фізичного дозволу. При втраті guard відкликати допуск і вимагати ручного повторного дозволу. |
| ExternalNav в AUTO | Наявний isolated planar writer припиняє TX при виході з HOLD/DISARMED. `admit_execution()` потребує живого TX до запуску. Потрібен обмежений операційний режим на наявному writer з явним stationary preflight, переходом до дозволеного AUTO й відкликанням за stale pose/heartbeat, STOP, loss або відступом від коридору. Поточний heartbeat-стенд навмисно не працює в ARMED. |
| Межі першого проїзду | Код перевіряє загальне покриття, alignment, свіжість і traction readiness. Поля ID23/0,50 м у scope шаблону не є виконуваним обмеженням. Межі однієї секції, фактичних 0,10 м/с і кінцевої зони зупинки ще не enforced. Майбутній допуск має звірити точний вміст верифікованої місії зі схваленим відрізком, фактичну швидкість і межу відсікання та відкликати рух при порушенні. |

Поточний результат — кандидат для ізольованої інтеграції, допуск виконання закритий. Реального узгодження з Cursor через окремий канал не проводилось; таблиця фіксує пропозицію та відкриті рішення. Production Owner, ARM, тяга, ExternalNav TX і параметри Pixhawk у цій роботі не змінювалися.

## Продовження після 236ec5e

`limits-failsafe.patch` накладається в тому самому `stage.sh`. Новий цільовий тест `test_first_run_limits.py` запускається з тим самим PYTHONPATH. Увесь кандидат лишається офлайн.

### Обмеження місії

З opt-in `--mission-admission-marker` приймається лише запит HOME → 0,50 м без повернення. Допуск перевіряє, що MissionTransfer у VERIFIED і очікувана місія дорівнює компільованому вперед маршруту для LOCAL_HOME_NORTH з єдиною кінцевою точкою і двосекундною зупинкою. Потрібні прочитані WP_SPEED 0,05–0,10 м/с, WP_RADIUS більше нуля і менше 0,50 м, readback того самого покоління heartbeat та LOCAL_POSITION_NED віком до 0,25 с із горизонтальною швидкістю не вище 0,10 м/с. За втрати цих умов чинний MissionOwner відкликає допуск і просить latched HOLD. Профілі без opt-in не змінені. WP_SPEED задає швидкість навігації; телеметрія дає окремий контроль фактичної швидкості. [Rover 4.7.2 waypoint speed](https://github.com/ArduPilot/ardupilot/blob/Rover-4.7.2/libraries/AR_WPNav/AR_WPNav.cpp#L24)

Реакція Owner та фізична зупинка лишаються умовами стендового приймання. За останнім heartbeat таймер Rover може дати приблизно 3,5 с до HOLD, що при 0,10 м/с становить близько 0,35 м до додавання фактичного гальмівного пробігу, габариту й похибки. Ціль 0,50 м не обмежує пробіг при відмові. Коридор і незалежний failsafe потрібно підтвердити до руху.

### Вузька транзакція

`log_client.py failsafe_apply` та `failsafe_restore --transaction ID` використовують чинні UID-перевірки, один слот LogQueue, root marker B2-LOG на поточну сесію і ті самі захисти ізоляції, STOP, inhibit та HOLD/DISARMED. Marker action — `failsafe_apply -` або `failsafe_restore ID`. До apply потрібні штатний paced discovery на цій сесії, свіжий heartbeat Owner та незалежно перечитана трійка, що збігається з погодженим baseline (0, 5, 0). Погоджені targets (2, 2, 1). Сторонні параметри чи значення не приймаються. FS_GCS_TIMEOUT використовує REAL32, FS_ACTION і FS_GCS_ENABLE — INT8, тип звіряється з inventory.

Окремий приватний durable intent зберігає baseline перед першим записом. Після кожного PARAM_SET виконується новий індексований PARAM_REQUEST_READ; echo не є підтвердженням. Відкат явно авторизується тим самим механізмом, спочатку FS_GCS_ENABLE, потім FS_GCS_TIMEOUT, потім FS_ACTION. Після невизначеного запису зберігається intent; повторний apply блокується, відкат виконується з новим readback. Під час транзакції діагностичні запити параметрів призупинено; черга не запускає запис під час активного LOG_DISARMED. Тестування виконано зі змодельованим транспортом, запису на Pixhawk не було.

### Руховий профіль поки закритий

Окремої пропозиції Cursor після 236ec5e ще не отримано. Через відсутність провайдера механічного brake feedback `BrakeLink.traction_ready()` повертає False, а чинний Lua/HOLD-only writer має окремі заборони для ARMED/AUTO. Не додано програмного замінника фізичного feedback. Переходи фаз в одній сесії та операційний ExternalNav + HEARTBEAT лишаються незавершеними. Цей пакет можна використовувати для офлайн-тестування та, за окремим дозволом, вузької перевірки стендової транзакції. До комплексного AUTO-тесту він ще не готовий.

## Ізольована фаза AUTO у чинному B2-LOG

`isolated-auto-phase.patch` накладається в тому самому `stage.sh`. Запуск не входить до цього коміту. Один opt-in `--first-run-auto-bench` у чинному B2-LOG вимагає heartbeat, атестований Observer, профіль місії і чинний `--mission-admission-marker`. Старі ExternalNav TX та статичні EKF XY вікна несумісні з цим opt-in.

- **CLOSED.** ExternalNav TX закритий. Підготовка місії використовує штатний `MissionTransfer`, HOLD/DISARMED, STOP та inhibit.
- **PREPARING → READY.** Boot/request маркер споживається один раз тільки за перевіреної точної місії та підтвердженого покриття. Той самий Owner і той самий `VERIFIED` transfer залишаються. Наявний planar writer передає лише ID23 за чинної ізольованої атестації. READY потребує свіжого TX й валідного EKF. Додаткові параметричні та DataFlash обміни під час фази заблоковані; TIMESYNC оновлюється через наявний ClockProbe.
- **AUTO_DISARMED.** Фаза спостерігає штатний перехід режиму. Вона не надсилає команду AUTO або ARM і не викликає `admit_execution()`. HEARTBEAT, ExternalNav і MissionOwner працюють у тому самому serial tick. STOP лишається зафіксованим, inhibit активний, BrakeLink лишається HOLD-only.
- **FINISHED / REVOKED.** Повернення в HOLD завершує одноразове вікно. STOP-вхід, ARM, stale pose/EKF/SRC2, втрата атестації, розрив Owner або 30 с від допуску закривають вікно. При втраті guard Owner ставить latched HOLD і припиняє ExternalNav та heartbeat. Жоден terminal стан не відновлює фазу за старим маркером. Причина режиму в незалежному записі потрібна, щоб відрізнити GCS failsafe від EKF failsafe та HOLD від Owner.

Для стендового AUTO потрібні фізично знеструмлені C/D, зафіксоване шасі, E-STOP під рукою в оператора, підтверджена місія з покриттям, актуальний SRC2/TIMESYNC та незалежний запис Pixhawk. Увімкнення LOG_DISARMED, якщо воно потрібне, виконується штатною окремо дозволеною транзакцією перед фазою. Якщо Owner зупинено, штатний recover в новій сесії закриває незавершений запис. Цей етап дозволяє спостерігати AUTO → HOLD та механіку гальм на ізольованому DISARMED стенді. Він не підтверджує зупинку з ненульової тяги в ARMED/AUTO.

### BrakeLink і фізичний допуск

`BrakeLink.traction_ready()` зараз безумовно повертає False. Він не вимірює гальма. У зовнішньому gate `OwnerProductionStop.traction_readiness()` потрібні активний BrakeLink, відсутність HOLD-only та inhibit, живий native interlock, чисті STOP/journal і незалежне brake feedback. Окремі release gates вимагають свіжі RC/CH8 та нейтральний throttle, валідний lease, відключену тягу, підтверджені HOLD/DISARMED і нерухомість. Успішний запис PWM або RELEASE не підтверджує фізичного положення.

На машині доступні PWM SERVO5/6, RC, GPIO17, Pixhawk heartbeat, візуальне спостереження механіки та загальний E-STOP, який оператор підтвердив. Оператор також підтвердив утримання вже затиснутих гальм після зняття живлення. Поки немає незалежних машинозчитуваних сигналів фактичного положення обох гальм та стану відсікання C/D, підключеного InterlockIO і доказу zero-speed/restart interlock.

Мінімальний апаратний допуск до автономного руху — свіжий, діагностований зворотний сигнал фактичного стану кожного гальма, контроль стану шляху дозволу тяги до обох C/D, незалежна від Pi реакція на STOP/втрату Owner і підтвердження нерухомості та ручного повторного допуску. Потрібно виміряти накладання гальм із відпущеного стану. Робочий ARMED/AUTO з живим heartbeat та ExternalNav лишається закритим до підтвердження цих входів і завершення переходу з HOLD-only без перезапуску.
