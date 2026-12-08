# ЗВІТ CODEX | DAY 37 — D6.9 INDEPENDENT RE-ACCEPTANCE

Дата — 08.12.2026

**INDEPENDENT SOFTWARE RE-ACCEPTANCE — FAIL.** Кандидат не прийнятий. Видимий Yaw усунено, а точний сценарій SIGKILL з D6.6 проходить. Повторне приймання виявило регресію браузерної телеметрії та порушення гарантій відновлення й очищення.

## Середовище та пакет

- Windows Mykyta, Ubuntu-24.04 WSL2 x86-64. Новий worktree `C:\Users\user\UGV-Day30\independent-d69`; гілка `feature/ugv-day37-stage-d69-independent-reacceptance`.
- Стенд щоразу отримував окремий root з `pivot_root`, окремі mount, PID, network, UTS, IPC та cgroup namespaces, root і systemd як PID 1. Лише loopback і локальні маршрути. Окремі абсолютні installation paths і `/run`; без Windows mounts, USB, serial, Pixhawk, камери чи маршруту до ровера. Браузер працював у Windows з окремим профілем та локальним HTTP replay на 127.0.0.1.
- Candidate SHA — `886910f4fbf532d1d872f678575effe25be4257b`. D6.8 package — 122522 байти, SHA-256 `6c1ea25c3f83ef23863aaa8af8f27aca02a6434c20f167ea7e2d058af477dc0a`. 37 файлів, 36/36 SHA256SUMS, LF, 26 TARGETS і 12 dependencies. D6.4 archive — 120569 байтів, SHA-256 `3c9660e53ea950ef63bdd2987f5b8bdb64f6f2f7122c09d42645340a9f1cbffc`.
- D6.4 → D6.8 — у sealed ZIP змінилися тільки `bundle.py`, операторський `index.html`, два manifests, SHA256SUMS та документація install/rollback. Решта payload, rollback originals і recovery files збігаються побайтово. Motion logic, optical navigation, Owner lifecycle, mission state machine, auth/CSRF, STOP/inhibit і VESC ±2% збережені. Runtime imports підтвердили програмний ліміт і блокування реверсу.
- Exact Stage B відтворено штатною командою `stage` з Git-архіву `98d8643150f17bb1a747a0b94ae258f7cfe5bab9` і приватних Windows pins. 35/35 staged hashes та 38/38 початкових контрольованих станів. Попередні журнали D6.6 збережені.

## Результати

| Сценарій | Фактичний результат |
| --- | --- |
| A — Operator HMI | **FAIL.** Chrome відобразив HTML, згенерований установленим Flask app, зі справжнім CSP. Сторінки `/`, `/audit`, `/statistics`, `/account` і `/login` без видимих X/Y/YAW та синтетичного yaw. `/access` повернув 403 для тестового оператора. На `/` CSP заблокував inline guard, у JS виникли винятки, телеметрія перейшла в STALE. STOP надіслав запит із CSRF до локального синтетичного API. Brake controls не ініціалізувалися; POST-запитів apply/release не було. |
| B — Installation/rollback | **PASS.** 26/26 installed TARGETS за digest і mode/UID/GID. Штатний і повторний rollback відновили 3 Stage B pins, прибрали 23 додавання та зберегли 12 dependencies. 38/38 контрольованих станів і повний inventory обох roots, включно з каталогами й прихованими файлами, збіглися з початковими. Шість цільових тестів пройшли з установлених модулів. |
| C — SIGKILL | **FAIL для раннього вікна.** Оригінальний SIGKILL на третьому `rename` перервав процес після двох замін. Journal містив шлях залишку, rollback повернув чистий inventory. SIGKILL одразу після `mkstemp` залишив один незареєстрований файл і три нові каталоги. Штатний rollback повернув код 1. Inhibit зберігся, installer самостійно не перезапускався. |
| D — Cleanup safety / EIO | **FAIL.** Незаписаний схожий файл, symlink на файл, symlink journal, symlink parent, traversal, абсолютний шлях, каталог поза allowlist, неправильний header і журнал без завершального LF відхиляються зі збереженням стороннього файла. Правдоподібний запис у журналі спричиняє видалення стороннього файла. EIO на третьому `rename` відновив 38/38 станів і прибрав temporary file, але залишив дев’ять нових порожніх каталогів. Inhibit збережено. |
| E — Installer gates | **PASS.** Wrong baseline, damaged payload, missing inhibit, active inert unit і UID 65534 відхилені до заміни; контрольовані стани не змінилися. Mock-only outputs, `real_output_enabled=false`, reverse blocked, no auto-start і no auto-resume підтверджені цільовими тестами. |

Внутрішні ATTITUDE, yaw_deg і pose збережені у побайтово тотожних модулях; браузер отримав синтетичні yaw_deg та pose через локальний API. Тести встановленого app підтвердили 401 для анонімного доступу, 403 для оператора без права мутації та відмову за відсутності CSRF, стороннього Origin чи cross-site. Browser replay використав snapshot для непінованих JS/шаблонів, установлені `brakes.js` і `mission_hmi.js` та синтетичний HTTP API. `disarm.js` відсутній у доступному snapshot і private baseline, тому DISARM не перевірявся. Production service stack і обладнання не запускались.

Interruption windows з фактичним SIGKILL — після створення temporary file до journal write (FAIL), після write до fsync (PASS для завершення процесу), після fsync до запису payload (PASS), третій rename (PASS), після rename до fsync каталогу (PASS), після виконання rollback до reclaim (PASS) та перед видаленням journal під час rollback (PASS). SIGKILL підтверджено кодом завершення або трасою; journal та фактичні змінені шляхи зафіксовано. Неперевірені вікна включають частковий запис усередині syscall, втрату живлення, одночасні процеси, усі проміжні точки fsync і повторні переривання посеред recovery. Пошкоджений запис із відсутнім LF перевірено окремо.

## Дефекти для наступного targeted fix

1. **Блокуючий — CSP відхиляє guard і ламає telemetry polling.** `bundle/candidate/frontend/auth/web_hmi/templates/index.html:2` та `bundle/candidate/frontend/auth/web_hmi/app.py:192`, функція `headers()`. Відкрити `/` у Chrome зі справжнім CSP та подати свіжу синтетичну телеметрію. Очікувано fresh telemetry та безпечний запис у відсутні x/y/yaw. Фактично CSP блокує inline script, guard не активується, `pollTelemetry()` викликає `unavailableTelemetry()`, а доступ до відсутнього `yaw` спричиняє TypeError у snapshot `static/app.js:77`; індикатори стають STALE.
2. **Блокуючий — brake controls не ініціалізуються в тестовому комплекті.** У pinned Stage B dependency `frontend/auth/web_hmi/static/brakes.js:69` функція `line()` викликає `panel.insertBefore(node, apply)`, коли `apply` вкладений у `.brake-actions` і не є безпосередньою дитиною panel. На `/` із `pixhawk.brakes` Chrome повідомляє NotFoundError до реєстрації handlers. Очікувано кнопки надсилають запити до локального тестового API. Фактично жоден brake POST не надійшов. Файл і відповідна brake-розмітка однакові в D6.4 і D6.8, тому це дефект перевіреного комплекту, успадкований від попередньої версії.
3. **Блокуючий — незареєстрований temporary file після SIGKILL.** `bundle/bundle.py:303–307`, `replace()`. Перервати процес після повернення `mkstemp`, до `remember()`, і виконати штатний rollback. Очікувано повний Stage B inventory. Фактично файл лишається, journal відсутній, rollback завершується з `Unconfirmed temporary artifact`. Відмова видалити файл без підтвердження правильна, але recovery не має даних для завершення.
4. **Блокуючий — запис шляху сам по собі авторизує видалення чужого файла.** `bundle/bundle.py:227–246`, `_unlink_recorded()`. Створити сторонній regular file з іменем `.day37-d68-foreign1` у `auth/web_hmi` та тестовий журнал із валідним header і цим відносним шляхом, без запуску `replace()` для цього файла. Запустити rollback. Очікувано файл збережено через відсутність доказу належності транзакції. Фактично rollback вийшов із кодом 0 і видалив файл.
5. **Регресія точного inventory після EIO.** `bundle/bundle.py:302–324`, `replace()`. На чистій Stage B базі ін’єктувати EIO на третьому `rename`. Очікувано чистий inventory. Фактично `finally` прибирає temporary file, обробник відновлює 38 pinned станів, а створений ланцюг із дев’яти каталогів до `production_stop` залишається.

## Артефакти та межі

Приватні журнали — `C:\Users\user\Documents\UGV-Day37-secure-20261208\independent-reacceptance\`. Основні докази — `execution-03.log`, `execution-04.log`, `scenarios.log`, `browser.log`, `sigkill.trace` та `eio.trace`. Report SHA визначає Git-коміт цього файла. Remote verification повідомляється окремо після push. Приватні журнали й baseline залишаються локально.

- Accepted candidate SHA — відсутній.
- Physical brakes — UNKNOWN. Production velocity — UNCONFIRMED.
- POWER1 і ARM64 ACCEPTANCE — PENDING.
- LIVE INSTALLATION і LIVE MISSION — BLOCKED.
- Raspberry Pi modified, Pixhawk modified, Production code modified, Hardware motion, ExternalNav TX activation — NO.

КІНЕЦЬ ЗВІТУ CODEX
