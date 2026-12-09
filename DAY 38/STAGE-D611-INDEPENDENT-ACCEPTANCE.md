# ЗВІТ CODEX | DAY 38 — D6.11 INDEPENDENT ACCEPTANCE

Дата — 09.12.2026

**INDEPENDENT ACCEPTANCE — FAIL.** D6.10 усуває браузерні блокери D6.9 у нормальній послідовності та проходить цільові EIO, SIGKILL, rollback і lock сценарії. Приймання блокують відсутній production engine у доступному комплекті, відсутнє підключення mission desk у стандартному запуску, неповний DISARM flow і відсутність документованого завершення двох fail-closed recovery сценаріїв.

## Середовище і пакет

- Локальний Windows Mykyta, Ubuntu-24.04 WSL2 x86-64, ядро `6.18.58.1-microsoft-standard-WSL2`. Окремий worktree `C:\Users\user\UGV-Day30\independent-d611`, перевірено HEAD і локальний ref D6.10. Окремий корінь через `pivot_root`, root та systemd PID 1, ізольовані installation paths, loopback-only, без host mounts, USB, serial, камери та Pixhawk.
- Candidate SHA — `579595160013dd949bf25b52571f5873ee9bacd6`. Архів Git-об’єкта — 147982 bytes, SHA-256 `8f682d08237654423fed5e46efa5b15c723aabc0ec28ff416026efa6672ee446`, 43 файли, 42/42 SHA256SUMS, LF. Прочитано звіти D6.9 і D6.10, результати отримано повторним виконанням.
- Stage B `98d8643150f17bb1a747a0b94ae258f7cfe5bab9` відтворено з прийнятого ZIP і приватного baseline, 35/35 staged hashes. Stage B `static/app.js` взято з локального Git snapshot після збігу зі значенням pinned SHA. Повний тестовий baseline — 40 контрольованих станів (29 TARGETS і 11 dependencies).

## TEST 1 — HMI

**PASS для нормального браузерного сценарію, FAIL при обриві DISARM-з’єднання.** Встановлений Flask app відрендерив сторінки зі штатним CSP. Chrome на локальному loopback відтворив фактичні HTML і CSP, використав установлені `app.js`, `brakes.js`, `disarm.js`, `mission_hmi.js`, допоміжні assets зі snapshot та синтетичний HTTP API. Реальні Flask handlers перевірено окремо через test client у WSL із mock gateway. Для цих компонентних перевірок harness надавав інтерфейс відсутнього engine, in-memory auth і тестові джерела. Перевірка реального startup виконана окремо без engine shim.

- Chrome показав `SYNTHETIC / HOLD / 12.50 V` → `STALE / Застаріло` → `SYNTHETIC / HOLD / 12.50 V`. Видимих X/Y/YAW або синтетичного yaw не було на `/`, `/audit`, `/statistics`, `/account`, `/login`. `/access` повернув 403 оператору. Потрібні static assets завантажилися. Нормальна послідовність дала нуль JavaScript exceptions і CSP violations.
- STOP, APPLY, RELEASE і DISARM надіслали POST з CSRF у синтетичний API. За inhibit кнопка RELEASE заблокувалась, повторного POST не було. Реальний brake handler повернув 202 на APPLY і RELEASE від mock gateway та 409 `BRAKE_RELEASE_INHIBITED` без dispatch після inhibit.
- В окремому браузерному тесті обрив DISARM HTTP-з’єднання спричинив необроблений `TypeError: Failed to fetch`.

## TEST 2 — DISARM protocol

**FAIL. Stage A equivalence — UNCONFIRMED.** Точного локального артефакту Stage A на 6055 bytes із SHA-256 `1480f63393e9a5c26d7a3a11e9e2a2f5348387ca760d04bf057105c7b4ce531c` не знайдено. Новий файл має 723 bytes і SHA-256 `795b2bfac911318be6b4409ad4ec3de6a487f893d8d8604852e6fd56188be7dc`. До Pi не підключався.

- Сумісність POST підтверджено. Клієнт надсилає лише `{request_id}` із UUID та CSRF. Установлений handler повернув 401 анонімному запиту, 403 без дозволу і 403 з помилковим CSRF. Некоректний UUID і додаткове поле `force` дали 400. Для коректного POST mock gateway повернув валідну відповідь `QUEUED/UNKNOWN`, а штатний GET status прийняв той самий UUID і реально викликав mock operation `STATUS`.
- Браузерний клієнт не читає `delivery_state`, `observation_state` або `observation_pending`. Для HTTP 200 з `QUEUED/UNKNOWN` він показує «DISARM надіслано.», не відкриває `#disarm-recheck` і не виконує GET status. За обриву зв’язку немає обробки rejected promise. Фізичний результат залишався UNKNOWN.

## TEST 3 — Installed runtime completeness

**FAIL.** Старт установленого `app.py` під UID 65534 зі штатними допоміжними модулями зі snapshot зупинився у `create_app()` на `ModuleNotFoundError: No module named 'disarm_control.engine'`. `engine.py` відсутній у sealed ZIP, прийнятому Stage B source archive, перевіреному локальному baseline та Git tree кандидата. Походження production engine не підтверджено. Frontend app потребує `UUID` і `finite`, pinned IPC — `Rejected` і `finite`, а Owner runner — `DisarmEngine` і `disarm_sender`. Пакет також покладається на раніше встановлені HMI helper modules, шаблони, assets і Flask stack. Для компонентних перевірок ці допоміжні файли бралися зі snapshot. Повний production dependency closure залишається непідтвердженим.

**Mission status.** Після ізоляції відсутньої залежності стандартний виклик `create_app()` без `mission_desk` лишив `/api/mission/status` незареєстрованим, HTTP 404. Явне передавання desk із реальним установленим `OwnerRuntime` і його `MissionBackend` дало HTTP 200 та той самий runtime у Flask extensions. Owner hook створює runtime в Owner, але протестований стандартний HMI entry point його не підключає. Повний міжпроцесний production шлях не підтверджено.

**Installation / rollback — PASS.** Фактичне встановлення sealed ZIP, 29/29 digest та mode/UID/GID, 11/11 dependencies. Після штатного і повторного rollback п’ять замінених пінів відновлено, 24 додані файли прибрано, 40/40 контрольованих станів і повний inventory збіглися з Stage B.

## TEST 4 — Transaction recovery

| Сценарій | Результат |
| --- | --- |
| EIO на третьому rename | PASS. Installer повернув EIO, усі 40 станів і повний production inventory збіглися з Stage B. |
| SIGKILL на третьому rename, D6.6 | PASS. Дві завершені заміни перед SIGKILL. Штатний rollback відновив точний inventory, temporary artifacts у production roots відсутні. |
| `after_open_before_token` | Fail-closed. Реальний SIGKILL, rollback exit 1, 40/40 станів і повний production inventory незмінні. Тимчасовий файл без токена збережено лише у root-only workspace. |
| `mkdir_before_token` | Fail-closed. Реальний SIGKILL, rollback exit 1, 40/40 пінів незмінні. Повний production inventory відрізняється одним новим порожнім каталогом `frontend/DAY 34` без токена. Каталог збережено. |
| Перерваний rollback | PASS. SIGKILL на `rollback_mid`, повторний штатний rollback повернув точний inventory. |
| Сторонній файл і forged journal | PASS preservation. Старий forged production journal і відповідний файл збережені. Workspace-файл із підробленим записом `created` та фактичним inode, але без токена, теж збережений; rollback відмовився від очищення. |
| Concurrent installer lock | PASS. Два реальні installer-процеси перекрилися, перший утримував lock. Другий отримав `Another installer holds the transaction lock`, production inventory залишився незмінним до продовження першого. Перший завершився, rollback відновив Stage B. |

Inhibit зберігався в усіх перевірках recovery. `ROLLBACK.md` описує безпечну відмову й збереження непідтверджених артефактів. Для обох ранніх вікон документованого безпечного шляху від стану відмови до завершеного recovery немає. Автоматичне видалення непідтвердженого об’єкта не є критерієм виправлення. Фізичну втрату живлення не перевіряли.

## TEST 5 — Critical gates

**PASS.** Wrong baseline, damaged bundle, missing inhibit, active inert systemd unit і UID 65534 відхилені до змін у цільовому дереві. Шість цільових тестів установлених модулів підтвердили mock-only outputs, `real_output_enabled=false`, reverse blocked, no auto-start, no auto-resume і програмний VESC ±2%.

## Мінімальні завдання для Cursor

1. **Production dependencies.** `bundle/candidate/frontend/auth/web_hmi/app.py:66`, `create_app()`, і `bundle/candidate/owner/owner/stop_latch_test/hold_runner.py:311`. Встановити sealed bundle з перевіреної Stage B бази й запустити frontend app під непривілейованим UID без заглушки engine. Фактично імпорт падає. Визначити авторитетне походження, pin і deployment contract для engine та довести startup зі справжньою production logic, з mock hardware interfaces.
2. **Mission status.** `bundle/candidate/frontend/auth/web_hmi/app.py:575–585,599`, `create_app()` і CLI startup. Без desk маршрут 404, із явно під’єднаним встановленим runtime — 200. Зафіксувати й перевірити штатне підключення існуючого Owner/MissionBackend до HMI.
3. **DISARM UX і protocol.** `bundle/candidate/frontend/auth/web_hmi/static/disarm.js:8–18`. Повернути POST 200 з `QUEUED/UNKNOWN, observation_pending:true` і окремо розірвати mock-з’єднання. Фактично немає status recheck із тим самим UUID, UI не показує різницю між delivery та observation, а обрив дає unhandled rejection. Зберегти формат POST і CSRF, відобразити невизначеність та забезпечити read-only status recheck без автоматичного повторного DISARM.
4. **Операторське recovery.** `bundle/bundle.py:424,448` і `bundle/ROLLBACK.md`, Recovery matrix. Відтворити обидва документовані SIGKILL probes. Описати окремий шлях перевірки походження й безпечного відновлення після fail-closed відмови, із повторною перевіркою повного inventory. Зберігати непідтверджені об’єкти.

## Артефакти та статус

Приватні журнали — `C:\Users\user\Documents\UGV-Day38-secure-20261209\independent-acceptance\`. Основні докази — `execution-02.log`, `scenarios.log`, `browser.log`, `disarm-network.log`, `sigkill.trace`, `eio.trace`. Гілка звіту — `feature/ugv-day38-stage-d611-independent-acceptance`. SHA і remote verification повідомляються після push.

- Accepted candidate SHA — відсутній.
- Raspberry Pi modified — NO. Pixhawk modified — NO. Production code modified — NO.
- LIVE INSTALLATION — BLOCKED. LIVE MISSION — BLOCKED.
- Physical brakes — UNKNOWN. Production velocity — UNCONFIRMED.

КІНЕЦЬ ЗВІТУ CODEX
