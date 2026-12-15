# DAY44 — приймання Lua й Owner після встановлення

База b21212df80cd17d6a05907df7ebaa3f444944559. Короткий read-only зріз: Owner PID40152 active, NRestarts0, HOLD/DISARMED, свіжий APPLY 999/999, STOP true, SERVICE MODE inactive, KEEP і MT permit відсутні. Двигуни лишалися від'єднаними.

Свіжі S3SRC1 підтверджують Stage 3 observer. Повідомлення, специфічного для версії ugv_brake.lua, доступний read-only канал не показав. Встановлений файл і прийнятий restart вже підтверджені в попередньому звіті. Runtime identity нового Lua лишається UNCONFIRMED. SCR_RUN_CHECKSUM у 4.7.2 задає очікуваний checksum для pre-arm і саме читання параметра не вимірює поточний runtime checksum. PARAM_SET не виконували.

Зараз FC повідомляє PreArm: Radio failsafe on і PreArm: VisOdom: not healthy. Rover 4.7.2 викликає arming.arm(MOTORTEST) з DISARMED до тимчасового приглушення своїх failsafe. Цей виклик проходить загальні pre-arm checks, що включають RC і VisOdom. Обидва свіжі повідомлення є блокерами за чинних перевірок. Не використовувати вже ARMED стан, priming чи обхід ARMING_CHECK для обходу. Стандартний Motor Test після ARM також тимчасово вимикає GCS/throttle/crash failsafe. Це окреме обмеження для вимоги збереження цих перевірок під час тесту.

Автоматичний HOLD-only навмисно відхиляє SERVICE enter. Зараз допуск лише на коротку read-only перевірку відновленого штатного RC link і здоров'я штатного джерела VisOdom з фізично від'єднаними двигунами. ExternalNav TX потребує окремого допуску, якщо штатне підтвердження VisOdom від нього залежить. WEB MANUAL потребує свіжого boot-bound допуску. Підключення моторів — тільки оператором після штатного знеструмлення силової частини і підтвердження безнапругового стану. Після підключення спочатку захищений read-only зріз. Motor Test, ARM і RELEASE не допускати на підставі цього звіту.

Доказ Windows lua-acceptance-readonly.json, SHA256 52e3176c6a43caad853b5cc9bef33614618c816650aba33a44f3adbda21c65a4. Pi, Pixhawk, VESC та служби не змінювали.
