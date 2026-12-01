# CURSOR | DAY 31 — спільний контракт WEB / RC / AUTO

Codex веде RC/ELRS і оптичну навігацію. Перший пакет: `codex/day31-rc-externalnav` @ `1f9625434dfaaee988e982a6208693503df951a8`. Ця гілка його файли не редагує. RC-адаптер Codex підключається окремо.

Для арбітра Codex джерело планшета називається `WEB`. Внутрішній режим лишається `WEB_MANUAL`. Тяга в цій команді завжди 0. Відсутній STOP вважається STOP. Серво 5/6 пише лише `ugv_brake.lua` (функції 94/95). `web_manual_command.lua` і `rc_arbiter.lua` PWM не пишуть.

Вікно 15 с лишається в діагностичному профілі `UGVB_SERVICE=2`. Ручне переміщення його не повторює: для арбітра свіжість команди — lease 350 мс.

Патч не встановлено. Доступ до Raspberry Pi — лише після спільного узгодження черги.

## Контракт

Одне зафіксоване джерело. `DAY 31/patches/web-manual-service/payload/production_stop/control_authority.py` — єдина точка вибору. Другий перемикач не заводити.

| Ім’я | Хто реалізує | ELRS | RELEASE |
|---|---|---|---|
| `WEB_MANUAL` | Cursor | Ігнорується | Планшет, lease 350 мс, без GO і без 15 с |
| `DIAGNOSTIC_WEB` | Уже в DAY 30, не переписувати | Ігнорується | GO/СТАРТ, один дозвіл, 15 с, дріт `UGVWEBBR01` |
| `RC` | Codex | Обов’язковий, failsafe лише в цьому режимі | CH8 |
| `AUTO` | Codex, місії й оптика | Не є причиною зупинки | Не сервісний RELEASE цієї гілки |

Спільні правила, які не послаблюються:

1. APPLY і STOP вищі за RELEASE.
2. Втрата активного джерела затискає гальма. Втрата ELRS затискає їх лише в `RC`.
3. Відновлення зв’язку не змінює джерело і не відпускає гальма.
4. Перемикання лише явно, у DISARMED, з APPLY і без руху.
5. `RC_OPTIONS` лишається 34. `FS_*` ця гілка не змінює.
6. `UGVB_SERVICE=3` і дріт `UGVWEBMAN1` зайняті під WEB MANUAL. Codex їх не використовує.
7. Тяга з цього патча не вмикається.

## Файли Cursor

Лише дерево `DAY 31/patches/web-manual-service/`. Живі файли DAY 30 ця гілка не редагує.

- `payload/production_stop/web_manual_link.py`
- `payload/production_stop/control_authority.py`
- `payload/production_stop/owner_bridge.py` — гілка `WEB_MANUAL`; гейт GO для діагностики залишений
- `payload/pixhawk/ugv_brake.lua` — додано профіль 3, профіль 2 з вікном 15 с збережено
- `payload/frontend/brakes.js` — кнопки APPLY/RELEASE для `WEB_MANUAL`
- `payload/pixhawk/web_manual_command.lua` — вхід арбітра Codex, без запису серво
- `hmi_web_manual.py`

## Файли Codex, які ця гілка не чіпає

- `marker_map.json` і карти маркерів
- оптична навігація, ExternalNav, EKF, місії, `hold_runner.py` у частині `--externalnav-*`
- реалізація RC: здоров’я приймача, CH3, CH8, failsafe приймача, доказ незалежності від Pi

## Файли конфлікту при злитті на Pi

Обидва кандидати лягають на одні й ті самі шляхи. Зливати хунки, не замінювати файл цілком.

| Шлях на машині | Cursor | Codex |
|---|---|---|
| `/APM/scripts/ugv_brake.lua` | профіль 3, дріт `UGVWEBMAN1` | RC/CH8, якщо змінює той самий скрипт |
| `production_stop/owner_bridge.py` | режим `WEB_MANUAL` і гейт діагностики | не класти сюди другий вибір джерела |
| `production_stop/brake_link.py` | не змінювати | канал RC |
| `production_stop/bench_brake_link.py` | не змінювати; лишаються 15 с і 3 с | не ламати `web_direct` |
| HMI `brakes.js` | кандидат DAY 31 | не переписувати кнопки гальм під оптику |
| `telemetry_bridge.py` | режим проходить як `service_mode`; файл цієї гілки не форкнуто | поля навігації в `snapshot()`, не в гейт RELEASE |
| `hold_runner.py` | прапорець запуску WEB MANUAL навмисно не додано | RC і ExternalNav; новий прапорець лише разом |
| `brake_test_phase.py` | не змінювати | не змінювати |

`control_authority.AuthorityLatch` — спільний вхід. Codex підключає `RC` і `AUTO` викликом `engage`, не новим автоматичним failover.

## Черга до Raspberry Pi

1. Зібрати diff Lua і Owner з обох гілок і перевірити, що профіль 2, профіль 3 і RC не перетирають одне одного.
2. Один сеанс на Pi, не два паралельні встановлення.
3. Перший стан після злиття — HOLD-only, `UGVB_APPLY_ONLY=1`, без RELEASE, без ARM, без тяги.
4. Фізичний WEB MANUAL — окремим допуском після цього.

КІНЕЦЬ ЗВІТУ CURSOR
