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
