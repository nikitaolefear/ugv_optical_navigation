# DAY 44 — SERVICE MODE Lua verify (offline)

**Гілка:** `feature/ugv-day44-service-mode-lua-verify`
**База DAY43:** `76a12eb64145a4a88e864a11823c060c2fdc10e5`
**Режим:** лише offline. Live / install / ARM / Motor Test на обладнанні — не виконувалось.
**Межі:** лише Lua + тести service/permit логіки. Owner installer / rollback / hold_runner / live_server — не змінювались.

## Результат перевірки

| Перевірка | Висновок |
|-----------|----------|
| `arming:disarm()` під timed permit | **OK** — у гілках `mt_ms` / `mt_permit_active` немає `disarm` / `hold_throttle` / `request_cutoff` |
| WEB MANUAL vs Motor Test | **конфлікту немає** — MT лише при `not apply` (RELEASE); гальма WEB MANUAL незалежні |
| Нульова тяга (`hold_throttle`) | **конфлікту немає** — поза permit fail-closed zeros throttle; під permit навмисно skip для DO_MOTOR_TEST |
| Пріоритет STOP | **OK** — `stop_seen` перед MT: `clear_mt_permit` + cutoff + `hold_throttle` |
| Кінець permit / no auto-resume | **OK** — timeout/STOP очищають вікно; повторний MT лише явним `request_motor_test` |
| Виправлення в цій гілці | **не потрібні** — підготовлений fix у `ugv_brake_service3.lua` коректний |

## Offline тести

```
python -m unittest "DAY 43.test_service_mode" -v
```

16 OK (13 DAY43 + 3 DAY44 structural/behavioral).

## Файли

- `DAY 43/lua_consumer/ugv_brake_service3.lua` — без змін (verify-only)
- `DAY 43/test_service_mode.py` — додано цільові asserts DAY44
- цей звіт

## Підтвердження обмежень

- Live-операції не виконувались
- VESC config / обхід захистів / merge у main — ні
- Installer / rollback / Owner launch компоненти CODEX LOCAL — не чіпались