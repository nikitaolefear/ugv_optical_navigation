# Web HMI Beta 1.0 · CURSOR 1 / 2
База 5fd57146e9ae58eacbe640b807a0be5de800cc5c. Backend володіє лише цим каталогом.
HTTP /api/beta1, JSON, Authorization Bearer <token>. Локальний проксі одного origin.
Ролі operator та engineer читають стан, керують місіями й сервісом. Лише engineer читає engineering.
Лише simulator працює з /owner/*. DEMO окремий процес. LIVE зарезервовано,
без підключеного Owner 503, жодної підстановки DEMO. Не передавати токени у URL.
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
  ARM DISARM START PAUSE RESUME CANCEL STOP SERVICE_ON SERVICE_OFF APPLY RELEASE.
  STOP фіксується, новий явний ARM після безпечного DISARMED і зняття зовнішніх блокувань.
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
