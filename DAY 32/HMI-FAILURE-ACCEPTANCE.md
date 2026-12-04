# CURSOR | DAY 32 — HMI FAILURE ACCEPTANCE

**Дата:** 2026-12-02  
**Гілка:** `feature/ugv-day32-fc-reboot-safety`  
**Метод:** офлайн mock API + Python/JS regression; без POST на Pi  
**Пакет:** `DAY 32/patches/hmi-failure/`  
**Скриншоти:** `C:\Users\user\Documents\UGV-Day32-secure-20261202\hmi-failure\screenshots\` (27 PNG)

## Підсумок

| Блок | Результат |
|---|---|
| Сценарії 1–14 (mock) | PASS (офлайн) |
| Діагностика оператора | PASS з обмеженням Pi vs nginx |
| Без інтернету / без CDN | PASS |
| Sigma 1280×800 / 800×1280 / 1920×1200 | PASS (скриншоти) |
| Фізичне підтвердження STOP/APPLY | UNKNOWN — live заблоковано |
| FC BootGuard | без змін |

## Регресії

```text
python -m unittest "DAY 31\test_hmi_web_manual.py" "DAY 32\patches\hmi-failure\test_hmi_failure_scenarios.py"
```

Очікування: **23 OK**.

## Сценарії

| # | Сценарій | Очікуваний стан | Фактичний результат | PASS/FAIL/UNKNOWN | Фізичне підтвердження |
|---|---|---|---|---|---|
| 1 | Pi працює, Pixhawk недоступний | Pixhawk DISCONNECTED; RELEASE blocked; APPLY available; physical UNKNOWN | mock: `pixhawk_available=false` → DISCONNECTED + blocker; APPLY not blocked by RELEASE | PASS | UNKNOWN (live blocked) |
| 2 | Pixhawk reboot | Heartbeat STALE; session serial змінюється; grant drops; no auto-RELEASE | control_session bump + STALE; `should_drop_grant` / reconnect ≠ RELEASE | PASS | UNKNOWN |
| 3 | Pixhawk MANUAL після reboot | FC mode MANUAL; команда лишається телеметрією; фізика UNKNOWN | `flight_mode=MANUAL`; command label «команда»; physical UNKNOWN | PASS | UNKNOWN |
| 4 | Owner restart | Owner INACTIVE/UNKNOWN; KEEP cleared; no auto lease restore | owner_available false → drop grant; session_loss_clears_keep | PASS | UNKNOWN |
| 5 | Heartbeat STALE | Heartbeat STALE; RELEASE=TELEMETRY_STALE | heartbeat_fresh/telemetry_fresh false | PASS | UNKNOWN |
| 6 | USB disconnect/reconnect | DISCONNECTED → новий session; reconnect не шле RELEASE | session serial change; `reconnect_sends_release=False` | PASS | UNKNOWN |
| 7 | STOP latched | STOP ACTIVE; RELEASE blocked STOP_LATCH; APPLY пріоритет | STOP latch ACTIVE + reason; apply_available true | PASS | UNKNOWN |
| 8 | Browser Wi-Fi lost | Gateway OFFLINE; Owner/Pixhawk UNKNOWN; RELEASE not sent | offline path → render null + dropGrant | PASS | n/a offline |
| 9 | Browser Wi-Fi restore | Poll resumes; no auto RELEASE/KEEP | online handler empty of send/release | PASS | n/a |
| 10 | Tablet sleep/wake | pageshow не RELEASE; grant cleared on hide | visibility/pagehide dropGrant; pageshow no send | PASS | n/a |
| 11 | API delayed | Stale poll ignored via pollSeq | `accept_poll` + JS `order !== pollSeq` | PASS | n/a |
| 12 | Stale prior control session reply | Відповідь відхилена; no fake success | session serial + stale reply message | PASS | n/a |
| 13 | Page reload | No RELEASE on load; KEEP only after new 202 | reload_sends_release=False; refresh has no POST | PASS | n/a |
| 14 | nginx down, Owner alive | Gateway OFFLINE; Pi/Owner UNKNOWN from HMI; grant dropped | gateway OFFLINE; pi UNKNOWN; should_drop_grant | PASS | UNKNOWN (Pi alive not visible via HMI) |

## Діагностика (завдання 2)

| Індикатор | Розрізнення | Примітка |
|---|---|---|
| Raspberry Pi ONLINE/OFFLINE | Частково | ONLINE лише якщо gateway відповів або є явне `pi_reachable`; OFFLINE без окремого поля = UNKNOWN |
| WEB gateway ONLINE/OFFLINE | Так | http_reached |
| Owner ACTIVE/INACTIVE/UNKNOWN | Так | |
| Pixhawk CONNECTED/DISCONNECTED/UNKNOWN | Так | |
| Heartbeat FRESH/STALE | Так | |
| FC HOLD/MANUAL/UNKNOWN | Так, якщо поле присутнє | Без `flight_mode` → UNKNOWN (не вигадуємо) |
| ARM/DISARM/UNKNOWN | Так, якщо поле присутнє | |
| STOP latched | Так, якщо `stop_latch` у статусі | |
| Inhibit | Так (`inhibit_active` або blocker) | |
| Brake command APPLY/RELEASE | Так як **команда** | |
| Physical brakes | UNKNOWN без feedback | PWM ≠ фізика |
| RELEASE blocked + причина | Так | |

## Мінімальний патч

Див. `DAY 32/patches/hmi-failure/` + INTEGRATION.md.

Зміни:
- чесні мітки команди vs фізики;
- dropGrant при Owner/gateway loss і зміні session serial;
- pollSeq проти застарілих відповідей;
- опційні рядки STOP/Inhibit/FC/ARM/Heartbeat без нових API-полів без джерела.

## Pi

Cursor **не** змінював Raspberry Pi, nginx, TLS, Owner, Pixhawk params, serial, recorder.

КІНЕЦЬ
