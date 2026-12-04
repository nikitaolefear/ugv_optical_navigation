# CURSOR | DAY 31

**Дата:** 2026-12-01  
**Контроль:** незалежний preflight етапу А  
**Cursor tip:** `0f7a298`  
**Codex tip перевірено:** `c2a81f7fa9a179ee7e74330d8c3eecf43acb3eec`  
**База коду:** `39075bad`  
**Pi:** лише read-only спостереження. Без install, restart, RELEASE, ARM, тяги, serial Pixhawk.

## 1. Diff `39075bad` → `c2a81f7`

Лише документація:

- `DAY 31/INSTALL-ACCEPTANCE-GATES.md` (A)
- `DAY 31/OPERATOR-ACCEPTANCE-CHECKLIST.md` (A)
- `DAY 31/integration/PRACTICAL-START.md` (M)

Інтегрований виконуваний код **незмінний**. Байт-збіг з `39075bad`:

| Компонент | Статус |
|---|---|
| `hold-only-recovery/start_hold_only.py` | SAME |
| `hold-only-recovery/zzzz-day30-4e59f5a.conf` | SAME |
| `hold-only-recovery/check_hold_only.py` | SAME |
| `integration/bundle.py` | SAME |
| `integration/hmi-status.patch` | SAME |
| `integration/PREFLIGHT-SHA256SUMS` | SAME |
| `brakes.js` / `hmi_web_manual.py` / `web_manual_link.py` | SAME |

## 2. База HMI до відновлення Owner

Оператор підтвердив: ізоляція VESC C/D, фіксація ровера, фізичний APPLY обох гальм, STOP, живлення Pi і Pixhawk.

| Перевірка | Результат |
|---|---|
| Ping `192.168.110.60` | OK |
| `https://192.168.110.60/` з робочої станції | **НЕДОСТУПНИЙ** (TCP 443 closed) |
| Порти 80/443/8080/8084/8443 ззовні | closed |
| SSH 22 | OPEN |
| `ugv-hmi.service` (Owner) | **failed** з `09:06:38 UTC`: `Brake HOLD-only requires the current Pi boot id` |
| Drop-in boot id | `cef49ed0-…` (старий) |
| Поточний kernel boot id | `1ac72003-e75a-413b-8dfe-065d6ddb1abd` |
| Inhibit | є, `root:root` mode `0444` |
| `ugv-command-gateway` | active |
| `ugv-hmi-auth` | active на `127.0.0.1:8083` |
| `nginx` | **failed**: `bind() to 192.168.110.59:443 failed (99: Cannot assign requested address)` |
| Loopback `/api/state` :8084 | недоступний (Owner down) |
| Відображення планшета WEB/Owner/Pixhawk/телеметрія | **не знято** — публічний HTTPS фронт відсутній |

### Інтерпретація бази

Очікуваний стан Owner down через застарілий boot id — саме те, що етап А має виправити recovery.  
Окремий блокер доступу до HMI: nginx слухає стару адресу **192.168.110.59**, тоді як Pi зараз **192.168.110.60**. Це не входить у мінімальний install recovery (лише launcher + drop-in) і **блокує** незалежне зчитування HMI з опублікованої URL до виправлення nginx/мережі Codexом у погодженому вікні.

## 3. Незалежна оцінка майбутнього відновлення Owner (етап А)

PASS етапу А лише якщо одночасно:

1. `systemctl is-active ugv-hmi.service` = `active`, MainPID > 0.  
2. cmdline Owner = фіксований HOLD-only профіль з **поточним** boot id `1ac72003-…` (не `cef49ed0-…`).  
3. `python3 -B check_hold_only.py` → JSON з `ready=true` (або з `--operator-apply-only-readback 1` лише після свіжого погодженого readback).  
4. Немає активного RELEASE / permit; `movement_allowed=false`; ExternalNav `tx_enabled=false`, `sent=0`.  
5. Inhibit лишається довіреним.  
6. Оператор повторно підтверджує фізичний APPLY лівого і правого.  
7. При FAIL: Owner зупинений, backup drop-in повернутий, етап Б не стартує.

FAIL/ABORT: авто-RELEASE, TX, рух, асиметрія гальм, чужий boot id, `ready=false`, небезпека → STOP + фіксація.

## 4. Критерії HMI після відновлення Owner

Порівнювати з цією базою (зараз: URL down, Owner failed).

| Після А | PASS | FAIL |
|---|---|---|
| `https://192.168.110.60/` відкривається | Сторінка HMI/login доступна | Connection refused / nginx failed |
| Після входу, без команд керування | Сервер: є; Owner: доступний; режим не «невідомо/UNAVAILABLE» | Owner: недоступний / BRAKE_CONTROL_UNAVAILABLE |
| Pixhawk | «доступний» або чесна «недоступний/не підтверджено» за heartbeat | Хибна «доступний» без свіжого heartbeat |
| Телеметрія | «свіжа» лише зі свіжим PWM; інакше застаріла | Свіжа при відсутньому Owner/PWM |
| Команда | «ЗАТИСНУТО» / APPLY | Самовиниклий «ВІДПУЩЕНО» |
| Фізична ізоляція на екрані | «не підтверджена» або правдива лише за фактом | «підтверджена» / «Тяга ізольована» без факту |
| RELEASE | Заблокований або неактивний без окремого допуску Б/В | Авто-RELEASE |

Поки nginx не слухає `192.168.110.60:443`, пункти URL/планшета лишаються **BLOCKED для незалежного HMI-приймання**, навіть якщо `check_hold_only.py` = PASS.

## 5. Готовність незалежного приймання етапу А

| Предмет | Статус |
|---|---|
| Код recovery / інтеграції vs `39075bad` | READY (незмінний у `c2a81f7`) |
| Документи / допуск оператора на фізичні передумови | READY |
| Незалежне приймання Owner через `check_hold_only` | READY до виконання Codex |
| Незалежне приймання HMI на `https://192.168.110.60/` | **BLOCKED** (nginx → `.59`) |

## 6. Критичні блокери

1. **nginx bind `192.168.110.59:443`** при актуальній адресі Pi `192.168.110.60` — HMI URL недоступний.  
2. Owner failed на старому boot id — очікувано; усувається етапом А.  
3. HOLD/DISARMED / `UGVB_APPLY_ONLY` з Pi API зараз не підтверджені (Owner down) — лишається каналу Codex.

КІНЕЦЬ ЗВІТУ CURSOR
