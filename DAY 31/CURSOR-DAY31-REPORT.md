# CURSOR | DAY 31

**Дата:** 2026-12-01  
**Гілка:** `feature/ugv-day31-web-manual-service`  
**База:** DAY 30 closeout на `feature/ugv-day30-web-ready-fix`  
**Патч:** підготовлено, **не встановлено**.  
**Готовність WEB MANUAL SERVICE:** офлайн-кандидат готовий до узгодження інтеграції з арбітром Codex `1f96254`. До фізичного керування, встановлення і RELEASE не готовий.

## Розподіл

Codex веде RC/ELRS і оптичну навігацію. Ця гілка їх не реалізує. Спільний контракт і список файлів конфлікту: `SHARED-MODE-CONTRACT.md`. `UGVB_SERVICE=3` і дріт `UGVWEBMAN1` зайняті під WEB MANUAL.

## Що зроблено

Зафіксовано три окремі джерела і збережено діагностику DAY 30 як четвертий профіль. Додано планшетний кандидат APPLY/RELEASE для ручного переміщення.

| Джерело | Суть пакета |
|---|---|
| WEB MANUAL | Планшетний дозвіл гальм для ручного переміщення без тяги. Немає GO і немає вікна 15 с. Lease 350 мс, явний RELEASE, APPLY/STOP вище за RELEASE |
| RC / ELRS | CH3 тяга, CH8 гальма. Failsafe приймача лишається, коли джерело — RC. Незалежність від Pi не підтверджена |
| AUTO | Власний контракт зупинки: Owner, навігація, допуск. Код місій не змінювався |
| DIAGNOSTIC WEB | `UGVB_SERVICE=2`, дріт `UGVWEBBR01`, GO/СТАРТ, один дозвіл, 15 с. Файли DAY 30 не змінювались |

Підключений ELRS у WEB MANUAL не читається (ні CH8, ні здоров’я приймача). Втрата ELRS сама по собі не знімає веб-дозвіл. Втрата `KEEP`/Owner/heartbeat або STOP/APPLY ставить HOLD. Повторний `KEEP` після цього гальма не відпускає.

Перемикання лише явною процедурою в DISARMED, з APPLY і без руху. Відновлення зв’язку джерело не змінює і RELEASE не відновлює.

`RC_OPTIONS=34` і оптична навігація не змінювались. Прапорця запуску Owner у патчі немає, тож копія файлів сама режим не вмикає.

## Незалежність ELRS від Raspberry Pi

Статус: **UNVERIFIED**. Функція `pi_independence_status` без повного підписаного протоколу інший результат не дає. Протоколу в репозиторії немає. Перевірка (приймач на RC-вході Pixhawk, Pi поза контуром, CH3/CH8 і failsafe без Pi, без WEB/Wi-Fi) ще попереду.

## Повернення приймача на Pixhawk

Статично сумісно з WEB MANUAL, якщо `UGVB_SERVICE=3`, серво 5/6 лишаються Lua 94/95, біт 1 `RC_OPTIONS` увімкнений, дозвіл іде дротом `UGVWEBMAN1`. Фізично приймач не підключався. `FS_*` не змінювались. Для оптичних проб тяга має лишатись фізично ізольована.

## HMI

`payload/frontend/brakes.js` (`day31-hmi-a1035`):

- Режим `WEB_MANUAL` показується як ручне переміщення. Діагностичний банер GO для режиму `WEB` залишений.
- RELEASE з планшета не просить CH8 і не оголошує вікно 15 с. `KEEP` стартує лише після явного 202.
- Оновлення сторінки і відновлення зв’язку RELEASE не надсилають. Прихована вкладка гасить `KEEP`.
- Якщо у статусі є фаза діагностичного тесту, ручний RELEASE лишається заблокованим навіть на `GO_OPEN`.
- APPLY не залежить від цього блокування.

## Перевірки

Локально, без Pi і без Pixhawk:

- Python і Lua проти арбітра Codex `1f96254`: команда WEB відпускає гальма лише після APPLY з `reset`, тяга лишається 0, втрата свіжості і STOP повертають APPLY, повторний RELEASE без нового APPLY не відпускає. Тести Codex `test_rc_input.lua` і `test_rc_arbiter.lua` на цьому коміті теж проходять без змін їхніх файлів.
- Python: **21 OK** (`test_day31_offline.py`, `test_hmi_web_manual.py`, `test_web_manual_codex.py`), включно з `node --check` для `brakes.js`
- Lua 5.4.8 `pixhawk/test_web_manual.lua` — **OK** (20 с `KEEP` без стелі 15 с, втрата ELRS не APPLY, CH8 не читається, відновлений `KEEP` не відпускає, APPLY і ARM відпускання знімають)
- Той самий кандидат `ugv_brake.lua` проти `DAY 30/pixhawk/test_ugv_brake.lua` — **OK**, включно з прямим WEB і вікном 15 с

## Змінені файли цієї гілки

Живі `DAY 30/pixhawk/ugv_brake.lua`, `brake_link.py`, `bench_brake_link.py`, `owner_bridge.py` не змінювались. Кандидат:

- `DAY 31/patches/web-manual-service/payload/production_stop/web_manual_link.py`
- `DAY 31/patches/web-manual-service/payload/production_stop/control_authority.py`
- `DAY 31/patches/web-manual-service/payload/production_stop/owner_bridge.py`
- `DAY 31/patches/web-manual-service/payload/pixhawk/ugv_brake.lua`
- `DAY 31/patches/web-manual-service/payload/pixhawk/web_manual_command.lua`
- `DAY 31/patches/web-manual-service/payload/pixhawk/test_web_manual.lua`
- `DAY 31/patches/web-manual-service/payload/frontend/brakes.js`
- `DAY 31/patches/web-manual-service/hmi_web_manual.py`
- `DAY 31/test_day31_offline.py`
- `DAY 31/test_hmi_web_manual.py`
- `DAY 31/test_web_manual_codex.py`
- `DAY 31/test_web_manual_record.py`
- `DAY 31/web_manual_record.py`
- `DAY 31/WEB-MANUAL-ACCEPTANCE.md`
- `DAY 31/INTEGRATED-INSTALL-ROLLBACK.md`
- `DAY 31/patches/web-manual-service/payload/frontend/tablet-a1035.html`
- `DAY 31/SHARED-MODE-CONTRACT.md`
- `DAY 31/ARCHITECTURE.md`
- `DAY 31/CURSOR-DAY31-REPORT.md`
- `DAY 31/README.md`

## Етап 2

Спільні інтеграційні файли не редагувались. Codex збирає `f4f6960` зі своїм `5d7839e`. Цільове рев’ю сумісності — після появи цього пакета.

Планшет Sigma Tab A1035 перевірено у браузері на вікнах Basic 1280×800, портрет 800×1280 і Max/Ultra 1920×1200. Фізичний планшет не використовувався. Кнопки на всю ширину: на 1280×800 це 1240×72 пікселі. «ЗАТИСНУТИ · APPLY» бордова, «ВІДПУСТИТИ · RELEASE» темно-синя. Окремими рядками видно режим, зв’язок, команду гальм і причину блокування. Відкритий діагностичний цикл лишає RELEASE неактивним, APPLY — доступним.

У тому ж браузері: один натиск RELEASE дав один запит RELEASE; закриття сторінки, блокування екрана і втрата мережі зупинили KEEP; після `online` і повторного показу сторінки нового RELEASE не було. Перезавантаження і порожнє сховище сеансу повернули команду «ЗАТИСНУТО». Натиск APPLY надіслав лише `/api/pixhawk/brakes/apply`.

Приймальний сценарій: `WEB-MANUAL-ACCEPTANCE.md`. Запис довшого за 15 с RELEASE і зразка після APPLY: `web_manual_record.py`. Встановлення, перевірка і відкат: `INTEGRATED-INSTALL-ROLLBACK.md`. Усі три лише підготовлені. На Pi нічого не копіювалось.

Офлайн-набір після етапу 2: **25 OK** (`test_day31_offline.py`, `test_hmi_web_manual.py`, `test_web_manual_codex.py`, `test_web_manual_record.py`).

## Не робилось

Встановлення на Pi, запис Lua, зміна `UGVB_SERVICE`, RELEASE, ARM, підключення тяги, фізичне повернення ELRS, зміна оптичної навігації, реалізація RC/ELRS. Доступ до Pi — після спільного злиття, один сеанс, спершу HOLD-only. Відкриті пункти передачі DAY 30 (авто-APPLY на межі 15 с як фізична проба, втрата WEB, праве гальмо, `backend.sock`, допуск тяги) цим пакетом не закриті.

КІНЕЦЬ ЗВІТУ CURSOR
