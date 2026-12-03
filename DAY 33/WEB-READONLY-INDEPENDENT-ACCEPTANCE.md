# CURSOR | DAY 33 — WEB READ-ONLY INDEPENDENT ACCEPTANCE

**Дата:** 2026-12-03  
**Гілка:** `feature/ugv-day33-network-acceptance`  
**Опора карток:** `DAY 33/SIGMA-FINAL-ACCEPTANCE.md` (нова HMI / нова auth **не** створювались)  
**Заморожений комплект:** без змін; Stage B pin `58236aa` не перевстановлювався  
**Live POST RELEASE / ARM / місії / тяга:** **не виконувались**  
**STOP latch / Inhibit / ExternalNav TX:** не знімались / не активувались

---

## 1. Умови старту live read-only

| Умова | Статус |
|---|---|
| HTTPS reachable | **FAIL** (див. `NETWORK-INDEPENDENT-ACCEPTANCE.md`) |
| WEB application reachable | **FAIL** |
| TLS trust (Windows / Sigma) | Windows CA **not present**; Sigma — за інструкцією після restore |
| Stage B software pin | READY @ `58236aa` (окремо; live install BLOCKED) |

**Live Sigma card:** **NOT STARTED / BLOCKED** до відновлення HTTPS з коректним SAN `.60` і довірою CA.

---

## 2. Практична картка після HTTPS recovery

Використовувати **готову** `DAY 33/SIGMA-FINAL-ACCEPTANCE.md` блок **А** + доповнення нижче.  
Лише read-only / UI observation. **Не** POST RELEASE, ARM, місії, тягу.

| # | Перевірка | Очікування | Live |
|---|---|---|---|
| R1 | Login | Локальна HMI-сесія (без зовнішнього IdP) | — |
| R2 | Авторизація | Доступ до статусів після login; без підвищення прав | — |
| R3 | Свіжість даних | Heartbeat / telemetry FRESH або чесний STALE | — |
| R4 | Owner status | CONNECTED / offline відображається чесно | — |
| R5 | Pixhawk connectivity | CONNECTED / DISCONNECTED / UNKNOWN за фактом | — |
| R6 | STOP latch | ACTIVE/CLEAR читабельно | — |
| R7 | Inhibit | ACTIVE/CLEAR читабельно | — |
| R8 | FC mode | HOLD/MANUAL/UNKNOWN за полем | — |
| R9 | ARM/DISARM | Лише відображення стану; **без** POST arm/disarm | — |
| R10 | RELEASE blocked + причина | Текст `release_blocker` видимий | — |
| R11 | Фізичні гальма | **UNKNOWN** без зворотного зв’язку (команда ≠ фізика) | — |
| R12 | Disabled buttons | UI disabled **недостатньо** — потрібен server reject (R13) | — |

Критерії A8–A14 з `SIGMA-FINAL-ACCEPTANCE.md` лишаються чинними після restore (Wi-Fi loss, pageshow, reload, viewport).

---

## 3. Проєкт серверного блокування (frozen package)

Disabled UI **не** вважається гарантією. Перевірено код замороженого шляху WEB MANUAL (без live POST):

| Шар | Файл | Поведінка |
|---|---|---|
| Owner bridge | `DAY 31/patches/web-manual-service/payload/production_stop/owner_bridge.py` | `BRAKE_RELEASE`: якщо `web_release_blocker` / GO / manual gate — `reply(state='BLOCKED', reason=…)` **до** `accept_web_release` |
| Brake link | `…/web_manual_link.py` | `accept_web_release` повертає `False`, коли `web_release_blocker(now)` істинний |
| Control authority | `…/control_authority.py` | `accepts_release` лише за `release_permitted` + matching source; втрата джерела не релізить |
| HMI tablet logic | `DAY 32/patches/hmi-failure/payload/hmi_web_manual.py` | «The server remains the authority»; `release_blocked_detail` показує код з сервера |
| Frontend | `brakes.js` | коментує, що APPLY/RELEASE gates на сервері authoritative; UI лише відображає blocker |

**Висновок проєкту:** серверне блокування **закладене** в замороженому комплекті (Owner повертає `BLOCKED` + reason).

**Live доказ HTTP reject без шкідливих POST:** **не виконано** — WEB не досяжний. Після HTTPS restore оператор/Codex фіксує read-only відповідь статусу (`release_blocker` ≠ null) **без** виклику RELEASE/ARM; за потреби — окремий допуск на *synthetic* negative probe, не на рух.

---

## 4. Вердикт

| Рівень | Статус |
|---|---|
| Картка / інструкція | **READY** (`SIGMA-FINAL-ACCEPTANCE.md` + таблиця R1–R12) |
| Доказ server-side у коді пакета | **PASS** (проєкт) |
| Live read-only HMI acceptance | **BLOCKED** |

**Причина BLOCKED:** HTTPS/WEB unreachable + неможливість live підтвердити ланцюг login→status→blocker на Sigma/Windows без insecure TLS.

Після nginx+TLS recovery і імпорту довіри CA на Sigma — повторити лише блок А / R1–R12; **не** блок Б (фізика) без окремого допуску.

КІНЕЦЬ WEB-READONLY-INDEPENDENT-ACCEPTANCE
