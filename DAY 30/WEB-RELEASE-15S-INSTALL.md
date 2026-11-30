# Встановлення WEB RELEASE 15 s (`8cfc46e`)

**Дата:** 30.11.2026 ~18:00 Київ  
**Статус:** Owner + HMI + Lua **встановлено**; READY без ELRS **PASS**; фізичний RELEASE **не виконувався**.

## Хеші (SHA-256)

| Компонент | Шлях | SHA-256 |
|---|---|---|
| Owner | `/var/lib/ugv-day30-4e59f5a/payload/production_stop/bench_brake_link.py` | `4865598d88237a9e87626c1a095728080386a203fa232cc8e12bd1bfa0f3ad61` |
| HMI | `/opt/ugv-disarm/package/auth/web_hmi/static/brakes.js` | `8102db968f8b99861425f998eae2fb8501b80788f548ebe7ca5c34f87ceeb015` |
| Lua | `/var/lib/ugv-day30-4e59f5a/candidate.lua` (+ active `/APM/scripts/ugv_brake.lua`) | `17b854ab0f3dafadf64936306f1e6d628b3241ad102c9eab45e24ae4d31cb250` |

Узгоджено з payload коміту `8cfc46e`.

## Резервні копії

- `/var/lib/ugv-day30-4e59f5a/web-release-15s-backup-20261130T155526Z` (ранній Owner/HMI; Lua ще стара)
- `/var/lib/ugv-day30-4e59f5a/web-release-15s-lua-20261130T155858Z` (успішний Lua swap + копії Owner/HMI)

Відкат Lua: `web-direct-lua-install.py restore <backup> …` при наявності `lua-swap-pending`.

## Перевірки після встановлення

| Перевірка | Результат |
|---|---|
| HOLD / DISARMED / custom_mode=4 | OK |
| APPLY-only path / PWM 999/999 | OK |
| inhibit | OK |
| тяга закрита (`BRAKE_HOLD_ONLY`) | OK |
| BENCH_READY без ELRS (`bench_ready_only.py ready`) | **PASS** (`mode=WEB`, `ready_blocker=null`) |
| lease | **350 мс** |
| WEB absolute window | **15 с**; CH8 **3 с** |
| auto re-RELEASE | заборонено (Lua `web_started` + Owner blocker) |
| фізичний RELEASE | **не виконувався** |

## Підготовка фізичного тесту

`bench_ready_only.py prepare` виконано (SERVICE=2 збережено; Owner HOLD-only).  
Цикл GO / RELEASE — **лише після окремого часу й дозволу оператора**.

Доказ: `day30-web-release-15s/install-verify.json` на Pi; копія в DAY 30.
