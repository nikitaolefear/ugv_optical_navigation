# WEB BENCH_READY — причина й виправлення (30.11.2026)

Гілка: `feature/ugv-day30-web-ready-fix`. База: `f635116`. Оптична гілка `feature/ugv-day30-cursor-motion` @ `012a89e` не змінювалась.

## Факт зі скасування о 13:58 (Київ) / 11:58 UTC
- Ізольований Owner `VESC_ISOLATED_WEB_ONLY` (pid 114610) стартував 11:57:38 UTC і зупинений 11:58:00 (~22 с).
- Запис: залишився `BENCH_WAIT_APPLY`, `brake_fault=null`, PWM 999/999, RELEASE не було.
- HOLD-only / APPLY-only відновлено (pid 116370 з 11:58:05).

## Встановлений код (read-only)
| Компонент | Стан |
|---|---|
| `web_direct` / `UGVWEBBR01` | є в payload |
| `7b42f64` (heartbeat wait у WAIT_APPLY) | є |
| `00f8d54` / `f7aa0f6` (`service_rc`, RC interval 10 Гц) | **немає** на живому payload; `hold_runner` досі `lambda: diagnostics.rc` |
| Діагностика причини WAIT_APPLY | **немає**: `reason` з `_service_request` у WAIT_APPLY відкидається |

## Коренева причина
Перехід `BENCH_WAIT_APPLY → BENCH_READY` у `BenchBrakeLink._state` відбувається лише коли `_service_request` повертає `HOLD`. Будь-який блокер (`BENCH_GPIO_UNAVAILABLE`, `BRAKE_UGVB_SERVICE_UNREAD` / mismatch, `BRAKE_RC_LINK_UNAVAILABLE`, `BRAKE_THROTTLE_NOT_NEUTRAL`, …) **мовчки** лишає фазу WAIT_APPLY без `fault_reason`. За ~22 с до старту вікна оператор бачив лише `BENCH_WAIT_APPLY`.

Найімовірніші конкретні умови в тому вікні (разом або по черзі):
1. **`UGVB_SERVICE` ще не прочитаний Owner** (черга CH8_READBACK ~1 Гц; SERVICE був у кінці) → профіль «не підтверджено».
2. **RC не гарантовано ~10 Гц** без `f7aa0f6`; свіжість RC <0,5 с для `_operator_request` часто зривається.
3. Коротке вікно після старту Owner (heartbeat / GPIO front RELEASED).

Це не послаблює захистів: RELEASE не видавався, бо READY не настало.

## Рішення (`web-ready-fix.patch`)
1. **`wait_reason` / `web_brake.ready_blocker`** — точна назва невиконаної умови під час WAIT_APPLY (і в `production-stop`).
2. Окремі коди `BRAKE_UGVB_SERVICE_UNREAD` / `BRAKE_UGVB_SERVICE_MISMATCH`.
3. Інтеграція **`f7aa0f6`**: `brake_rc_readback` + `diagnostics.service_rc` + `BRAKE_RC_INTERVAL_*` blocker для ізольованих циклів.
4. **Пріоритет** читання `UGVB_SERVICE` / CH endpoints на початку черги параметрів.

Захисти не послаблено: ті самі гейти; змінено лише видимість і порядок/RC-interval для ізольованого профілю.

## Тести
`python -m unittest test_web_ready_blocker` → **6 OK** (офлайн).

## Встановлення (окремий допуск)
```bash
sudo bash 'DAY 30/install-web-ready-fix.sh'
# відкат:
sudo bash 'DAY 30/install-web-ready-fix.sh' --rollback
```
Скрипт вимагає активного HOLD-only без `--isolated-brake-cycle`, зупиняє/стартує лише `ugv-hmi`, не чіпає Lua і не робить RELEASE.

## Перед наступним WEB-вікном
1. Встановити патч (або підтвердити SHA файлів).
2. `prepare` як у Codex-скрипті (`UGVB_SERVICE=2`, `APPLY_ONLY=0`).
3. Старт `VESC_ISOLATED_WEB_ONLY`.
4. Поки `permit=BENCH_WAIT_APPLY` — дивитись `web_brake.ready_blocker` і `owner-diagnostics.brake_rc_interval`.
5. GO лише після `BENCH_READY` і `ready_blocker=null` (і RC VERIFIED).
