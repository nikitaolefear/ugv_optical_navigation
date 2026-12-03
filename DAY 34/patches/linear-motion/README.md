# DAY 34 · Bidirectional linear motion (DEMO / mock)

## Що це

Автономний прямолінійний контролер **FORWARD + REVERSE** уздовж координати `s` без розвороту (YAW не змінюється на 180°). Ліміт тяги **±2%** (`VESC_DUTY_LIMIT`). Реальних команд Pixhawk/VESC/ExternalNav TX немає.

## Файли

| Файл | Роль |
|---|---|
| `linear_controller.py` | Чиста логіка: напрямок, дистанція, гальмування, waypoints, цикл |
| `linear_simulator.py` | Mock plant + DEMO API (сумісний із HMI `/api/status` `/api/command`) |
| `demo_app.py` | Локальний Flask DEMO на `127.0.0.1:8765` |
| `frontend/` | HMI panel + `linear.js` |
| `test_linear_controller.py` | 12 цільових офлайн-тестів |

## Запуск тестів

```bat
cd "DAY 34\patches\linear-motion"
python -m unittest test_linear_controller.py -v
```

## Локальний DEMO UI

```bat
cd "DAY 34\patches\linear-motion"
python demo_app.py
```

Відкрити `http://127.0.0.1:8765/` — ввести `0, 8, 3, 10, 0` або цикл `0, 10`.

## Інтеграція з наявним HMI

У `deploy_snapshot_20261116/hmi/web_hmi`:

- `app.py` — `UGV_LINEAR_DEMO=1` підключає `LinearSimulator`; розширено `DEMO_ACTIONS`.
- `templates/index.html` — панель лінійного маршруту.
- `static/linear.js` — START/STOP/маршрут/метрики.

Оптична навігація / Stage B пакет **не** змінювались. Для живого pose пізніше підставити `PoseSample` з EKF/ArUco в `controller.tick`.
