# ЗВІТ CODEX | DAY 37 — D6.6 INDEPENDENT ACCEPTANCE

Дата — 08.12.2026

**INDEPENDENT SOFTWARE ACCEPTANCE — FAIL.** Кандидат не прийнятий. Операторський HMI показує Yaw, а штатний rollback після SIGKILL залишає тимчасовий файл у дереві встановлення.

## Середовище та вхідні дані

| Поле | Результат |
| --- | --- |
| Execution environment | Windows PowerShell, `wt.exe` і `wsl.exe` доступні. |
| Windows hostname | `Mykyta` |
| WSL2 | Ubuntu-24.04, x86-64, ядро `6.18.58.1-microsoft-standard-WSL2`. Дистрибутив запущено штатною командою зі стану Stopped. |
| Independent worktree | `C:\Users\user\UGV-Day30\independent-d66`, гілка `feature/ugv-day37-stage-d66-independent-acceptance`. |
| Independent Linux isolation | Нове root-дерево з `pivot_root` та від’єднаним зовнішнім коренем. Власні mount, PID, network, UTS, IPC і cgroup namespaces. Окремий systemd як PID 1, окремі `/run` та абсолютні шляхи встановлення. Лише loopback і його локальні маршрути. Тестові пристрої без USB, serial чи camera, відсутні Windows mounts і sysfs hardware bus. Три інертні systemd units були inactive на старті. |
| Candidate SHA | `da432e214cf11f5774224c3184b9c49671c0e4c1` |
| Corrected runbook | Git-об’єкт із `6c6f6f2730ade32692b6f1ab9c39c21d1f234b9b`. Використано його production paths і контрольні суми, ізоляцію створено окремо. |
| Package SHA256 | `3c9660e53ea950ef63bdd2987f5b8bdb64f6f2f7122c09d42645340a9f1cbffc` |
| Package integrity | 120569 байтів, 37 унікальних файлів, 36/36 SHA256SUMS, LF. Перевірка типів файлів і сигнатур ключів та токенів не виявила приватних артефактів чи діагностичних архівів. |
| Production dependencies | Усі 12 pinned залежностей збіглися до встановлення, після встановлення та після rollback. Повний production service stack з апаратними модулями у цьому стенді не запускався. |

Stage B відтворено штатною командою `stage` з архіву прийнятого SHA `98d8643150f17bb1a747a0b94ae258f7cfe5bab9` і копій pinned файлів із Windows private baseline. SHA-256 Stage B архіву `cfa7b0c66730c1fbbea82bf9af1a8268a2ca721e209df56ddfa7243ed876afaf`. Підтверджено 35/35 staged hashes та 38/38 початкових станів TARGETS і dependencies. Дані попереднього стенда Cursor не використані як тестова база.

## Фактичні сценарії

| Сценарій | Результат |
| --- | --- |
| A — Installation | PASS. Штатна інсталяція з точної Stage B бази. |
| Installed TARGETS | 26/26 digests і mode/UID/GID згідно з локальними файлами-еталонами installer. Три заміни, 23 додавання. |
| B — Installed runtime | PASS для startup/shutdown та HTTP перевірок із тестовими джерелами. Шість цільових тестів виконано з установлених модулів. Для HMI використано допоміжні модулі та шаблони з Git snapshot, in-memory auth store, тестовий engine і заглушку клієнта. Пінований IPC імпортовано зі встановленого дерева. Production daemon startup не перевірявся. Окрема вимога до загального HMI не виконана. |
| C — Rollback | PASS. Три початкові digest і mode/UID/GID відновлено, 23 додані файли прибрано, усі 12 dependencies збіглися. |
| D — Wrong baseline rejection | PASS. На окремій копії Stage B змінено один байт у `app.py`, installer відхилив baseline. Контрольований набір файлів не змінився. |
| D — Damaged payload rejection | PASS. Змінено один байт у копії розпакованого payload. `sha256sum --strict` відхилив файл до першої заміни. |
| E — Installer safety gates | PASS. Окремо підтверджено відмови без inhibit marker, з активним `ugv-hmi-auth.service` (тестовий `/bin/true`) та під UID 65534. Усі 38 контрольованих станів незмінні після відмов. |
| F — Interrupted installation recovery | FAIL для точного дерева. SIGKILL на третьому `rename` залишив дві завершені заміни. Штатний rollback відновив 38/38 контрольованих станів, але залишив один файл `.day37-d64-*`. |

Stage B restoration pins для C і F

- `app.py` — `7eb621d2ab7d73fac807453de81097e0496c0dcfd4e8d86784a4d7d4e3e0bf2b`
- `index.html` — `84a60aca93bdf63a9fcd10b091540717568a4ff26c349ccf49a08913390dc8da`
- `hold_runner.py` — `ed9f67fdf45eee4e725edb46e11e58296882c5ebd17d09bda91f221c65f19488`

## Safety acceptance

- Single Owner і single MissionBackend підтверджені тестами підключення та відмови при повторному підключенні. AST встановленого `hold_runner.py` підтвердив один `owner_tick` і один виклик підключення з наявними `production`, `reader`, `nav` та `diagnostics`. Тести передали ті самі тестові telemetry cache та optical objects, без повторного запуску джерел чи ExternalNav TX.
- STOP latch і movement inhibit підтверджені. Початковий стан INACTIVE. Сценарій після втрати і відновлення зв’язку підтвердив відсутність auto-resume. Закриття runtime відкликало admission.
- Authentication / CSRF / route permissions підтверджено на встановленому app. Анонімний mission status повертав 401, користувач без права на мутацію отримував 403, відсутній CSRF, cross-site і сторонній Origin відхилялись.
- Physical output isolation підтверджено стендом і runtime. `MockMotionSink`, `MockBrakeSink`, `real_output_enabled=false`. Reverse заблокований, duty під час reverse дорівнював нулю, програмна межа VESC ±2%.
- Production velocity — UNCONFIRMED. Physical brakes — UNKNOWN. Fully autonomous mission — BLOCKED. Операторське спостереження не зараховано як фізичний feedback.
- Панель місії не показує X/Y/YAW. Загальна операторська сторінка показує Yaw. Ця вимога не пройдена.

## Дефекти для окремого завдання Cursor

1. **Блокер приймання, невідповідність HMI.** `bundle/candidate/frontend/auth/web_hmi/templates/index.html:8`, сторінка з `create_app.<locals>.index()` у `bundle/candidate/frontend/auth/web_hmi/app.py:261`. На ізольованому стенді відкрити `GET /` із сесією з правом `status.view` і перевірити HTML. Очікувано операторська сторінка не показує X/Y/YAW. Фактично містить видимий напис `Yaw:` і `id="yaw"`. Елемент є також у Stage B, а вимога D6.6 поширюється на всю операторську сторінку.
2. **Блокер приймання, неповне очищення після переривання.** `bundle/bundle.py:137`, `replace()` створює файл `.day37-d64-*`, а `finally` на рядку 153 видаляє його за звичайного завершення. У чистій одноразовій Stage B копії з усіма gates запустити `strace -f -e inject=rename:signal=KILL:when=3 python3 bundle.py install .`, підтвердити SIGKILL і виконати `python3 bundle.py rollback .`. Очікувано повне відновлення дерева Stage B. Фактично 38 контрольованих станів відновлені, а в каталозі frontend `payload/production_stop` лишився один тимчасовий файл. Повторено у кількох незалежно підготовлених копіях.

## Артефакти та статус

Private logs — `C:\Users\user\Documents\UGV-Day37-secure-20261208\independent-acceptance\`. Підсумковий прогін — `execution-12.log`, `scenarios.log`, `sigkill.trace`. Там збережені команди, hashes, режими та виходи сценаріїв.

- Accepted candidate SHA — відсутній.
- ARM64 ACCEPTANCE, POWER1, HARDWARE ACCEPTANCE — PENDING.
- LIVE INSTALLATION, LIVE MISSION — BLOCKED.
- Raspberry Pi modified — NO. Pixhawk modified — NO. Production code modified — NO.
- Live deployment, hardware motion, new hardware components, VESC changes, ExternalNav TX activation — NO.
- GitHub report SHA визначає коміт цього файла у гілці `feature/ugv-day37-stage-d66-independent-acceptance`. Результат remote verification повідомляється разом із SHA після push.

КІНЕЦЬ ЗВІТУ CODEX
