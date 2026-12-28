# Web HMI Beta 1.0 · CURSOR 1 / 2
База 5fd57146e9ae58eacbe640b807a0be5de800cc5c. Backend володіє лише цим каталогом.
HTTP /api/beta1, JSON, Authorization Bearer <token>. Локальний проксі одного origin.
Ролі operator та engineer читають стан, керують місіями й сервісом. Лише engineer читає engineering.
Лише simulator працює з /owner/*. DEMO окремий процес. LIVE зарезервовано,
без підключеного Owner 503, жодної підстановки DEMO. Не передавати токени у URL.
Окремий профіль LIVE_READONLY приймає кадри фізичного Owner лише для читання.
У LIVE_READONLY усі операторські командні POST, включно зі STOP, відхиляються
кодом 409 readonly. Інженерні гальма 503 readonly. Внутрішній прийом кадрів
адаптера `/owner/frame` і `/owner/request` лишається лише для ролі simulator.
DEMO-цикли вимкнені. Кадр DEMO у цьому профілі відхиляється. LIVE_READONLY не є
дозволом на ARM, тягу чи LIVE-керування. STOP у цьому профілі є лише
відображенням фізичного стану Owner.
Помилка 400/401/403/404/409/503 {"error":{"code":"blocked"}}. Час Unix ms.

* GET /state і /telemetry → {transport,phase,service,stop,armed,brake,pwm_us,fresh,age_ms,
  telemetry,plan,pending,ack,profile,defaults,stats,log}. Невідоме null.
  phase IDLE READY RUNNING PAUSED STOPPING COMPLETE CANCELLED STOPPED.
  profile = {map_id,min_m,max_m,markers:[{id,m}],limits,defaults}.
  HOME 0, +m вперед, проєктний крок 2.5 m, координати лише з карти.
  limits містить [min,max] для кожного ключа defaults
  forward_mps, reverse_mps (модулі), accel_mps2, decel_mps2, tolerance_m.
* PUT /defaults з повним набором → defaults.
  POST /plan з місією → plan {mission,target_m,nearest_id,offset_m,distance_m,direction}
  direction FORWARD BACKWARD HERE або null. Місія
  {"name":"A","map_id":"test","type":"GO_TO_DISTANCE","m":3.2,"favorite":false}.
  GO_TO_MARKER використовує marker_id замість m, RETURN_HOME без аргументів.
  params необов'язковий повний набір, favorite за замовчуванням false.
* GET /missions?q= → масив місій з id. POST /missions або /missions/import
  з місією → збережена місія. GET /missions/<id> та /missions/<id>/export → місія.
  PATCH /missions/<id> з полями змін, POST /missions/<id>/copy → місія.
  DELETE /missions/<id> → {}. Вибір через POST /plan.
* POST /commands {"action":"ARM"} → 202 pending {id,action,...}.
  ARM DISARM START PAUSE RESUME CANCEL STOP RESET SERVICE_ON SERVICE_OFF APPLY RELEASE.
  STOP фіксується. Для руху потрібен новий явний ARM після безпечного DISARMED.
  Для SERVICE після STOP потрібен явний RESET: він знімає лише latch STOP і не виконує ARM, RELEASE чи START.
  SERVICE_ON при активному STOP дає 409 stop_latched.
  GET /owner/request → {pending,traction_allowed,service,stop,brake,velocity_mps}.
  Опитування ≤100 ms, виконувати id одноразово, за втрати зв'язку зупинити тягу.
  STOP скасовує попередній id. STOP та SERVICE блокують також RC на боці Owner.
* POST /owner/frame → {}. Повний знімок DEMO
  {"transport":"DEMO","ts_ms":1,"armed":false,"stopped":true,"safe":true,
  "localized":true,"oriented":true,"position_m":0,"speed_mps":0,
  "inhibit":false,"watchdog_ok":true,"estop":false,"brake":"APPLY",
  "pwm_l_us":1500,"pwm_r_us":1500,"ack":{"id":"...","ok":true},"data":{}}.
  ts_ms строго зростає, TTL 500 ms, ack необов'язковий, echoed у state.ack після
  перевірки стану. safe включає допуск Owner та відсутність конфлікту RC.
  stopped означає підтверджений повний спокій. brake команда обох каналів, PWM
  не доводить фізичний стан. Після втрати допуску немає auto-resume.
  data — об'єкти підсистем battery, vesc_c (2), vesc_d (1), externalnav, camera,
  pi, pixhawk, can, mavlink, elrs, wifi, owner, safety, traction, brakes.
  Кожна має ts_ms та поля вимірів, наприклад voltage_v,current_a,power_w,soc_pct,
  temp_c,duty (частка),rpm,motor_a,battery_a,fault,hz,markers,yaw_deg,
  heartbeat,mode,ekf3,command_ack,statustext,channels,failsafe,gpio17,rx,tx.
  Лише очищені дані без секретів. Пропущені поля невідомі.
  Статуси АКБ і VESC рахуються лише з відповідного об'єкта data.battery,
  data.vesc_c або data.vesc_d. Напруга VESC не замінює невідому АКБ.
  Якщо джерела немає або вимір не підтверджено — UNKNOWN. Застаріле — STALE.
  АКБ: OK або FAULT за власним fault. VESC: IDLE, ACTIVE, FAULT або OK.
  GET /state і /telemetry додають power.{battery,vesc_c,vesc_d} і status
  на наявних джерелах. Поля вимірів Frontend Beta 1.0 зберігаються.
  deployment.live_confirmed і live_drive_deployed лишаються false:
  наявність коду Backend і DEMO-кадрів не є LIVE-розгортанням.
  У LIVE_READONLY додатково: deployment.readonly=true, commands_blocked=true,
  live_owner_connected=true лише як ознака підключеного read-only адаптера.
* GET /logs/operator або /logs/engineering → масив {ts_ms,actor,category,...}.
  Фільтри from_ms,to_ms,actor,category. format=csv або jsonl, для engineering також zip.
  CSV містить JSON деталей.

## Уточнення для інтеграції

Приклад map_id для demo.json — synthetic-test-only. Див. README.md для запуску.
У state поле brake є запитом, confirmed_brake є свіжим повідомленням Owner.
pwm_us дорівнює числу, null або MISMATCH. telemetry містить поля кадру без ack
та PWM каналів і об'єкт data з age_ms та fresh по кожному джерелу.
Owner передає brakes.pwm_l_us і brakes.pwm_r_us у data для інженерного огляду.
Після перезапуску підтвердити STOP. Внутрішня дія COMPLETE у pending вимагає
ACK з stopped=true і brake=APPLY в межах допуску. ARM вимагає APPLY і stopped.
STOP не скидається при ACK STOP. На відмову або таймаут pending змінюється на STOP.
Для формату помилок передбачено також 413 too_large, максимум 65536 байтів.
Схема журналу {ts_ms,boot,version,transport,actor,category,details}.
Усі числові межі часу та розмірів тут є налаштуваннями локальної реалізації.

## Інженерні гальма Beta 1.0 · CURSOR №1

Виключно DEMO. Усі чотири маршрути потребують Authorization: Bearer <engineer>.
У цьому локальному профілі автентифікований ID є спільним технічним обліковим
записом engineer. Клієнт не задає ID виконавця. Стан механіки обох каналів
завжди UNKNOWN. PWM показує лише вихід симулятора.

|Метод|Маршрут|Успіх|
|---|---|---|
|GET|/api/beta1/engineering/brakes/state|200, стан каналів і останній ACK|
|POST|/api/beta1/engineering/brakes/commands|202, ID прийнятого запиту|
|GET|/api/beta1/engineering/brakes/calibration|200, остання збережена ревізія|
|PUT|/api/beta1/engineering/brakes/calibration|200, нова повна ревізія|

### Команди

Приклади окремих тіл POST для першої ревізії. Кожне натискання отримує
новий request_id (1–80 латинських літер, цифр, крапок, дефісів, підкреслень).
Надсилати по одній команді, чекати завершення попередньої.

~~~jsonl
{"request_id":"demo-01","revision":1,"channel":"L","action":"POSITION","pwm_us":1250}
{"request_id":"demo-02","revision":1,"channel":"R","action":"RELEASE"}
{"request_id":"demo-03","revision":1,"channel":"BOTH","action":"NUDGE","delta_us":-5}
{"request_id":"demo-04","revision":1,"channel":"L","action":"NUDGE","direction":1}
{"request_id":"demo-05","revision":1,"channel":"R","action":"APPLY"}
{"request_id":"demo-06","revision":1,"channel":"BOTH","action":"APPLY"}
~~~

BOTH/L/R застосовні до кожної дії. POSITION задає абсолютне ціле число мкс.
Для NUDGE вказати одне поле. delta_us = ±1, ±5, ±10 або ±50, або direction =
±1 для кроку step_us кожного каналу. Відлік від попередньої цілі, спочатку
від свіжого показу. BOTH перевіряє обидва канали до виконання, без обрізання.
Однаковий request_id після прийняття дає 409 навіть після перезапуску.
Повторного виконання чи автоматичного повтору немає.

Відповідь 202 на перший приклад

~~~json
{"request_id":"demo-01","revision":1,"channel":"L","action":"POSITION","pwm_us":1250,
 "id":"a200ab3b21234a0ca654d83fbbd0760e","ts_ms":1798011000000,"target_us":{"L":1250,"R":999}}
~~~

GET state після виконання

~~~json
{
  "transport":"DEMO","active":true,"fresh":true,"ts_ms":1798011000050,
  "boot_id":"b292be6f1c5648c9a6e3e6090bc9ccaf","revision":1,"lease_ms":4950,
  "apply_required":false,"available":true,"stop":false,"mismatch":false,
  "L":{"target_us":1250,"reported_us":1250,"mismatch":false,"mechanical_state":"UNKNOWN"},
  "R":{"target_us":999,"reported_us":999,"mismatch":false,"mechanical_state":"UNKNOWN"},
  "pending":null,
  "ack":{"id":"a200ab3b21234a0ca654d83fbbd0760e","request_id":"demo-01","action":"POSITION",
         "channel":"L","revision":1,"pwm_us":1250,"target_us":{"L":1250,"R":999},
         "ts_ms":1798011000000,"confirmed_ms":1798011000050,"ok":true}
}
~~~

pending має схему відповіді 202 або null. ack містить останній завершений
інженерний запит або null. Перевірити збіг id, request_id і ok. При ok=false
є reason, наприклад STOP, timeout, owner_restart або engineering_interlock.
Таймаут ACK 2 с. Підтвердження потребує свіжого кадру Owner і відповідності
кожного PWM власній цілі з урахуванням tolerance_us. Без свіжих даних
reported_us та mismatch дорівнюють null. У старому /state додано
engineering_active. За різних коректних PWM спільний pwm_us = null.
Під час позиціонування brake може бути null. Не домислювати стан.

### Калібрування

PUT передає повний профіль без службових полів. Позиції, межі й допуск
у цілих мкс. Початковий синтетичний профіль обох каналів має min_us=apply_us=999,
max_us=release_us=2000, step_us=1 і tolerance_us=0. Нижче суто тестові числа.

~~~json
{
  "expected_revision":1,"reason":"Незалежні демонстраційні положення",
  "L":{"min_us":800,"max_us":2100,"apply_us":950,"release_us":1900,"step_us":5,"tolerance_us":2},
  "R":{"min_us":800,"max_us":2100,"apply_us":1100,"release_us":1800,"step_us":10,"tolerance_us":1}
}
~~~

Відповідь PUT і наступного GET calibration

~~~json
{
  "revision":2,
  "L":{"min_us":800,"max_us":2100,"apply_us":950,"release_us":1900,"step_us":5,
       "tolerance_us":2,"revision":2,"timestamp":1798011001000,"engineer_id":"engineer"},
  "R":{"min_us":800,"max_us":2100,"apply_us":1100,"release_us":1800,"step_us":10,
       "tolerance_us":1,"revision":2,"timestamp":1798011001000,"engineer_id":"engineer"}
}
~~~

Обидва канали версіонуються в одній транзакції SQLite (brakes.sqlite).
timestamp у мс Unix. reason обов’язковий, до 200 символів. Межі DEMO
1 ≤ min_us < max_us ≤ 65535 є програмним діапазоном, не межами обладнання.
Обидві кінцеві позиції всередині меж. Крок 1/5/10/50. tolerance_us за
замовчуванням 0, невід’ємний, подвоєний допуск менший за відстань між
положеннями. PUT не змінює PWM, навіть під час позиціонування.
Після запису зробити окремий BOTH/APPLY з новою revision. Захисний STOP
також завантажує збережений профіль і застосовує APPLY.

### Доступність кнопок і підключення

1. Для локального інтегрованого запуску можна задати BETA_ENGINEER у середовищі
   перед Demo.ps1 Start (окремий випадковий секрет, наприклад 32 hex-символи).
   Без нього лаунчер генерує випадкове значення. Чинний проксі на 127.0.0.1:8765
   передає явний Authorization. Без нього діє лише операторський доступ.
   Не зберігати секрет у репозиторії, URL, JavaScript чи localStorage.
2. Завантажити calibration і state. Опитувати state через 250–500 мс.
   В активній вкладці додавати X-Brake-Request з request_id останньої прийнятої
   команди цього клієнта. Тільки збіг із поточним запитом поновлює 5 с
   контролю зв’язку з екраном. Якщо вкладка втратила зв’язок, Backend
   запитує STOP і APPLY. Звичайне опитування без заголовка строк не подовжує.
3. Команди доступні лише при available=true, fresh=true, stop=false,
   pending=null. Backend і Owner перевіряють DISARMED, нерухомість, заборону
   тяги, відсутність дозволу ELRS, місії в роботі й SERVICE. Підготовлений
   план без START не є активним рухом. При apply_required=true з команд
   дозволено тільки BOTH/APPLY. Під час pending вимкнути також збереження.
4. Перша команда входить у режим. Поки active=true, ARM/START/RESUME,
   SERVICE і вибір плану заблоковано. Для виходу надіслати BOTH/APPLY і
   дочекатися ACK та active=false. STOP завжди доступний через чинний
   POST /api/beta1/commands з {"action":"STOP"}. Втрата зв’язку Owner,
   перезапуск і STOP скидають інженерне позиціонування. Не відновлювати
   його після перезавантаження сторінки. Операторський SERVICE окремий.
5. На 409 revision перечитати профіль, на duplicate_request звірити ACK.
   При помилці не надсилати повтор з новим ID автоматично.

Приклад помилки — {"error":{"code":"limits"}}. Коди HTTP

|HTTP|code|
|---|---|
|400|invalid, limits, step|
|401/403|unauthorized, forbidden|
|409|blocked, engineering, revision, apply_required, duplicate_request|
|503|owner_unavailable, transport_unavailable, storage|

### Обмін з наявним Simulator Owner

Owner передає data.owner.boot_id/link_epoch/heartbeat, data.elrs.traction_allowed
і failsafe, data.traction.allowed, data.brakes.revision/engineering, окремі
pwm_l_us, pwm_r_us. Для інженерної команди pending.action=ENGINEERING.
operation містить тіло POST. target_us, calibration, exit, boot_id, link_epoch
передає тільки Backend. Owner повертає штатний ack={id,ok} у кадрі.
STOP передає калібрування лише через /owner/request. Ревізії та request_id
зберігаються між запусками. Незавершена команда не відновлюється.

### Діагностика STOP (DEMO)

`GET /state` та `GET /telemetry` мають два додаткові поля:

- `stop_diagnostic`: знімок при першому STOP поточного latch або null.
  Повторне STOP/відмова не підміняють первинну причину. Лише чинне
  підтвердження ARM, яке і раніше знімало STOP, очищає активний знімок.
- `last_stop_diagnostic`: останній знімок STOP, окрім перезапуску,
  або null. Зберігається в окремому записі SQLite незалежно від ротації
  журналу. При перезапуску активною причиною є restart, попередній
  інцидент показаний окремо. Жодна місія не відновлюється автоматично.

Знімок містить reason, actor, ts_ms, phase, fresh, age_ms, admitted,
service, pending_action, pending_age_ms, last_ack_action, last_ack_ok,
brake_requested, brake_reported, виміряні position_m/speed_mps, PWM,
прапорці безпеки останнього кадру, owner_stop, числові/логічні коди
vesc_c_fault/vesc_d_fault та (за наявності) cycle з completed/repeats/leg.
Для cycle_interlock фіксується rejection_code з чинної перевірки.
Невідомі виміри null; при fresh=false значення є історичними, не поточними.
Причина означає першу зафіксовану умову STOP Backend, а не доведену фізичну
першопричину. Поля не беруть участі в допусках або керуванні.

Перший STOP має details.diagnostic у журналі stop та в структурованому
експорті ZIP. Запис асинхронний, як інші події: за аварійної втрати
живлення до commit або переповнення черги збереження не гарантоване
(контроль log.lost). Тест перезапуску виконується після штатного запису.
