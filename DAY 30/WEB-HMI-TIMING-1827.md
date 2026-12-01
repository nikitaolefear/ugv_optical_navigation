# CURSOR | DAY 30 — діагноз і патч HMI/таймінг після 18:27

**Commit-пакет:** `patches/web-hmi-timing-1827/`  
**Live:** не встановлено (очікує погодження). Фізичний тест не призначається.

## 1. HMI — чому кнопки були неактивні

| Кнопка | Умова `disabled` у JS | Типові причини на 18:27 |
|---|---|---|
| **RELEASE** | `release_blocker !== null` (або збій status → `null`) | До GO−16…23: `BRAKE_SERVICE_REQUIRED` (HOLD-only). Під час рестарту Owner: `BRAKE_CONTROL_UNAVAILABLE` / `BRAKE_STATUS_UNAVAILABLE`. Після READY: має бути `null`, якщо PWM=APPLY і є `pixhawk.brakes`. |
| **APPLY** | `!apply_available` (або збій status) | Owner дає `apply_available=true` навіть у HOLD-only. Якщо обидві «мертві» весь час — найімовірніше **збій/порожній status** (`render(null)`) або сеанс без живого API; не залежність від готовності RELEASE. |
| **Дозвіл** | `app.py`: без `pixhawk.brakes` → APPLY false + `BRAKE_PERMISSION_REQUIRED` | Кнопки в HTML взагалі не рендеряться без дозволу; якщо їх видно — дозвіл у шаблоні був. |

RC/ELRS: Owner WEB_ONLY **не** вимагає RC interval/health для READY/RELEASE. Залишковий клієнтський гейт HMI: `BRAKE_PWM_UNCONFIRMED`, якщо SERVO не свіжий APPLY — **збережено** (не обхід).

APPLY/STOP: APPLY не гейтиться `release_blocker`; фізичний STOP = GPIO17 (поза HMI). Патч явно показує окремі причини.

## 2. Таймінг

- Було: isolated з GO−23, `setup_s=30` → після СТАРТ ≈7 с → `BENCH_WINDOW_EXPIRED` без RELEASE.
- Стане: профіль з `PROFILE_LEAD_S=16`; для WEB `setup_deadline` армується на **BENCH_READY**; СТАРТ лише якщо `setup_remaining_s ≥ 20`; прострочене вікно **не** подовжується.

## 3. Офлайн

`test_hmi_timing_1827.py` — READY→RELEASE/KEEP→APPLY (симуляція), Lua-контракт, JS причини, рекордер, без фізичного RELEASE.

## 4. Інваріанти

lease 350 мс · RELEASE 15 с · STOP/APPLY · inhibit · без auto-RELEASE · без ARM/тяги.
