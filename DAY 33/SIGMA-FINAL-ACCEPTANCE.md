# CURSOR | DAY 33 — SIGMA A1035 · КАРТКА МАЙБУТНЬОГО ПРИЙМАННЯ WEB HMI

**Планшет:** Sigma Tab A1035 Basic  
**Опора:** DAY 32 mock PASS (14/14) + 27 PNG  
`C:\Users\user\Documents\UGV-Day32-secure-20261202\hmi-failure\screenshots\`  
**Не** повторювати mock без зміни HMI SHA.  
**Не** виконувати реальний RELEASE у цій картці.

Цільовий HMI SHA (після інтеграції Б):  
`brakes.js` = `677542eb1c6ca4bba2e133a8aca4416f9864c1579e7242880616132cea5eeb6e`

---

## А. Read-only перевірки HMI (без команд руху / RELEASE)

| # | Перевірка | Очікування | Результат (заповнити live) |
|---|---|---|---|
| A1 | Локальний HTTPS HMI | Відкривається з планшета в LAN | |
| A2 | Довіра UGV Local CA | Без зовнішнього інтернету, сертифікат прийнятий | |
| A2b | Авторизація HMI | Локальний login/сесія без зовнішнього IdP | |
| A3 | Без зовнішнього інтернету | JS/CSS/fonts локальні; HMI штатний | |
| A4 | STOP / Inhibit читабельні | Рядки STOP latch / Inhibit видимі | |
| A5 | FC mode видимий | HOLD/MANUAL/UNKNOWN за наявним полем | |
| A6 | Heartbeat freshness | FRESH/STALE чесно | |
| A7 | RELEASE blocked + причина | Текст причини, кнопка disabled | |
| A8 | Втрата Wi-Fi | Gateway OFFLINE; без auto-RELEASE | |
| A9 | Відновлення Wi-Fi | Poll resumes; без auto-RELEASE/KEEP | |
| A10 | Sleep / resume | Grant cleared; pageshow без RELEASE | |
| A11 | Reload сторінки | Без RELEASE; новий KEEP лише після нового 202 | |
| A12 | Немає auto-RELEASE | online/pageshow/refresh без POST release | |
| A13 | Команда ≠ фізика | «APPLY/RELEASE (команда)»; фізика UNKNOWN | |
| A14 | Viewport Sigma 1280×800 | Кнопки ≥ мін. висоти, читабельність | |

**Умови старту блоку А:** комплект Б незалежно прийнятий **або** окремий допуск оператора на read-only HMI проти встановленого кандидата; USB live ABORT не скасовує лише візуальний read-only, але будь-який сумнів → STOP.

---

## Б. Фізичні тести гальм (лише після окремого допуску)

| # | Перевірка | Очікування | Примітка |
|---|---|---|---|
| B1 | Фізичний APPLY L/R | Оператор підтверджує механізми | PWM не достатній |
| B2 | STOP priority | STOP/APPLY доступні за процедурою | Без зняття latch «для зручності» |
| B3 | RELEASE | Лише явний допуск + підтверджений READY | **Не** у цій сесії без допуску |
| B4 | Після reconnect | Немає авто-RELEASE | |

До допуску Б: фізичний стан = **UNKNOWN**.

---

## Статус картки

| Поле | Значення |
|---|---|
| Mock/offline підготовка | DONE (DAY 32) |
| Live Sigma acceptance | **NOT STARTED** (чекає комплект Б + апаратний USB) |

КІНЕЦЬ
