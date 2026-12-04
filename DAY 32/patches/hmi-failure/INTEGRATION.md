# CURSOR | DAY 32 — інтеграція HMI failure patch (Codex)

**Install на Pi зараз:** ні.  
**Конфлікт з BootGuard:** ні (інші файли).  
**Нові API-поля:** не вимагаються; опційні ключі читаються лише якщо Owner/bridge уже віддає.

## Цільові файли

| Файл на Pi / Stage B | Дія |
|---|---|
| `.../frontend/brakes.js` | Замінити на `payload/frontend/brakes.js` |
| `hmi_web_manual.py` (контракт/тести) | Синхронізувати з `payload/hmi_web_manual.py` |
| `telemetry_bridge.py` | Без обов’язкових змін. Якщо вже є `owner_available` / `pixhawk_available` / `stop_latch` / `flight_mode` / `armed` — HMI їх покаже |

## Поведінка після інтеграції

1. При втраті gateway/Owner — `dropGrant`, без auto-RELEASE.  
2. Зміна `control_session` / `heartbeat_safety_serial` / `ready_epoch` — скидання grant.  
3. Застарілі poll/command відповіді ігноруються (`pollSeq` / sequence+epoch).  
4. Команда гальм підписана як команда; фізичний стан = UNKNOWN без `physical_brake_feedback`.  
5. Немає CDN, offline queue, localStorage команд.

## Перевірка

```text
python -m unittest "DAY 31\test_hmi_web_manual.py" "DAY 32\patches\hmi-failure\test_hmi_failure_scenarios.py"
node --check "DAY 32\patches\hmi-failure\payload\frontend\brakes.js"
```

Звірити `SHA256SUMS` перед копіюванням на Stage B.

## Не робити

- Не знімати STOP latch з HMI.  
- Не додавати поля без достовірного джерела.  
- Не змінювати FC BootGuard цим пакетом.
