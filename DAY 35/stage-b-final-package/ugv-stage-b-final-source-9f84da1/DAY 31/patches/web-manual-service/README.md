# WEB MANUAL SERVICE — офлайн-патч DAY 31

Актуальний комплект збирається через [інтеграційний пакет](../../integration/README.md).
Нижче збережено опис початкового внеску Cursor. Підключений Lua-кандидат
міститься в `payload/`. Історичний `web-manual-service.patch` описує перший зріз.

**Не встановлювати.** У цьому каталозі немає інсталятора. Файли не копіювати на Pi, не записувати Lua в Pixhawk і не змінювати `UGVB_SERVICE`, доки не буде окремого допуску.

Патч не вмикає новий прапорець процесу Owner. Поточний HOLD-only запуск режим не обере.

## Склад

| Файл | Роль |
|---|---|
| `payload/production_stop/control_authority.py` | Одне джерело, перемикання, ефект втрати ELRS, статус незалежності RC від Pi |
| `payload/production_stop/web_manual_link.py` | Дозвіл планшета без вікна 15 с і без читання ELRS |
| `payload/production_stop/owner_bridge.py` | Кандидат поверх GO-banner Owner: гілка `WEB_MANUAL`; гілка діагностики з `go_release_blocker` збережена |
| `payload/pixhawk/ugv_brake.lua` | Кандидат: `UGVB_SERVICE=3`, дріт `UGVWEBMAN1`; профіль 2 без зміни вікна 15 с |
| `payload/pixhawk/web_manual_command.lua` | Команда для арбітра Codex: джерело `WEB`, тяга 0, без запису серво |
| `payload/pixhawk/test_web_manual.lua` | Офлайн-сценарій Lua для профілю 3 |
| `payload/frontend/brakes.js` | Кнопки APPLY/RELEASE для `WEB_MANUAL`; діагностичний банер GO збережено |
| `hmi_web_manual.py` | Рішення планшета: KEEP лише після явного 202, GO не відкриває ручний RELEASE |
| `web-manual-service.patch` | Перший зріз diff. Повний кандидат — каталог `payload/` плюс `hmi_web_manual.py` |

Перевірка з кореня репозиторію:

```text
python -m unittest -v "DAY 31/test_day31_offline.py" "DAY 31/test_hmi_web_manual.py"
```

Lua 5.3+ з каталогу `payload`, якщо інтерпретатор є локально:

```text
lua pixhawk/test_web_manual.lua
```

Після появи Lua тим самим інтерпретатором прогнати `DAY 30/pixhawk/test_ugv_brake.lua` проти кандидатного `ugv_brake.lua`, не підміняючи файл DAY 30.
