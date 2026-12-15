# DAY44 — перевірка допуску до встановлення SERVICE MODE

Погоджений кандидат d41992afe658ff7b8739f2d24e9b016e431bffdd. Git-об’єкти пакета прочитано для звірки SHA256. Sudo з pinned SSH доступний. Owner залишився активний, PID 3099, NRestarts 0, єдиний власник /dev/ttyACM1.

Встановлення заблоковано до зупинки Owner. Installer завершується з runtime_acceptance=PENDING. У live_hold_runner маршрут scripting-restart у неактивному SERVICE MODE вимикає bench одразу після постановки запиту в чергу. BenchMotorTest.enable(False) очищає цю чергу. Результат постановки в чергу не є FC ACK. Rollback цього installer відновлює файл і Owner, але не перезапускає відновлений Lua. Заміна файлів із цим SHA не дає перевіреного запуску або відновлення активного Lua в HOLD-only.

Окремий блокер стендового приймання: кандидат читає COMMAND_ACK та SERVO_OUTPUT_RAW з reader.messages, тоді як штатний reader їх не зберігає. Потрібен прийнятий запис вхідних кадрів із того самого Owner FD, без другого serial owner.

Мінімальна вимога до наступного кандидата: забезпечити штатну активацію і відновлення Lua в захищеному профілі з ACK від FC 1/1 та свіжим HOLD/DISARMED/APPLY після обох шляхів. Для стенду окремо довести ACK, ARM/DISARM, SERVO2/3 і свіжу RTData C/D. Встановлення, ARM, RELEASE і Motor Test не виконано.
